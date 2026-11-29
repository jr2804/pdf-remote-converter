"""Tests for Zamzar provider implementation."""

from __future__ import annotations

from pathlib import Path

import httpx
import pytest

from pdf_remote_converter.exceptions import (
    AuthenticationError,
    ConversionError,
    FileTooLargeError,
    InvalidFormatError,
    ProviderUnavailableError,
    QuotaExceededError,
)
from pdf_remote_converter.providers.models import QuotaSource
from pdf_remote_converter.providers.zamzar import ZamzarProvider


class DummyClient(httpx.Client):
    """Simple fake client for Zamzar provider tests."""

    def __init__(self, responses: list[httpx.Response]) -> None:
        super().__init__()
        self._responses = list(responses)

    def request(self, method: str, url: httpx.URL | str, **kwargs: object) -> httpx.Response:
        if not self._responses:
            msg = f"Unexpected request: {method} {url}"
            raise AssertionError(msg)
        return self._responses.pop(0)


def test_zamzar_provider_initialization() -> None:
    """Ensure Zamzar provider initializes with defaults."""
    provider = ZamzarProvider(api_key="token")

    assert provider.name == "zamzar"
    assert provider.monthly_quota == 100
    assert provider.is_healthy() is True
    assert "docx" in provider.supported_formats


def test_zamzar_convert_success(tmp_path: Path) -> None:
    """Validate successful conversion flow."""
    input_path = tmp_path / "sample.docx"
    input_path.write_text("hello", encoding="utf-8")
    output_path = tmp_path / "output.pdf"

    upload_response = httpx.Response(201, json={"id": "file-1"}, extensions={"caching": {"from_cache": True}})
    convert_response = httpx.Response(201, json={"id": "conv-1"})
    poll_response = httpx.Response(
        200,
        json={
            "id": "conv-1",
            "status": "successful",
            "target_files": [{"id": "file-2"}],
        },
    )
    download_response = httpx.Response(200, content=b"%PDF")

    client = DummyClient([upload_response, convert_response, poll_response, download_response])
    provider = ZamzarProvider(api_key="token", http_client=client)

    result = provider.convert(input_path, output_path)

    assert output_path.read_bytes() == b"%PDF"
    assert result.provider == "zamzar"
    assert result.from_cache is True
    assert result.credits_used == 1


def test_zamzar_convert_failure_quota(tmp_path: Path) -> None:
    """Ensure quota errors raise the expected exception."""
    input_path = tmp_path / "sample.docx"
    input_path.write_text("hello", encoding="utf-8")
    output_path = tmp_path / "output.pdf"

    response = httpx.Response(402, json={"message": "Quota exceeded"})
    client = DummyClient([response])
    provider = ZamzarProvider(api_key="token", http_client=client)

    with pytest.raises(QuotaExceededError):
        provider.convert(input_path, output_path)


def test_zamzar_convert_failure_auth(tmp_path: Path) -> None:
    """Ensure auth errors raise the expected exception."""
    input_path = tmp_path / "sample.docx"
    input_path.write_text("hello", encoding="utf-8")
    output_path = tmp_path / "output.pdf"

    response = httpx.Response(401, json={"message": "Unauthorized"})
    client = DummyClient([response])
    provider = ZamzarProvider(api_key="token", http_client=client)

    with pytest.raises(AuthenticationError):
        provider.convert(input_path, output_path)


def test_zamzar_unsupported_format(tmp_path: Path) -> None:
    """Ensure unsupported formats raise InvalidFormatError."""
    input_path = tmp_path / "sample.txt"
    input_path.write_text("hello", encoding="utf-8")
    output_path = tmp_path / "output.pdf"

    provider = ZamzarProvider(api_key="token", http_client=DummyClient([]))

    with pytest.raises(InvalidFormatError):
        provider.convert(input_path, output_path)


def test_zamzar_file_too_large(tmp_path: Path) -> None:
    """Ensure file size validation raises FileTooLargeError."""
    input_path = tmp_path / "sample.docx"
    input_path.write_bytes(b"0" * (1 * 1024 * 1024 + 1))
    output_path = tmp_path / "output.pdf"

    provider = ZamzarProvider(api_key="token", http_client=DummyClient([]))

    with pytest.raises(FileTooLargeError):
        provider.convert(input_path, output_path)


def test_zamzar_is_healthy() -> None:
    """Verify health check behavior for missing API key."""
    provider = ZamzarProvider(api_key="", http_client=DummyClient([]))

    assert provider.is_healthy() is False


def test_zamzar_job_without_id(tmp_path: Path) -> None:
    """Ensure a job response without an id raises ConversionError."""
    input_path = tmp_path / "sample.docx"
    input_path.write_text("hello", encoding="utf-8")
    output_path = tmp_path / "output.pdf"

    response = httpx.Response(201, json={"data": {}})
    provider = ZamzarProvider(api_key="token", http_client=DummyClient([response]))

    with pytest.raises(ConversionError, match="job id"):
        provider.convert(input_path, output_path)


