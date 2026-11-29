"""Extended tests for provider error paths and edge cases."""

from __future__ import annotations

from pathlib import Path

import httpx
import pytest

from pdf_remote_converter.exceptions import (
    AuthenticationError,
    ConversionError,
    FileTooLargeError,
    ProviderUnavailableError,
    QuotaExceededError,
    RateLimitError,
)
from pdf_remote_converter.providers.cloudconvert import CloudConvertProvider
from pdf_remote_converter.providers.zamzar import ZamzarProvider


class DummyClient(httpx.Client):
    """Simple fake client for testing."""

    def __init__(self, responses: list[httpx.Response]) -> None:
        super().__init__()
        self._responses = list(responses)

    def request(self, method: str, url: str | httpx.URL, **kwargs: object) -> httpx.Response:
        if not self._responses:
            msg = f"Unexpected request: {method} {url}"
            raise AssertionError(msg)
        return self._responses.pop(0)


# ============================================================================
# CloudConvert Provider Extended Tests
# ============================================================================


def test_cloudconvert_http_401_auth_error(tmp_path: Path) -> None:
    """Test CloudConvert authentication error (401)."""
    input_path = tmp_path / "sample.docx"
    input_path.write_text("hello", encoding="utf-8")
    output_path = tmp_path / "output.pdf"

    response = httpx.Response(401, json={"error": "Invalid API key"})
    client = DummyClient([response])
    provider = CloudConvertProvider(api_key="invalid-key", http_client=client)

    with pytest.raises(AuthenticationError):
        provider.convert(input_path, output_path)


def test_cloudconvert_http_402_quota_error(tmp_path: Path) -> None:
    """Test CloudConvert quota exceeded error (402)."""
    input_path = tmp_path / "sample.docx"
    input_path.write_text("hello", encoding="utf-8")
    output_path = tmp_path / "output.pdf"

    response = httpx.Response(402, json={"error": "Insufficient credits"})
    client = DummyClient([response])
    provider = CloudConvertProvider(api_key="token", http_client=client)

    with pytest.raises(QuotaExceededError):
        provider.convert(input_path, output_path)


def test_cloudconvert_http_429_rate_limit(tmp_path: Path) -> None:
    """Test CloudConvert rate limit error (429)."""
    input_path = tmp_path / "sample.docx"
    input_path.write_text("hello", encoding="utf-8")
    output_path = tmp_path / "output.pdf"

    response = httpx.Response(429, json={"error": "Too many requests"})
    client = DummyClient([response])
    provider = CloudConvertProvider(api_key="token", http_client=client)

    with pytest.raises(RateLimitError):
        provider.convert(input_path, output_path)


def test_cloudconvert_http_503_unavailable(tmp_path: Path) -> None:
    """Test CloudConvert service unavailable (503)."""
    input_path = tmp_path / "sample.docx"
    input_path.write_text("hello", encoding="utf-8")
    output_path = tmp_path / "output.pdf"

    response = httpx.Response(503, json={"error": "Service unavailable"})
    client = DummyClient([response])
    provider = CloudConvertProvider(api_key="token", http_client=client)

    with pytest.raises(ProviderUnavailableError):
        provider.convert(input_path, output_path)


def test_cloudconvert_missing_job_id_in_response(tmp_path: Path) -> None:
    """Test CloudConvert error when job ID is missing from response."""
    input_path = tmp_path / "sample.docx"
    input_path.write_text("hello", encoding="utf-8")
    output_path = tmp_path / "output.pdf"

    response = httpx.Response(
        201,
        json={"data": {"tasks": []}},  # Missing 'id' field
        extensions={"caching": {"from_cache": False}},
    )
    client = DummyClient([response])
    provider = CloudConvertProvider(api_key="token", http_client=client)

    with pytest.raises(ConversionError, match="job id"):
        provider.convert(input_path, output_path)


def test_cloudconvert_missing_import_task(tmp_path: Path) -> None:
    """Test CloudConvert error when import task is missing."""
    input_path = tmp_path / "sample.docx"
    input_path.write_text("hello", encoding="utf-8")
    output_path = tmp_path / "output.pdf"

    response = httpx.Response(
        201,
        json={
            "data": {
                "id": "job-1",
                "tasks": [
                    {"operation": "convert", "result": {}}  # No import task
                ],
            }
        },
        extensions={"caching": {"from_cache": False}},
    )
    client = DummyClient([response])
    provider = CloudConvertProvider(api_key="token", http_client=client)

    with pytest.raises(ConversionError, match="import task"):
        provider.convert(input_path, output_path)


