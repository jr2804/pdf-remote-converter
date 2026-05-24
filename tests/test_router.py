"""Tests for provider router and failover logic."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pytest

from pdf_remote_converter.config import ProviderSettings
from pdf_remote_converter.exceptions import (
    AllProvidersFailedError,
    ProviderUnavailableError,
)
from pdf_remote_converter.providers.models import ConversionResult
from pdf_remote_converter.router import (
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


def test_get_configured_providers_single(monkeypatch: pytest.MonkeyPatch) -> None:
    """Ensure configured providers returns single when one key present."""
    settings = ProviderSettings(cloudconvert_api_key="cloud-key", api_key=None)

    def fake_provider(name: str) -> type[DummyProvider]:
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

    def fake_provider(name: str) -> type[DummyProvider]:
        if name == "adobe":
            return lambda client_id, client_secret, **_kwargs: DummyProvider(name=name)
        return lambda api_key, **_kwargs: DummyProvider(name=name)

    monkeypatch.setattr("pdf_remote_converter.router.get_provider", fake_provider)

    providers = get_configured_providers(settings)

    assert [provider.name for provider in providers] == ["cloudconvert", "adobe", "zamzar"]


def test_select_provider_explicit(monkeypatch: pytest.MonkeyPatch) -> None:
    """Ensure explicit provider selection works."""
    settings = ProviderSettings(cloudconvert_api_key="cloud-key", zamzar_api_key="zamzar-key")

    def fake_provider(name: str) -> type[DummyProvider]:
        return lambda api_key, **_kwargs: DummyProvider(name=name)

    monkeypatch.setattr("pdf_remote_converter.router.get_provider", fake_provider)

    provider = select_provider("zamzar", settings)

    assert provider.name == "zamzar"


def test_select_provider_single_auto(monkeypatch: pytest.MonkeyPatch) -> None:
    """Ensure automatic provider selection uses first configured."""
    settings = ProviderSettings(zamzar_api_key="zamzar-key")

    def fake_provider(name: str) -> type[DummyProvider]:
        return lambda api_key, **_kwargs: DummyProvider(name=name)

    monkeypatch.setattr("pdf_remote_converter.router.get_provider", fake_provider)

    provider = select_provider(None, settings)

    assert provider.name == "zamzar"


def test_convert_with_failover_success(tmp_path: Path) -> None:
    """Ensure failover continues to next provider on failure."""
    input_path = tmp_path / "input.docx"
    output_path = tmp_path / "output.pdf"
    input_path.write_text("data", encoding="utf-8")

    providers = [DummyProvider("first", should_fail=True), DummyProvider("second")]

    result = convert_with_failover(input_path, output_path, providers)

    assert result.provider == "second"
    assert output_path.read_text(encoding="utf-8") == "ok"


def test_convert_with_failover_all_fail(tmp_path: Path) -> None:
    """Ensure failover raises after all providers fail."""
    input_path = tmp_path / "input.docx"
    output_path = tmp_path / "output.pdf"
    input_path.write_text("data", encoding="utf-8")

    providers = [DummyProvider("first", should_fail=True), DummyProvider("second", should_fail=True)]

    with pytest.raises(AllProvidersFailedError):
        convert_with_failover(input_path, output_path, providers)


def test_convert_with_failover_sets_poll_timeout(tmp_path: Path) -> None:
    """Ensure adaptive timeout is applied to each provider."""
    input_path = tmp_path / "input.docx"
    output_path = tmp_path / "output.pdf"
    input_path.write_text("data", encoding="utf-8")

    providers = [DummyProvider("mock")]

    convert_with_failover(input_path, output_path, providers, min_timeout=30, max_timeout=300)

    # poll_timeout should have been updated by the estimator
    assert providers[0].poll_timeout != 120
