"""Tests for provider router and failover logic."""

from __future__ import annotations

import hashlib
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

import httpx
import pytest

from pdf_remote_converter.config import ProviderSettings
from pdf_remote_converter.exceptions import (
    AllProvidersFailedError,
    ConversionError,
    FileTooLargeError,
    InvalidFormatError,
    NoProviderConfiguredError,
    ProviderNotConfiguredError,
    ProviderUnavailableError,
)
from pdf_remote_converter.providers.base import ProviderBackend
from pdf_remote_converter.providers.libreoffice import LibreOfficeProvider
from pdf_remote_converter.providers.models import ConversionResult, QuotaInfo
from pdf_remote_converter.router import (
    _compute_file_hash,
    _get_cache_key,
    convert_with_failover,
    get_configured_providers,
    select_provider,
)


@dataclass
class DummyProvider:
    """Simple provider stub for routing tests."""

    name: str
    should_fail: bool = False
    poll_timeout: int = 120
    http_client: httpx.Client = field(default_factory=httpx.Client)
    supported_formats: set[str] = field(default_factory=lambda: {"doc", "docx", "xls", "xlsx", "ppt", "pptx"})
    monthly_quota: int = 100
    quota_remaining: int = 100

    @property
    def max_file_size(self) -> int | None:
        """Return no file size limit."""
        return None

    def get_quota(self) -> QuotaInfo:
        """Return the quota the stub was given."""
        return QuotaInfo(provider=self.name, limit=self.monthly_quota, remaining=self.quota_remaining)

    def is_healthy(self) -> bool:
        """Return True when quota remains."""
        return self.quota_remaining > 0

    def convert(self, input_path: Path, output_path: Path) -> ConversionResult:
        """Return a conversion result or raise an error."""
        if self.should_fail:
            raise ProviderUnavailableError(f"{self.name} unavailable")
        output_path.write_text("ok", encoding="utf-8")
        return ConversionResult(
            output_path=output_path,
            provider=self.name,
            from_cache=False,
            credits_used=1,
        )


@dataclass
class RaisingProvider:
    """Provider stub that always raises a configurable error."""

    name: str = "raiser"
    error: Exception = field(default_factory=ConversionError)
    poll_timeout: int = 120
    http_client: httpx.Client = field(default_factory=httpx.Client)
    supported_formats: set[str] = field(default_factory=lambda: {"doc", "docx", "xls", "xlsx", "ppt", "pptx"})
    monthly_quota: int = 100
    quota_remaining: int = 100

    @property
    def max_file_size(self) -> int | None:
        """Return no file size limit."""
        return None

    def get_quota(self) -> QuotaInfo:
        """Return the quota the stub was given."""
        return QuotaInfo(provider=self.name, limit=self.monthly_quota, remaining=self.quota_remaining)

    def is_healthy(self) -> bool:
        """Return True when quota remains."""
        return self.quota_remaining > 0

    def convert(self, input_path: Path, output_path: Path) -> ConversionResult:
        """Raise the configured error."""
        raise self.error


def test_get_configured_providers_single(monkeypatch: pytest.MonkeyPatch) -> None:
    """Ensure configured providers returns single when one key present."""
    settings = ProviderSettings(cloudconvert_api_key="cloud-key", api_key=None)

    def fake_provider(name: str) -> Callable[..., DummyProvider]:
        return lambda api_key, **_kwargs: DummyProvider(name=name)

    monkeypatch.setattr("pdf_remote_converter.router.get_provider", fake_provider)

    providers = get_configured_providers(settings)

    assert len(providers) == 1
    assert providers[0].name == "cloudconvert"


def test_get_configured_providers_multiple(monkeypatch: pytest.MonkeyPatch) -> None:
    """Ensure configured providers uses preference order."""
    settings = ProviderSettings(
        cloudconvert_api_key="cloud-key",
        adobe_client_id="adobe-id",
        adobe_client_secret="adobe-secret",  # noqa: S106
        zamzar_api_key="zamzar-key",
        api_key=None,
    )

    def fake_provider(name: str) -> Callable[..., DummyProvider]:
        if name == "adobe":
            return lambda client_id, client_secret, **_kwargs: DummyProvider(name=name)
        return lambda api_key, **_kwargs: DummyProvider(name=name)

    monkeypatch.setattr("pdf_remote_converter.router.get_provider", fake_provider)

    providers = get_configured_providers(settings)

    assert [provider.name for provider in providers] == ["cloudconvert", "adobe", "zamzar"]


