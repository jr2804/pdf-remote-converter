"""Tests for quota and usage reporting."""

from __future__ import annotations

import json
from collections.abc import Callable

import httpx
import pytest
from conftest import CliResult

from pdf_remote_converter.cli.render import format_quota_table, quota_to_dict
from pdf_remote_converter.config import ProviderSettings
from pdf_remote_converter.exceptions import ProviderNotConfiguredError
from pdf_remote_converter.providers.adobe import AdobeProvider
from pdf_remote_converter.providers.apyhub import ApyHubProvider
from pdf_remote_converter.providers.cloudconvert import CloudConvertProvider
from pdf_remote_converter.providers.models import QuotaInfo, QuotaSource
from pdf_remote_converter.quota import query_quota


class RecordingClient(httpx.Client):
    """Client recording the keyword arguments of every request."""

    def __init__(self) -> None:
        super().__init__()
        self.recorded: list[dict[str, object]] = []

    def request(self, method: str, url: str | httpx.URL, **kwargs: object) -> httpx.Response:
        """Record the request and answer it with a minimal user payload."""
        self.recorded.append(kwargs)
        return httpx.Response(200, json={"data": {"credits": 1}})


class StubProvider:
    """Provider stub returning a fixed quota, or raising."""

    def __init__(self, name: str, quota: QuotaInfo | None = None, error: Exception | None = None) -> None:
        """Store the stub behaviour."""
        self.name = name
        self._quota = quota
        self._error = error

    def get_quota(self) -> QuotaInfo:
        """Return the configured quota or raise the configured error."""
        if self._error is not None:
            raise self._error
        assert self._quota is not None
        return self._quota


def test_query_quota_without_credentials_reports_static_limits(monkeypatch: pytest.MonkeyPatch) -> None:
    """Providers without credentials report their documented free-tier limit."""
    monkeypatch.delenv("CLOUDCONVERT_API_KEY", raising=False)
    monkeypatch.delenv("ADOBE_CLIENT_ID", raising=False)
    monkeypatch.delenv("APYHUB_API_KEY", raising=False)
    monkeypatch.delenv("ZAMZAR_API_KEY", raising=False)
    monkeypatch.delenv("PDF_REMOTE_CONVERTER_API_KEY", raising=False)
    monkeypatch.delenv("PDF_REMOTE_CONVERTER_LIBREOFFICE_URL", raising=False)

    reports = query_quota(ProviderSettings())

    assert [report.provider for report in reports] == [
        "cloudconvert",
        "adobe",
        "apyhub",
        "google_drive",
        "zamzar",
        "libreoffice",
    ]
    assert all(report.source is QuotaSource.STATIC for report in reports if report.provider not in ("google_drive", "libreoffice"))
    assert reports[0].limit == 300
    assert reports[0].remaining is None


def test_query_quota_reports_google_drive_as_unavailable(monkeypatch: pytest.MonkeyPatch) -> None:
    """Google Drive has no monthly conversion quota."""
    monkeypatch.delenv("GOOGLE_DRIVE_CREDENTIALS", raising=False)

    reports = query_quota(ProviderSettings())

    google_drive = next(report for report in reports if report.provider == "google_drive")
    assert google_drive.source is QuotaSource.UNAVAILABLE
    assert google_drive.limit is None


def test_query_quota_reports_libreoffice_as_unavailable(monkeypatch: pytest.MonkeyPatch) -> None:
    """The self-hosted service has no provider-side allowance."""
    monkeypatch.delenv("PDF_REMOTE_CONVERTER_LIBREOFFICE_URL", raising=False)

    reports = query_quota(ProviderSettings())

    libreoffice = next(report for report in reports if report.provider == "libreoffice")
    assert libreoffice.source is QuotaSource.UNAVAILABLE
    assert libreoffice.limit is None
    assert libreoffice.unit == "conversions"
    assert "Self-hosted service" in (libreoffice.detail or "")


def test_query_quota_single_provider(monkeypatch: pytest.MonkeyPatch) -> None:
    """A provider name restricts the report to that provider."""
    monkeypatch.delenv("CLOUDCONVERT_API_KEY", raising=False)

    reports = query_quota(ProviderSettings(), "cloudconvert")

    assert len(reports) == 1
    assert reports[0].provider == "cloudconvert"


def test_query_quota_rejects_unknown_provider() -> None:
    """An unknown provider name is an error."""
    with pytest.raises(ProviderNotConfiguredError, match="Unknown provider"):
        query_quota(ProviderSettings(), "nope")


def test_query_quota_uses_provider_backend(monkeypatch: pytest.MonkeyPatch) -> None:
    """A configured provider is asked for its own quota."""
    stub = StubProvider(
        "cloudconvert",
        quota=QuotaInfo(
            provider="cloudconvert",
            limit=300,
            remaining=285,
            source=QuotaSource.REMOTE,
        ),
    )
    monkeypatch.setattr("pdf_remote_converter.quota.get_configured_providers", lambda _settings: [stub])

    reports = query_quota(ProviderSettings(), "cloudconvert")

    assert reports[0].remaining == 285
    assert reports[0].used == 15
    assert reports[0].source is QuotaSource.REMOTE