def test_zamzar_response_not_valid_json(tmp_path: Path) -> None:
    """Ensure a non-JSON job response raises ConversionError."""
    input_path = tmp_path / "sample.docx"
    input_path.write_text("hello", encoding="utf-8")
    output_path = tmp_path / "output.pdf"

    response = httpx.Response(201, text="<html>not json</html>")
    provider = ZamzarProvider(api_key="token", http_client=DummyClient([response]))

    with pytest.raises(ConversionError, match="not valid JSON"):
        provider.convert(input_path, output_path)


def test_zamzar_response_missing_data_payload(tmp_path: Path) -> None:
    """Ensure a job response that is not an object raises ConversionError."""
    input_path = tmp_path / "sample.docx"
    input_path.write_text("hello", encoding="utf-8")
    output_path = tmp_path / "output.pdf"

    response = httpx.Response(201, json=[1, 2, 3])
    provider = ZamzarProvider(api_key="token", http_client=DummyClient([response]))

    with pytest.raises(ConversionError, match="missing expected data payload"):
        provider.convert(input_path, output_path)


def test_zamzar_data_payload_is_extracted(tmp_path: Path) -> None:
    """Ensure the nested data payload of a job response is used."""
    input_path = tmp_path / "sample.docx"
    input_path.write_text("hello", encoding="utf-8")
    output_path = tmp_path / "output.pdf"

    create_response = httpx.Response(201, json={"data": {"id": "conv-1"}})
    poll_response = httpx.Response(200, json={"data": {"status": "successful", "target_files": [{"id": "file-2"}]}})
    download_response = httpx.Response(200, content=b"%PDF")

    client = DummyClient([create_response, poll_response, download_response])
    provider = ZamzarProvider(api_key="token", http_client=client)

    result = provider.convert(input_path, output_path)

    assert output_path.read_bytes() == b"%PDF"
    assert result.provider == "zamzar"


def test_zamzar_http_503_unavailable(tmp_path: Path) -> None:
    """Ensure a 503 response raises ProviderUnavailableError."""
    input_path = tmp_path / "sample.docx"
    input_path.write_text("hello", encoding="utf-8")
    output_path = tmp_path / "output.pdf"

    response = httpx.Response(503, json={"message": "Service unavailable"})
    provider = ZamzarProvider(api_key="token", http_client=DummyClient([response]))

    with pytest.raises(ProviderUnavailableError):
        provider.convert(input_path, output_path)


def test_zamzar_generic_error_status(tmp_path: Path) -> None:
    """Ensure an unmapped error status raises ConversionError with the API message."""
    input_path = tmp_path / "sample.docx"
    input_path.write_text("hello", encoding="utf-8")
    output_path = tmp_path / "output.pdf"

    response = httpx.Response(400, json={"message": "Bad request"})
    provider = ZamzarProvider(api_key="token", http_client=DummyClient([response]))

    with pytest.raises(ConversionError, match="Bad request"):
        provider.convert(input_path, output_path)


def test_zamzar_generic_error_quota_message(tmp_path: Path) -> None:
    """Ensure a quota message in an unmapped error status raises QuotaExceededError."""
    input_path = tmp_path / "sample.docx"
    input_path.write_text("hello", encoding="utf-8")
    output_path = tmp_path / "output.pdf"

    response = httpx.Response(400, json={"message": "Your quota is exhausted"})
    provider = ZamzarProvider(api_key="token", http_client=DummyClient([response]))

    with pytest.raises(QuotaExceededError, match="quota"):
        provider.convert(input_path, output_path)


def test_zamzar_error_message_from_error_field(tmp_path: Path) -> None:
    """Ensure the error field is used when no message field is present."""
    input_path = tmp_path / "sample.docx"
    input_path.write_text("hello", encoding="utf-8")
    output_path = tmp_path / "output.pdf"

    response = httpx.Response(400, json={"error": "error-detail"})
    provider = ZamzarProvider(api_key="token", http_client=DummyClient([response]))

    with pytest.raises(ConversionError, match="error-detail"):
        provider.convert(input_path, output_path)


def test_zamzar_error_message_without_message_field(tmp_path: Path) -> None:
    """Ensure a fallback message is used when the payload has no message."""
    input_path = tmp_path / "sample.docx"
    input_path.write_text("hello", encoding="utf-8")
    output_path = tmp_path / "output.pdf"

    response = httpx.Response(400, json={"detail": "no message here"})
    provider = ZamzarProvider(api_key="token", http_client=DummyClient([response]))

    with pytest.raises(ConversionError, match="status 400"):
        provider.convert(input_path, output_path)


def test_zamzar_error_message_non_json(tmp_path: Path) -> None:
    """Ensure a fallback message is used for non-JSON error responses."""
    input_path = tmp_path / "sample.docx"
    input_path.write_text("hello", encoding="utf-8")
    output_path = tmp_path / "output.pdf"

    response = httpx.Response(400, text="<html>gateway error</html>")
    provider = ZamzarProvider(api_key="token", http_client=DummyClient([response]))

    with pytest.raises(ConversionError, match="status 400"):
        provider.convert(input_path, output_path)