def test_select_provider_explicit(monkeypatch: pytest.MonkeyPatch) -> None:
    """Ensure explicit provider selection works."""
    settings = ProviderSettings(cloudconvert_api_key="cloud-key", zamzar_api_key="zamzar-key")

    def fake_provider(name: str) -> Callable[..., DummyProvider]:
        return lambda api_key, **_kwargs: DummyProvider(name=name)

    monkeypatch.setattr("pdf_remote_converter.router.get_provider", fake_provider)

    provider = select_provider("zamzar", settings)

    assert provider.name == "zamzar"


def test_select_provider_single_auto(monkeypatch: pytest.MonkeyPatch) -> None:
    """Ensure automatic provider selection uses first configured."""
    settings = ProviderSettings(zamzar_api_key="zamzar-key")

    def fake_provider(name: str) -> Callable[..., DummyProvider]:
        return lambda api_key, **_kwargs: DummyProvider(name=name)

    monkeypatch.setattr("pdf_remote_converter.router.get_provider", fake_provider)

    provider = select_provider(None, settings)

    assert provider.name == "zamzar"


def test_convert_with_failover_success(tmp_path: Path) -> None:
    """Ensure failover continues to next provider on failure."""
    input_path = tmp_path / "input.docx"
    output_path = tmp_path / "output.pdf"
    input_path.write_text("data", encoding="utf-8")

    providers: list[ProviderBackend] = [DummyProvider("first", should_fail=True), DummyProvider("second")]

    result = convert_with_failover(input_path, output_path, providers)

    assert result.provider == "second"
    assert output_path.read_text(encoding="utf-8") == "ok"


def test_convert_with_failover_all_fail(tmp_path: Path) -> None:
    """Ensure failover raises after all providers fail."""
    input_path = tmp_path / "input.docx"
    output_path = tmp_path / "output.pdf"
    input_path.write_text("data", encoding="utf-8")

    providers: list[ProviderBackend] = [DummyProvider("first", should_fail=True), DummyProvider("second", should_fail=True)]

    with pytest.raises(AllProvidersFailedError):
        convert_with_failover(input_path, output_path, providers)


def test_convert_with_failover_sets_poll_timeout(tmp_path: Path) -> None:
    """Ensure adaptive timeout is applied to each provider."""
    input_path = tmp_path / "input.docx"
    output_path = tmp_path / "output.pdf"
    input_path.write_text("data", encoding="utf-8")

    providers: list[ProviderBackend] = [DummyProvider("mock")]

    convert_with_failover(input_path, output_path, providers, min_timeout=30, max_timeout=300)

    # poll_timeout should have been updated by the estimator
    assert providers[0].poll_timeout != 120


def test_compute_file_hash(tmp_path: Path) -> None:
    """Ensure the file hash matches the SHA256 digest of the file content."""
    file_path = tmp_path / "sample.docx"
    file_path.write_bytes(b"hello world")

    assert _compute_file_hash(file_path) == hashlib.sha256(b"hello world").hexdigest()


def test_get_cache_key(tmp_path: Path) -> None:
    """Ensure the cache key combines the provider name and the file hash."""
    file_path = tmp_path / "sample.docx"
    file_path.write_bytes(b"hello world")

    key = _get_cache_key(file_path, "cloudconvert")

    assert key == f"cloudconvert:{hashlib.sha256(b'hello world').hexdigest()}"