def test_query_quota_reports_backend_failure(monkeypatch: pytest.MonkeyPatch) -> None:
    """A failing provider yields a report instead of raising."""
    stub = StubProvider("cloudconvert", error=RuntimeError("boom"))
    monkeypatch.setattr("pdf_remote_converter.quota.get_configured_providers", lambda _settings: [stub])

    reports = query_quota(ProviderSettings(), "cloudconvert")

    assert reports[0].source is QuotaSource.UNAVAILABLE
    assert "boom" in (reports[0].detail or "")


def test_quota_info_used_is_unknown_without_remaining() -> None:
    """The used amount cannot be derived when the remaining amount is unknown."""
    assert QuotaInfo(provider="x", limit=10).used is None
    assert QuotaInfo(provider="x", remaining=10).used is None
    assert QuotaInfo(provider="x", limit=10, remaining=4).used == 6


def test_format_quota_table_lists_providers_and_details() -> None:
    """The table renders one row per provider plus its detail line."""
    reports = [
        QuotaInfo(
            provider="cloudconvert",
            limit=300,
            remaining=285,
            source=QuotaSource.REMOTE,
            detail="free plan",
            extras=(("rate limit", "60"),),
        ),
        QuotaInfo(provider="adobe", limit=500, source=QuotaSource.STATIC),
    ]

    table = format_quota_table(reports)

    assert "PROVIDER" in table
    assert "cloudconvert" in table
    assert "300" in table
    assert "285" in table
    assert "unknown" in table
    assert "free plan" in table
    assert "rate limit: 60" in table
    assert "adobe" in table


def test_format_quota_table_without_reports() -> None:
    """An empty report still renders the header."""
    assert "PROVIDER" in format_quota_table([])


def test_quota_to_dict_serializes_report() -> None:
    """The dictionary form carries every field and is JSON-serializable."""
    report = QuotaInfo(
        provider="zamzar",
        limit=100,
        remaining=100,
        source=QuotaSource.REMOTE,
        extras=(("plan", "free"),),
    )

    payload = quota_to_dict(report)

    assert payload["provider"] == "zamzar"
    assert payload["used"] == 0
    assert payload["extras"] == {"plan": "free"}
    assert json.loads(json.dumps(payload))["source"] == "remote"


def test_cli_quota_prints_table(cli: Callable[..., CliResult], monkeypatch: pytest.MonkeyPatch) -> None:
    """The quota command prints a table of the provider quotas."""
    monkeypatch.delenv("CLOUDCONVERT_API_KEY", raising=False)
    monkeypatch.delenv("ADOBE_CLIENT_ID", raising=False)
    monkeypatch.delenv("APYHUB_API_KEY", raising=False)
    monkeypatch.delenv("ZAMZAR_API_KEY", raising=False)
    monkeypatch.delenv("PDF_REMOTE_CONVERTER_API_KEY", raising=False)

    result = cli("quota")

    assert result.exit_code == 0
    assert "PROVIDER" in result.stdout
    assert "cloudconvert" in result.stdout


def test_cli_quota_json_output(cli: Callable[..., CliResult], monkeypatch: pytest.MonkeyPatch) -> None:
    """The quota command emits JSON when asked."""
    monkeypatch.delenv("CLOUDCONVERT_API_KEY", raising=False)
    monkeypatch.delenv("PDF_REMOTE_CONVERTER_API_KEY", raising=False)

    result = cli("quota", "--json")

    assert result.exit_code == 0
    payload = json.loads(result.stdout)
    assert {entry["provider"] for entry in payload} >= {"cloudconvert", "zamzar"}


def test_cli_quota_unknown_provider_fails(cli: Callable[..., CliResult]) -> None:
    """An unknown provider name fails with an error message."""
    result = cli("quota", "--provider", "nope")

    assert result.exit_code == 1
    assert "Unknown provider" in result.stderr


def test_adobe_quota_is_static() -> None:
    """A provider without a usage endpoint reports its free-tier limit."""
    provider = AdobeProvider(client_id="id", client_secret="secret", http_client=httpx.Client())  # noqa: S106

    info = provider.get_quota()

    assert info.provider == "adobe"
    assert info.limit == 500
    assert info.unit == "conversions/month"
    assert info.source is QuotaSource.STATIC
    assert info.remaining is None
    assert "500 document transactions per month" in (info.detail or "")


def test_apyhub_quota_is_static() -> None:
    """ApyHub exposes no usage endpoint, so its limit is reported statically."""
    provider = ApyHubProvider(api_key="key", http_client=httpx.Client())

    info = provider.get_quota()

    assert info.provider == "apyhub"
    assert info.limit == 150
    assert info.source is QuotaSource.STATIC


def test_quota_query_bypasses_the_response_cache() -> None:
    """A quota query must not be answered from the response cache."""
    client = RecordingClient()
    provider = CloudConvertProvider(api_key="key", http_client=client)
    provider.get_quota()

    assert client.recorded[0]["extensions"] == {"caching": {"ttl": 0, "tti": 0}}
