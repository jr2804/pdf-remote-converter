"""Tests for CloudConvert provider implementation."""

from __future__ import annotations

from pathlib import Path

import httpx
import pytest

from pdf_remote_converter.exceptions import (
    AuthenticationError,
    InvalidFormatError,
    QuotaExceededError,
)
from pdf_remote_converter.providers.cloudconvert import CloudConvertProvider


class DummyClient:
    """Simple fake client for CloudConvert provider tests."""

    def __init__(self, responses: list[httpx.Response]) -> None:
        self._responses = list(responses)

    def request(self, method: str, url: str, **kwargs: object) -> httpx.Response:
        if not self._responses:
            msg = f"Unexpected request: {method} {url}"
            raise AssertionError(msg)
        return self._responses.pop(0)

    def get(self, url: str, **kwargs: object) -> httpx.Response:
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
        extensions={"from_cache": True},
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