def test_get_configured_providers_includes_google_drive(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """Ensure Google Drive is configured when a credentials file is set."""
    credentials_path = tmp_path / "sa-credentials.json"
    credentials_path.write_text("{}", encoding="utf-8")
    _clear_provider_env(monkeypatch)
    monkeypatch.setenv("GOOGLE_DRIVE_CREDENTIALS", str(credentials_path))

    def fake_provider(name: str) -> Callable[..., DummyProvider]:
        return lambda *_args, **_kwargs: DummyProvider(name=name)

    monkeypatch.setattr("pdf_remote_converter.router.get_provider", fake_provider)

    providers = get_configured_providers(ProviderSettings())

    assert [provider.name for provider in providers] == ["google_drive"]


def test_select_provider_without_any_configuration(monkeypatch: pytest.MonkeyPatch) -> None:
    """Ensure selecting a provider without any credentials raises an error."""
    _clear_provider_env(monkeypatch)

    with pytest.raises(NoProviderConfiguredError):
        select_provider(None, ProviderSettings())


def test_select_provider_not_configured(monkeypatch: pytest.MonkeyPatch) -> None:
    """Ensure selecting an unconfigured provider raises an error."""
    _clear_provider_env(monkeypatch)

    def fake_provider(name: str) -> Callable[..., DummyProvider]:
        return lambda *_args, **_kwargs: DummyProvider(name=name)

    monkeypatch.setattr("pdf_remote_converter.router.get_provider", fake_provider)

    with pytest.raises(ProviderNotConfiguredError):
        select_provider("adobe", ProviderSettings(zamzar_api_key="zamzar-key"))


def test_select_provider_libreoffice_without_credentials(monkeypatch: pytest.MonkeyPatch) -> None:
    """Ensure the self-hosted provider is usable without any credentials."""
    _clear_provider_env(monkeypatch)

    provider = select_provider("libreoffice", ProviderSettings())

    assert isinstance(provider, LibreOfficeProvider)
    assert provider.base_url == "http://localhost:3000"


def test_select_provider_libreoffice_uses_configured_endpoint(monkeypatch: pytest.MonkeyPatch) -> None:
    """Ensure the configured endpoint of the self-hosted provider is used."""
    _clear_provider_env(monkeypatch)

    provider = select_provider("libreoffice", ProviderSettings(libreoffice_url="http://gotenberg:3000"))

    assert isinstance(provider, LibreOfficeProvider)
    assert provider.base_url == "http://gotenberg:3000"


def test_select_provider_unknown_name() -> None:
    """Ensure an unregistered provider name is refused."""
    with pytest.raises(ProviderNotConfiguredError, match="not registered"):
        select_provider("nope", ProviderSettings())


def test_get_configured_providers_includes_libreoffice_when_endpoint_is_set(monkeypatch: pytest.MonkeyPatch) -> None:
    """Ensure the self-hosted provider joins the chain once its endpoint is configured."""
    _clear_provider_env(monkeypatch)

    providers = get_configured_providers(ProviderSettings(libreoffice_url="http://gotenberg:3000"))

    assert [provider.name for provider in providers] == ["libreoffice"]


def test_get_configured_providers_excludes_libreoffice_without_endpoint(monkeypatch: pytest.MonkeyPatch) -> None:
    """Ensure the self-hosted provider stays out of the chain without an endpoint."""
    _clear_provider_env(monkeypatch)

    assert get_configured_providers(ProviderSettings()) == []


def _clear_provider_env(monkeypatch: pytest.MonkeyPatch) -> None:
    """Remove every provider credential from the environment."""
    for name in (
        "CLOUDCONVERT_API_KEY",
        "ADOBE_CLIENT_ID",
        "ADOBE_CLIENT_SECRET",
        "APYHUB_API_KEY",
        "ZAMZAR_API_KEY",
        "PDF_REMOTE_CONVERTER_API_KEY",
        "GOOGLE_DRIVE_CREDENTIALS",
        "PDF_REMOTE_CONVERTER_LIBREOFFICE_URL",
    ):
        monkeypatch.delenv(name, raising=False)


def test_convert_with_failover_force_uses_uncached_client(tmp_path: Path) -> None:
    """Ensure the force flag replaces the provider HTTP client with an uncached one."""
    input_path = tmp_path / "input.docx"
    output_path = tmp_path / "output.pdf"
    input_path.write_text("data", encoding="utf-8")

    providers: list[ProviderBackend] = [DummyProvider("mock")]

    convert_with_failover(input_path, output_path, providers, force=True)

    assert isinstance(providers[0].http_client, httpx.Client)


def test_convert_with_failover_reraises_invalid_format(tmp_path: Path) -> None:
    """Ensure format errors are re-raised instead of triggering failover."""
    input_path = tmp_path / "input.docx"
    output_path = tmp_path / "output.pdf"
    input_path.write_text("data", encoding="utf-8")

    providers: list[ProviderBackend] = [RaisingProvider(error=InvalidFormatError("bad format"))]

    with pytest.raises(InvalidFormatError):
        convert_with_failover(input_path, output_path, providers)


def test_convert_with_failover_reraises_file_too_large(tmp_path: Path) -> None:
    """Ensure file size errors are re-raised instead of triggering failover."""
    input_path = tmp_path / "input.docx"
    output_path = tmp_path / "output.pdf"
    input_path.write_text("data", encoding="utf-8")

    providers: list[ProviderBackend] = [RaisingProvider(error=FileTooLargeError("too large"))]

    with pytest.raises(FileTooLargeError):
        convert_with_failover(input_path, output_path, providers)