def test_cloudconvert_missing_upload_form(tmp_path: Path) -> None:
    """Test CloudConvert error when upload form is missing."""
    input_path = tmp_path / "sample.docx"
    input_path.write_text("hello", encoding="utf-8")
    output_path = tmp_path / "output.pdf"

    response = httpx.Response(
        201,
        json={
            "data": {
                "id": "job-1",
                "tasks": [
                    {
                        "operation": "import/upload",
                        "result": None,  # Missing form
                    }
                ],
            }
        },
        extensions={"caching": {"from_cache": False}},
    )
    client = DummyClient([response])
    provider = CloudConvertProvider(api_key="token", http_client=client)

    with pytest.raises(ConversionError, match="upload form"):
        provider.convert(input_path, output_path)


def test_cloudconvert_upload_failure(tmp_path: Path) -> None:
    """Test CloudConvert file upload failure."""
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
                                "parameters": {},
                            }
                        },
                    }
                ],
            }
        },
        extensions={"caching": {"from_cache": False}},
    )
    upload_response = httpx.Response(400, json={"error": "Upload failed"})

    client = DummyClient([create_response, upload_response])
    provider = CloudConvertProvider(api_key="token", http_client=client)

    with pytest.raises(ConversionError, match="upload failed"):
        provider.convert(input_path, output_path)


def test_cloudconvert_job_error_status(tmp_path: Path) -> None:
    """Test CloudConvert job error during polling."""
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
                                "parameters": {},
                            }
                        },
                    }
                ],
            }
        },
        extensions={"caching": {"from_cache": False}},
    )
    upload_response = httpx.Response(200)
    poll_response = httpx.Response(
        200,
        json={
            "data": {
                "id": "job-1",
                "status": "error",  # Error status
                "tasks": [],
            }
        },
    )

    client = DummyClient([create_response, upload_response, poll_response])
    provider = CloudConvertProvider(api_key="token", http_client=client)

    with pytest.raises(ConversionError, match="job failed"):
        provider.convert(input_path, output_path)


def test_cloudconvert_missing_export_task(tmp_path: Path) -> None:
    """Test CloudConvert error when export task is missing."""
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
                                "parameters": {},
                            }
                        },
                    }
                ],
            }
        },
        extensions={"caching": {"from_cache": False}},
    )
    upload_response = httpx.Response(200)
    poll_response = httpx.Response(
        200,
        json={
            "data": {
                "id": "job-1",
                "status": "finished",
                "tasks": [{"operation": "convert"}],  # No export task
            }
        },
    )

    client = DummyClient([create_response, upload_response, poll_response])
    provider = CloudConvertProvider(api_key="token", http_client=client)

    with pytest.raises(ConversionError, match="export task"):
        provider.convert(input_path, output_path)


# ============================================================================
# Zamzar Provider Extended Tests
# ============================================================================


def test_zamzar_file_size_limit_exceeded(tmp_path: Path) -> None:
    """Test Zamzar rejects files over 1MB on free tier."""
    input_path = tmp_path / "large.docx"
    # Create a file larger than 1MB
    input_path.write_bytes(b"x" * (1024 * 1024 + 1))
    output_path = tmp_path / "output.pdf"

    provider = ZamzarProvider(api_key="test-key")

    with pytest.raises(FileTooLargeError, match="supports files up to"):
        provider.convert(input_path, output_path)


def test_zamzar_http_401_auth_error(tmp_path: Path) -> None:
    """Test Zamzar authentication error."""
    input_path = tmp_path / "sample.docx"
    input_path.write_text("hello", encoding="utf-8")
    output_path = tmp_path / "output.pdf"

    response = httpx.Response(401, json={"error": "Invalid API key"})
    client = DummyClient([response])
    provider = ZamzarProvider(api_key="invalid-key", http_client=client)

    with pytest.raises(AuthenticationError):
        provider.convert(input_path, output_path)


def test_zamzar_http_402_quota_error(tmp_path: Path) -> None:
    """Test Zamzar quota exceeded error."""
    input_path = tmp_path / "sample.docx"
    input_path.write_text("hello", encoding="utf-8")
    output_path = tmp_path / "output.pdf"

    response = httpx.Response(402, json={"error": "Insufficient credits"})
    client = DummyClient([response])
    provider = ZamzarProvider(api_key="token", http_client=client)

    with pytest.raises(QuotaExceededError):
        provider.convert(input_path, output_path)


def test_zamzar_http_429_rate_limit(tmp_path: Path) -> None:
    """Test Zamzar rate limit error."""
    input_path = tmp_path / "sample.docx"
    input_path.write_text("hello", encoding="utf-8")
    output_path = tmp_path / "output.pdf"

    response = httpx.Response(429, json={"error": "Too many requests"})
    client = DummyClient([response])
    provider = ZamzarProvider(api_key="token", http_client=client)

    with pytest.raises(RateLimitError):
        provider.convert(input_path, output_path)
