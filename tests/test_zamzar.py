"""Tests for Zamzar provider implementation."""

from __future__ import annotations

from pathlib import Path

import httpx
import pytest

from pdf_remote_converter.exceptions import (
    AuthenticationError,
    FileTooLargeError,
    InvalidFormatError,
    QuotaExceededError,
)
from pdf_remote_converter.providers.zamzar import ZamzarProvider


class DummyClient:
    """Simple fake client for Zamzar provider tests."""

    def __init__(self, responses: list[httpx.Response]) -> None:
        self._responses = list(responses)

    def request(self, method: str, url: str, **kwargs: object) -> httpx.Response:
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

    upload_response = httpx.Response(201, json={"id": "file-1"}, extensions={"from_cache": True})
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
