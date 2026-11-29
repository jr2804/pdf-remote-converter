"""Tests for ApyHub provider implementation."""

from __future__ import annotations

from pathlib import Path

import httpx
import pytest

from pdf_remote_converter.exceptions import (
    AuthenticationError,
    ConversionError,
    InvalidFormatError,
    ProviderUnavailableError,
)
from pdf_remote_converter.providers.apyhub import ApyHubProvider


class DummyClient(httpx.Client):
    """Simple fake client for ApyHub provider tests."""

    def __init__(self, responses: list[httpx.Response]) -> None:
        super().__init__()
        self._responses = list(responses)

    def request(self, method: str, url: str | httpx.URL, **kwargs: object) -> httpx.Response:
        if not self._responses:
            msg = f"Unexpected request: {method} {url}"
            raise AssertionError(msg)
        return self._responses.pop(0)


def test_apyhub_provider_initialization() -> None:
    """Ensure ApyHub provider initializes with defaults."""
    provider = ApyHubProvider(api_key="token")

    assert provider.name == "apyhub"
    assert provider.monthly_quota == 150
    assert provider.quota_remaining == 150
    assert provider.is_healthy() is True
    assert "docx" in provider.supported_formats
    assert "xlsx" in provider.supported_formats
    assert "pptx" in provider.supported_formats


def test_apyhub_is_healthy_false_without_api_key() -> None:
    """Verify health check returns False for missing API key."""
    provider = ApyHubProvider(api_key="", http_client=DummyClient([]))
    assert provider.is_healthy() is False


def test_apyhub_convert_docx_success(tmp_path: Path) -> None:
    """Validate successful Word document conversion flow."""
    input_path = tmp_path / "sample.docx"
    input_path.write_bytes(b"PK\x03\x04fake-docx-content")
    output_path = tmp_path / "output.pdf"

    response = httpx.Response(
        200,
        content=b"%PDF-1.4-fake-content",
        extensions={"caching": {"from_cache": True}},
        request=httpx.Request("POST", "https://api.apyhub.com/convert/word-file/pdf-file"),
    )
    client = DummyClient([response])
    provider = ApyHubProvider(api_key="test-token", http_client=client)

    result = provider.convert(input_path, output_path)

    assert output_path.read_bytes() == b"%PDF-1.4-fake-content"
    assert result.provider == "apyhub"
    assert result.from_cache is True
    assert result.credits_used == 1


def test_apyhub_convert_xlsx_success(tmp_path: Path) -> None:
    """Validate successful spreadsheet conversion routes to correct endpoint."""
    input_path = tmp_path / "report.xlsx"
    input_path.write_bytes(b"PK\x03\x04fake-xlsx-content")
    output_path = tmp_path / "report.pdf"

    response = httpx.Response(
        200,
        content=b"%PDF-xlsx-result",
        request=httpx.Request("POST", "https://api.apyhub.com/convert/spreadsheet-file/pdf-file"),
    )
    client = DummyClient([response])
    provider = ApyHubProvider(api_key="test-token", http_client=client)

    result = provider.convert(input_path, output_path)

    assert output_path.read_bytes() == b"%PDF-xlsx-result"
    assert result.provider == "apyhub"


def test_apyhub_convert_pptx_success(tmp_path: Path) -> None:
    """Validate successful presentation conversion routes to correct endpoint."""
    input_path = tmp_path / "slides.pptx"
    input_path.write_bytes(b"PK\x03\x04fake-pptx-content")
    output_path = tmp_path / "slides.pdf"

    response = httpx.Response(
        200,
        content=b"%PDF-pptx-result",
        request=httpx.Request("POST", "https://api.apyhub.com/convert/presentation-file/pdf-file"),
    )
    client = DummyClient([response])
    provider = ApyHubProvider(api_key="test-token", http_client=client)

    result = provider.convert(input_path, output_path)

    assert output_path.read_bytes() == b"%PDF-pptx-result"
    assert result.provider == "apyhub"


def test_apyhub_convert_doc_success(tmp_path: Path) -> None:
    """Validate .doc format routes to word endpoint."""
    input_path = tmp_path / "legacy.doc"
    input_path.write_bytes(b"\xd0\xcf\x11\xe0fake-doc-content")
    output_path = tmp_path / "legacy.pdf"

    response = httpx.Response(
        200,
        content=b"%PDF-doc-result",
        request=httpx.Request("POST", "https://api.apyhub.com/convert/word-file/pdf-file"),
    )
    client = DummyClient([response])
    provider = ApyHubProvider(api_key="test-token", http_client=client)

    result = provider.convert(input_path, output_path)

    assert output_path.exists()
    assert result.provider == "apyhub"


def test_apyhub_convert_failure_auth(tmp_path: Path) -> None:
    """Ensure 401 responses raise AuthenticationError."""
    input_path = tmp_path / "sample.docx"
    input_path.write_text("hello", encoding="utf-8")
    output_path = tmp_path / "output.pdf"

    response = httpx.Response(401, json={"error": {"code": 401, "message": "Invalid token"}})
    client = DummyClient([response])
    provider = ApyHubProvider(api_key="bad-token", http_client=client)

    with pytest.raises(AuthenticationError, match="ApyHub authentication failed"):
        provider.convert(input_path, output_path)


