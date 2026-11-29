"""Tests for CloudConvert provider implementation."""

from __future__ import annotations

from pathlib import Path

import httpx
import pytest

from pdf_remote_converter.exceptions import (
    AuthenticationError,
    ConversionError,
    InvalidFormatError,
    QuotaExceededError,
)
from pdf_remote_converter.providers.cloudconvert import CloudConvertProvider
from pdf_remote_converter.providers.models import QuotaSource


class DummyClient(httpx.Client):
    """Simple fake client for CloudConvert provider tests."""

    def __init__(self, responses: list[httpx.Response]) -> None:
        super().__init__()
        self._responses = list(responses)

    def request(self, method: str, url: str | httpx.URL, **kwargs: object) -> httpx.Response:
        if not self._responses:
            msg = f"Unexpected request: {method} {url}"
            raise AssertionError(msg)
        return self._responses.pop(0)

    def get(self, url: str | httpx.URL, **kwargs: object) -> httpx.Response:
        if not self._responses:
            msg = f"Unexpected GET request: {url}"
            raise AssertionError(msg)
        return self._responses.pop(0)


def test_cloudconvert_provider_initialization() -> None:
    """Ensure CloudConvert provider initializes with defaults."""
    provider = CloudConvertProvider(api_key="token")

    assert provider.name == "cloudconvert"
    assert provider.monthly_quota == 300
    assert provider.is_healthy() is True
    assert "docx" in provider.supported_formats


def test_cloudconvert_convert_success(tmp_path: Path) -> None:
    """Validate successful conversion flow."""
    input_path = tmp_path / "sample.docx"
    input_path.write_text("hello", encoding="utf-8")
    output_path = tmp_path / "output.pdf"

    create_response = httpx.Response(
        201,
        json={
            "data": {
                "id": "job-1",
                "tasks": [
                    {
                        "operation": "import/upload",
                        "result": {
                            "form": {
                                "url": "https://upload",
                                "parameters": {"key": "value"},
                            }
                        },
                    }
                ],
            }
        },
        extensions={"caching": {"from_cache": True}},
    )
    upload_response = httpx.Response(200)
    poll_response = httpx.Response(
        200,
        json={
            "data": {
                "id": "job-1",
                "status": "finished",
                "tasks": [
                    {
                        "operation": "export/url",
                        "result": {"files": [{"url": "https://download"}]},
                    }
                ],
            }
        },
    )
    download_response = httpx.Response(200, content=b"%PDF", request=httpx.Request("GET", "https://download"))

    client = DummyClient([create_response, upload_response, poll_response, download_response])
    provider = CloudConvertProvider(api_key="token", http_client=client)

    result = provider.convert(input_path, output_path)

    assert output_path.read_bytes() == b"%PDF"
    assert result.provider == "cloudconvert"
    assert result.from_cache is True
    assert result.credits_used == 1


def test_cloudconvert_convert_failure_quota(tmp_path: Path) -> None:
    """Ensure quota errors raise the expected exception."""
    input_path = tmp_path / "sample.docx"
    input_path.write_text("hello", encoding="utf-8")
    output_path = tmp_path / "output.pdf"

    response = httpx.Response(402, json={"message": "Quota exceeded"})
    client = DummyClient([response])
    provider = CloudConvertProvider(api_key="token", http_client=client)

    with pytest.raises(QuotaExceededError):
        provider.convert(input_path, output_path)


def test_cloudconvert_convert_failure_auth(tmp_path: Path) -> None:
    """Ensure auth errors raise the expected exception."""
    input_path = tmp_path / "sample.docx"
    input_path.write_text("hello", encoding="utf-8")
    output_path = tmp_path / "output.pdf"

    response = httpx.Response(401, json={"message": "Unauthorized"})
    client = DummyClient([response])
    provider = CloudConvertProvider(api_key="token", http_client=client)

    with pytest.raises(AuthenticationError):
        provider.convert(input_path, output_path)


def test_cloudconvert_unsupported_format(tmp_path: Path) -> None:
    """Ensure unsupported formats raise InvalidFormatError."""
    input_path = tmp_path / "sample.txt"
    input_path.write_text("hello", encoding="utf-8")
    output_path = tmp_path / "output.pdf"

    provider = CloudConvertProvider(api_key="token", http_client=DummyClient([]))

    with pytest.raises(InvalidFormatError):
        provider.convert(input_path, output_path)


def test_cloudconvert_is_healthy() -> None:
    """Verify health check behavior for missing API key."""
    provider = CloudConvertProvider(api_key="", http_client=DummyClient([]))

    assert provider.is_healthy() is False


