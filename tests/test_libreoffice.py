"""Tests for the self-hosted LibreOffice provider implementation."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import httpx
import pytest

from pdf_remote_converter.exceptions import (
    ConversionError,
    InvalidFormatError,
    ProviderUnavailableError,
)
from pdf_remote_converter.providers.libreoffice import LibreOfficeProvider
from pdf_remote_converter.providers.models import QuotaSource

PDF_BYTES = b"%PDF-1.7\n%%EOF\n"


def test_libreoffice_provider_defaults() -> None:
    """Ensure the provider initializes with the default endpoint."""
    provider = LibreOfficeProvider(http_client=httpx.Client())

    assert provider.name == "libreoffice"
    assert provider.base_url == "http://localhost:3000"
    assert provider.monthly_quota == 0
    assert provider.is_healthy() is True
    assert provider.supported_formats == {"doc", "docx", "xls", "xlsx", "ppt", "pptx", "odt", "ods", "odp"}


def test_libreoffice_provider_strips_trailing_slash() -> None:
    """Ensure a trailing slash in the base URL does not double up in the path."""
    provider = LibreOfficeProvider("http://gotenberg:3000/", http_client=httpx.Client())

    assert provider.base_url == "http://gotenberg:3000"


@pytest.mark.parametrize("suffix", ["docx", "xlsx", "pptx", "doc"])
def test_libreoffice_converts_office_formats(tmp_path: Path, suffix: str) -> None:
    """Ensure Office documents are posted to the service and stored as PDF."""
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return _pdf_response(request)

    input_path = tmp_path / f"sample.{suffix}"
    input_path.write_bytes(b"document")
    output_path = tmp_path / "output.pdf"

    result = _provider(handler).convert(input_path, output_path)

    assert result.provider == "libreoffice"
    assert result.from_cache is False
    assert output_path.read_bytes() == PDF_BYTES

    request = requests[0]
    assert request.method == "POST"
    assert str(request.url) == "http://localhost:3000/forms/libreoffice/convert"
    assert b'name="files"' in request.content
    assert f'filename="sample.{suffix}"'.encode() in request.content


@pytest.mark.parametrize("suffix", ["odt", "ods", "odp"])
def test_libreoffice_converts_open_document_formats(tmp_path: Path, suffix: str) -> None:
    """Ensure OpenDocument files are converted as well."""
    input_path = tmp_path / f"sample.{suffix}"
    input_path.write_bytes(b"document")
    output_path = tmp_path / "output.pdf"

    result = _provider(_pdf_response).convert(input_path, output_path)

    assert result.provider == "libreoffice"
    assert output_path.read_bytes() == PDF_BYTES


def test_libreoffice_rejects_unsupported_format(tmp_path: Path) -> None:
    """Ensure an unsupported format is refused before a request is sent."""
    input_path = tmp_path / "sample.txt"
    input_path.write_bytes(b"document")
    output_path = tmp_path / "output.pdf"

    with pytest.raises(InvalidFormatError):
        _provider(_pdf_response).convert(input_path, output_path)


def _pdf_response(request: httpx.Request) -> httpx.Response:
    """Answer with a minimal PDF document."""
    return httpx.Response(200, content=PDF_BYTES, headers={"content-type": "application/pdf"})


def test_libreoffice_unreachable_service(tmp_path: Path) -> None:
    """Ensure an unreachable service is reported as temporarily unavailable."""

    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("connection refused", request=request)

    input_path = tmp_path / "sample.docx"
    input_path.write_bytes(b"document")
    output_path = tmp_path / "output.pdf"

    with pytest.raises(ProviderUnavailableError, match="http://localhost:3000"):
        _provider(handler).convert(input_path, output_path)


def test_libreoffice_timeout(tmp_path: Path) -> None:
    """Ensure a service that does not answer in time is reported as unavailable."""

    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("timed out", request=request)

    input_path = tmp_path / "sample.docx"
    input_path.write_bytes(b"document")
    output_path = tmp_path / "output.pdf"

    with pytest.raises(ProviderUnavailableError, match="did not answer"):
        _provider(handler).convert(input_path, output_path)


def test_libreoffice_rejected_document(tmp_path: Path) -> None:
    """Ensure a rejected document reports the message of the service."""

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(400, text="Invalid form data: no file uploaded")

    input_path = tmp_path / "sample.docx"
    input_path.write_bytes(b"document")
    output_path = tmp_path / "output.pdf"

    with pytest.raises(ConversionError, match="no file uploaded"):
        _provider(handler).convert(input_path, output_path)


def test_libreoffice_rejected_document_without_message(tmp_path: Path) -> None:
    """Ensure a rejection without a message still names the status code."""

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(400, content=b"")

    input_path = tmp_path / "sample.docx"
    input_path.write_bytes(b"document")
    output_path = tmp_path / "output.pdf"

    with pytest.raises(ConversionError, match="request failed with status 400"):
        _provider(handler).convert(input_path, output_path)


def test_libreoffice_server_error(tmp_path: Path) -> None:
    """Ensure a failing service is reported as temporarily unavailable."""

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(503, text="service unavailable")

    input_path = tmp_path / "sample.docx"
    input_path.write_bytes(b"document")
    output_path = tmp_path / "output.pdf"

    with pytest.raises(ProviderUnavailableError, match="status 503"):
        _provider(handler).convert(input_path, output_path)


def test_libreoffice_non_pdf_response(tmp_path: Path) -> None:
    """Ensure a response that is not a PDF is refused."""

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, text="<html>proxy error</html>", headers={"content-type": "text/html"})

    input_path = tmp_path / "sample.docx"
    input_path.write_bytes(b"document")
    output_path = tmp_path / "output.pdf"

    with pytest.raises(ConversionError, match="did not return a PDF"):
        _provider(handler).convert(input_path, output_path)


def _provider(handler: Callable[[httpx.Request], httpx.Response], base_url: str = "http://localhost:3000") -> LibreOfficeProvider:
    """Return a provider talking to the mocked service."""
    return LibreOfficeProvider(base_url, _client(handler))


def _client(handler: Callable[[httpx.Request], httpx.Response]) -> httpx.Client:
    """Return an HTTP client that answers every request with the handler."""
    return httpx.Client(transport=httpx.MockTransport(handler))


def test_libreoffice_quota_is_unavailable() -> None:
    """A self-hosted service has no provider-side allowance."""
    provider = LibreOfficeProvider(http_client=httpx.Client())

    info = provider.get_quota()

    assert info.provider == "libreoffice"
    assert info.limit is None
    assert info.remaining is None
    assert info.unit == "conversions"
    assert info.source is QuotaSource.UNAVAILABLE
    assert "Self-hosted service" in (info.detail or "")