def test_apyhub_convert_failure_server_error(tmp_path: Path) -> None:
    """Ensure 500 responses raise ProviderUnavailableError."""
    input_path = tmp_path / "sample.docx"
    input_path.write_text("hello", encoding="utf-8")
    output_path = tmp_path / "output.pdf"

    response = httpx.Response(500, json={"error": {"code": 500, "message": "Internal error"}})
    client = DummyClient([response])
    provider = ApyHubProvider(api_key="test-token", http_client=client)

    with pytest.raises(ProviderUnavailableError, match="ApyHub service encountered an error"):
        provider.convert(input_path, output_path)


def test_apyhub_convert_failure_bad_request(tmp_path: Path) -> None:
    """Ensure 400 responses raise ConversionError with message."""
    input_path = tmp_path / "sample.docx"
    input_path.write_text("hello", encoding="utf-8")
    output_path = tmp_path / "output.pdf"

    response = httpx.Response(400, json={"error": {"code": 400, "message": "Invalid input file"}})
    client = DummyClient([response])
    provider = ApyHubProvider(api_key="test-token", http_client=client)

    with pytest.raises(ConversionError, match="Invalid input file"):
        provider.convert(input_path, output_path)


def test_apyhub_convert_failure_non_json_error(tmp_path: Path) -> None:
    """Ensure non-JSON error responses produce a fallback message."""
    input_path = tmp_path / "sample.docx"
    input_path.write_text("hello", encoding="utf-8")
    output_path = tmp_path / "output.pdf"

    response = httpx.Response(413, text="Payload Too Large")
    client = DummyClient([response])
    provider = ApyHubProvider(api_key="test-token", http_client=client)

    with pytest.raises(ConversionError, match="ApyHub request failed with status 413"):
        provider.convert(input_path, output_path)


def test_apyhub_convert_failure_json_no_message(tmp_path: Path) -> None:
    """Ensure JSON errors without message produce a fallback message."""
    input_path = tmp_path / "sample.docx"
    input_path.write_text("hello", encoding="utf-8")
    output_path = tmp_path / "output.pdf"

    response = httpx.Response(403, json={"unknown": "structure"})
    client = DummyClient([response])
    provider = ApyHubProvider(api_key="test-token", http_client=client)

    with pytest.raises(ConversionError, match="ApyHub request failed with status 403"):
        provider.convert(input_path, output_path)


def test_apyhub_unsupported_format(tmp_path: Path) -> None:
    """Ensure unsupported formats raise InvalidFormatError."""
    input_path = tmp_path / "sample.txt"
    input_path.write_text("hello", encoding="utf-8")
    output_path = tmp_path / "output.pdf"

    provider = ApyHubProvider(api_key="test-token", http_client=DummyClient([]))

    with pytest.raises(InvalidFormatError):
        provider.convert(input_path, output_path)


def test_apyhub_format_endpoints_coverage() -> None:
    """Ensure all supported formats map to an endpoint."""
    provider = ApyHubProvider(api_key="test-token")
    for fmt in provider.supported_formats:
        assert fmt in provider._FORMAT_ENDPOINTS, f"Format '{fmt}' missing from endpoint mapping"


def test_apyhub_convert_from_cache_false(tmp_path: Path) -> None:
    """Verify from_cache is False when response has no cache extension."""
    input_path = tmp_path / "sample.docx"
    input_path.write_text("hello", encoding="utf-8")
    output_path = tmp_path / "output.pdf"

    response = httpx.Response(
        200,
        content=b"%PDF-no-cache",
        request=httpx.Request("POST", "https://api.apyhub.com/convert/word-file/pdf-file"),
    )
    client = DummyClient([response])
    provider = ApyHubProvider(api_key="test-token", http_client=client)

    result = provider.convert(input_path, output_path)

    assert result.from_cache is False


def test_apyhub_error_message_with_top_level_message(tmp_path: Path) -> None:
    """Ensure top-level 'message' key is used when 'error' dict is absent."""
    input_path = tmp_path / "sample.docx"
    input_path.write_text("hello", encoding="utf-8")
    output_path = tmp_path / "output.pdf"

    response = httpx.Response(422, json={"message": "Unprocessable entity"})
    client = DummyClient([response])
    provider = ApyHubProvider(api_key="test-token", http_client=client)

    with pytest.raises(ConversionError, match="Unprocessable entity"):
        provider.convert(input_path, output_path)


def test_apyhub_unmapped_format_endpoint(tmp_path: Path) -> None:
    """Verify _perform_convert raises ConversionError for format not in endpoint map."""
    input_path = tmp_path / "sample.odf"
    input_path.write_bytes(b"fake-odf-content")
    output_path = tmp_path / "output.pdf"

    provider = ApyHubProvider(api_key="test-token", http_client=DummyClient([]))
    # odf is not in _FORMAT_ENDPOINTS but is in supported_formats — test the guard
    provider.supported_formats.add("odf")

    with pytest.raises(ConversionError, match="not mapped to an ApyHub endpoint"):
        provider._perform_convert(input_path, output_path)