def test_cloudconvert_generic_error_status(tmp_path: Path) -> None:
    """Ensure an unmapped error status raises ConversionError with the API message."""
    input_path = tmp_path / "sample.docx"
    input_path.write_text("hello", encoding="utf-8")
    output_path = tmp_path / "output.pdf"

    response = httpx.Response(400, json={"message": "Bad request"})
    provider = CloudConvertProvider(api_key="token", http_client=DummyClient([response]))

    with pytest.raises(ConversionError, match="Bad request"):
        provider.convert(input_path, output_path)


def test_cloudconvert_generic_error_quota_message(tmp_path: Path) -> None:
    """Ensure a quota message in an unmapped error status raises QuotaExceededError."""
    input_path = tmp_path / "sample.docx"
    input_path.write_text("hello", encoding="utf-8")
    output_path = tmp_path / "output.pdf"

    response = httpx.Response(400, json={"message": "Your quota is exhausted"})
    provider = CloudConvertProvider(api_key="token", http_client=DummyClient([response]))

    with pytest.raises(QuotaExceededError, match="quota"):
        provider.convert(input_path, output_path)


def test_cloudconvert_generic_error_credit_message(tmp_path: Path) -> None:
    """Ensure a credit message in an unmapped error status raises QuotaExceededError."""
    input_path = tmp_path / "sample.docx"
    input_path.write_text("hello", encoding="utf-8")
    output_path = tmp_path / "output.pdf"

    response = httpx.Response(400, json={"message": "Not enough credits left"})
    provider = CloudConvertProvider(api_key="token", http_client=DummyClient([response]))

    with pytest.raises(QuotaExceededError, match="credits"):
        provider.convert(input_path, output_path)


def test_cloudconvert_error_message_from_error_field(tmp_path: Path) -> None:
    """Ensure the error field is used when no message field is present."""
    input_path = tmp_path / "sample.docx"
    input_path.write_text("hello", encoding="utf-8")
    output_path = tmp_path / "output.pdf"

    response = httpx.Response(400, json={"error": "error-detail"})
    provider = CloudConvertProvider(api_key="token", http_client=DummyClient([response]))

    with pytest.raises(ConversionError, match="error-detail"):
        provider.convert(input_path, output_path)


def test_cloudconvert_error_message_without_message_field(tmp_path: Path) -> None:
    """Ensure a fallback message is used when the payload has no message."""
    input_path = tmp_path / "sample.docx"
    input_path.write_text("hello", encoding="utf-8")
    output_path = tmp_path / "output.pdf"

    response = httpx.Response(400, json={"detail": "no message here"})
    provider = CloudConvertProvider(api_key="token", http_client=DummyClient([response]))

    with pytest.raises(ConversionError, match="status 400"):
        provider.convert(input_path, output_path)


def test_cloudconvert_error_message_non_json(tmp_path: Path) -> None:
    """Ensure a fallback message is used for non-JSON error responses."""
    input_path = tmp_path / "sample.docx"
    input_path.write_text("hello", encoding="utf-8")
    output_path = tmp_path / "output.pdf"

    response = httpx.Response(400, text="<html>gateway error</html>")
    provider = CloudConvertProvider(api_key="token", http_client=DummyClient([response]))

    with pytest.raises(ConversionError, match="status 400"):
        provider.convert(input_path, output_path)


def test_cloudconvert_response_not_valid_json(tmp_path: Path) -> None:
    """Ensure a non-JSON job response raises ConversionError."""
    input_path = tmp_path / "sample.docx"
    input_path.write_text("hello", encoding="utf-8")
    output_path = tmp_path / "output.pdf"

    response = httpx.Response(201, text="<html>not json</html>")
    provider = CloudConvertProvider(api_key="token", http_client=DummyClient([response]))

    with pytest.raises(ConversionError, match="not valid JSON"):
        provider.convert(input_path, output_path)


def test_cloudconvert_response_missing_data_payload(tmp_path: Path) -> None:
    """Ensure a job response without a data object raises ConversionError."""
    input_path = tmp_path / "sample.docx"
    input_path.write_text("hello", encoding="utf-8")
    output_path = tmp_path / "output.pdf"

    response = httpx.Response(201, json={"data": "not-a-dict"})
    provider = CloudConvertProvider(api_key="token", http_client=DummyClient([response]))

    with pytest.raises(ConversionError, match="missing data payload"):
        provider.convert(input_path, output_path)


def test_cloudconvert_upload_url_missing(tmp_path: Path) -> None:
    """Ensure an empty upload URL raises ConversionError."""
    input_path = tmp_path / "sample.docx"
    input_path.write_text("hello", encoding="utf-8")
    output_path = tmp_path / "output.pdf"

    create_response = httpx.Response(
        201,
        json={
            "data": {
                "id": "job-1",
                "tasks": [_import_task({"url": ""})],
            }
        },
    )
    provider = CloudConvertProvider(api_key="token", http_client=DummyClient([create_response]))

    with pytest.raises(ConversionError, match="upload URL missing"):
        provider.convert(input_path, output_path)