def test_zamzar_error_message_non_object_payload(tmp_path: Path) -> None:
    """Ensure a fallback message is used when the payload is not an object."""
    input_path = tmp_path / "sample.docx"
    input_path.write_text("hello", encoding="utf-8")
    output_path = tmp_path / "output.pdf"

    response = httpx.Response(400, json=[1, 2, 3])
    provider = ZamzarProvider(api_key="token", http_client=DummyClient([response]))

    with pytest.raises(ConversionError, match="status 400"):
        provider.convert(input_path, output_path)


def test_zamzar_missing_target_file_id(tmp_path: Path) -> None:
    """Ensure a successful job without target files raises ConversionError."""
    input_path = tmp_path / "sample.docx"
    input_path.write_text("hello", encoding="utf-8")
    output_path = tmp_path / "output.pdf"

    create_response = httpx.Response(201, json={"id": "conv-1"})
    poll_response = httpx.Response(200, json={"status": "successful", "target_files": []})
    client = DummyClient([create_response, poll_response])
    provider = ZamzarProvider(api_key="token", http_client=client)

    with pytest.raises(ConversionError, match="missing target file id"):
        provider.convert(input_path, output_path)


def test_zamzar_conversion_failed(tmp_path: Path) -> None:
    """Ensure a failed job raises ConversionError."""
    input_path = tmp_path / "sample.docx"
    input_path.write_text("hello", encoding="utf-8")
    output_path = tmp_path / "output.pdf"

    create_response = httpx.Response(201, json={"id": "conv-1"})
    poll_response = httpx.Response(200, json={"status": "failed"})
    client = DummyClient([create_response, poll_response])
    provider = ZamzarProvider(api_key="token", http_client=client)

    with pytest.raises(ConversionError, match="failed during processing"):
        provider.convert(input_path, output_path)


def test_zamzar_conversion_cancelled(tmp_path: Path) -> None:
    """Ensure a cancelled job raises ConversionError."""
    input_path = tmp_path / "sample.docx"
    input_path.write_text("hello", encoding="utf-8")
    output_path = tmp_path / "output.pdf"

    create_response = httpx.Response(201, json={"id": "conv-1"})
    poll_response = httpx.Response(200, json={"status": "cancelled"})
    client = DummyClient([create_response, poll_response])
    provider = ZamzarProvider(api_key="token", http_client=client)

    with pytest.raises(ConversionError, match="failed during processing"):
        provider.convert(input_path, output_path)


def test_zamzar_polling_timeout(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Ensure polling gives up after the configured number of attempts."""
    input_path = tmp_path / "sample.docx"
    input_path.write_text("hello", encoding="utf-8")
    output_path = tmp_path / "output.pdf"

    create_response = httpx.Response(201, json={"id": "conv-1"})
    poll_response = httpx.Response(200, json={"status": "pending"})
    client = DummyClient([create_response, poll_response])
    provider = ZamzarProvider(api_key="token", http_client=client, poll_timeout=1)
    monkeypatch.setattr("pdf_remote_converter.providers.zamzar.time.sleep", lambda _seconds: None)

    with pytest.raises(ConversionError, match="polling timed out after 1s"):
        provider.convert(input_path, output_path)


def test_zamzar_quota_reads_credits_header() -> None:
    """Ensure the remaining credits are read from the response headers."""
    response = httpx.Response(
        200,
        json={},
        headers={
            "Zamzar-Credits-Remaining": "17",
            "Zamzar-Test-Credits-Remaining": "3",
            "X-RateLimit-Limit": "60",
            "X-RateLimit-Remaining": "58",
            "X-RateLimit-Reset": "1700000000",
        },
    )
    provider = ZamzarProvider(api_key="token", http_client=DummyClient([response]))

    info = provider.get_quota()

    assert info.remaining == 17
    assert info.unit == "credits"
    assert info.source is QuotaSource.REMOTE
    assert provider.quota_remaining == 17
    assert dict(info.extras)["rate limit"] == "60"
    assert dict(info.extras)["test credits remaining"] == "3"


def test_zamzar_quota_falls_back_to_test_credits_header() -> None:
    """Ensure the sandbox credit header is used when the production one is absent."""
    response = httpx.Response(200, json={}, headers={"Zamzar-Test-Credits-Remaining": "5"})
    provider = ZamzarProvider(api_key="token", http_client=DummyClient([response]))

    info = provider.get_quota()

    assert info.remaining == 5


def test_zamzar_quota_without_credits_header() -> None:
    """Ensure a response without credit headers reports no remaining credits."""
    provider = ZamzarProvider(api_key="token", http_client=DummyClient([httpx.Response(200, json={})]))

    info = provider.get_quota()

    assert info.remaining is None
    assert info.source is QuotaSource.REMOTE
    assert "remaining-credits header" in (info.detail or "")


def test_zamzar_quota_ignores_non_numeric_header() -> None:
    """Ensure a non-numeric credit header is ignored rather than raising."""
    response = httpx.Response(200, json={}, headers={"Zamzar-Credits-Remaining": "many"})
    provider = ZamzarProvider(api_key="token", http_client=DummyClient([response]))

    info = provider.get_quota()

    assert info.remaining is None