def test_cloudconvert_job_unexpected_status(tmp_path: Path) -> None:
    """Ensure an unexpected job status raises ConversionError."""
    input_path = tmp_path / "sample.docx"
    input_path.write_text("hello", encoding="utf-8")
    output_path = tmp_path / "output.pdf"

    create_response = httpx.Response(
        201,
        json={
            "data": {
                "id": "job-1",
                "tasks": [_import_task({"url": "https://upload", "parameters": {}})],
            }
        },
    )
    upload_response = httpx.Response(200)
    poll_response = httpx.Response(
        200,
        json={"data": {"id": "job-1", "status": "pending", "tasks": []}},
    )
    client = DummyClient([create_response, upload_response, poll_response])
    provider = CloudConvertProvider(api_key="token", http_client=client)

    with pytest.raises(ConversionError, match="unexpected status: pending"):
        provider.convert(input_path, output_path)


def test_cloudconvert_export_result_missing_files(tmp_path: Path) -> None:
    """Ensure an export result without files raises ConversionError."""
    input_path = tmp_path / "sample.docx"
    input_path.write_text("hello", encoding="utf-8")
    output_path = tmp_path / "output.pdf"

    create_response = httpx.Response(
        201,
        json={
            "data": {
                "id": "job-1",
                "tasks": [_import_task({"url": "https://upload", "parameters": {}})],
            }
        },
    )
    upload_response = httpx.Response(200)
    poll_response = httpx.Response(
        200,
        json={"data": {"id": "job-1", "status": "finished", "tasks": [_export_task([])]}},
    )
    client = DummyClient([create_response, upload_response, poll_response])
    provider = CloudConvertProvider(api_key="token", http_client=client)

    with pytest.raises(ConversionError, match="missing files"):
        provider.convert(input_path, output_path)


def test_cloudconvert_export_file_url_missing(tmp_path: Path) -> None:
    """Ensure an export file without a download URL raises ConversionError."""
    input_path = tmp_path / "sample.docx"
    input_path.write_text("hello", encoding="utf-8")
    output_path = tmp_path / "output.pdf"

    create_response = httpx.Response(
        201,
        json={
            "data": {
                "id": "job-1",
                "tasks": [_import_task({"url": "https://upload", "parameters": {}})],
            }
        },
    )
    upload_response = httpx.Response(200)
    poll_response = httpx.Response(
        200,
        json={
            "data": {
                "id": "job-1",
                "status": "finished",
                "tasks": [_export_task([{"name": "result.pdf"}])],
            }
        },
    )
    client = DummyClient([create_response, upload_response, poll_response])
    provider = CloudConvertProvider(api_key="token", http_client=client)

    with pytest.raises(ConversionError, match="file URL missing"):
        provider.convert(input_path, output_path)


def _import_task(form: dict[str, object]) -> dict[str, object]:
    """Return an import/upload task payload for the given upload form."""
    return {"operation": "import/upload", "result": {"form": form}}


def _export_task(files: list[dict[str, object]]) -> dict[str, object]:
    """Return an export/url task payload for the given result files."""
    return {"operation": "export/url", "result": {"files": files}}


def test_cloudconvert_normalize_tasks_from_dict() -> None:
    """Ensure tasks given as a mapping are normalized into a list."""
    tasks = CloudConvertProvider._normalize_tasks({"task-1": {"operation": "convert"}})

    assert tasks == [{"operation": "convert"}]


def test_cloudconvert_normalize_tasks_from_unsupported_type() -> None:
    """Ensure tasks of an unsupported type are normalized into an empty list."""
    assert CloudConvertProvider._normalize_tasks("not-tasks") == []
    assert CloudConvertProvider._normalize_tasks(None) == []


def test_cloudconvert_quota_reports_remaining_credits() -> None:
    """Ensure the remaining conversion credits are read from the user endpoint."""
    user_response = httpx.Response(200, json={"data": {"id": 1, "email": "me@example.com", "credits": 42}})
    client = DummyClient([user_response])
    provider = CloudConvertProvider(api_key="token", http_client=client)

    info = provider.get_quota()

    assert info.provider == "cloudconvert"
    assert info.remaining == 42
    assert info.limit is None
    assert info.unit == "credits"
    assert info.source is QuotaSource.REMOTE
    assert provider.quota_remaining == 42


def test_cloudconvert_quota_requires_credits_field() -> None:
    """Ensure a user response without credits is an error."""
    client = DummyClient([httpx.Response(200, json={"data": {"id": 1}})])
    provider = CloudConvertProvider(api_key="token", http_client=client)

    with pytest.raises(ConversionError, match="credits count"):
        provider.get_quota()
