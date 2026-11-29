"""Tests for Adobe provider implementation."""

from __future__ import annotations

from pathlib import Path
from unittest import mock

import pytest

from pdf_remote_converter.exceptions import (
    AuthenticationError,
    ConversionError,
    InvalidFormatError,
    QuotaExceededError,
)
from pdf_remote_converter.providers.adobe import AdobeProvider


class MockAsset:
    """Mock Asset class for testing."""

    def __init__(self) -> None:
        self.asset_id = "mock-asset-id"


class DummyResultResource:
    """Minimal resource wrapper for Adobe SDK result."""

    def __init__(self, data: bytes) -> None:
        self.stream_asset = DummyStreamAsset(data)


class DummyStreamAsset:
    """Minimal stream asset wrapper for Adobe SDK result."""

    def __init__(self, data: bytes) -> None:
        self._data = data

    def get_input_stream(self) -> bytes:
        """Return stream data."""
        return self._data


class DummyCreatePDFResult:
    """Minimal CreatePDFResult wrapper for Adobe SDK."""

    def __init__(self, data: bytes) -> None:
        self._asset = MockAsset()
        self._data = data

    def get_asset(self) -> MockAsset:
        """Return the asset."""
        return self._asset


class DummyPDFServicesResponse:
    """Minimal PDFServicesResponse wrapper for Adobe SDK."""

    def __init__(self, data: bytes) -> None:
        self._result = DummyCreatePDFResult(data)

    def get_result(self) -> DummyCreatePDFResult:
        """Return the job result."""
        return self._result


def test_adobe_provider_initialization() -> None:
    """Ensure Adobe provider initializes with defaults."""
    provider = _build_provider()

    assert provider.name == "adobe"
    assert provider.monthly_quota == 500
    assert provider.is_healthy() is True
    assert "docx" in provider.supported_formats


def test_adobe_convert_success(tmp_path: Path) -> None:
    """Validate successful conversion flow."""
    input_path = tmp_path / "sample.docx"
    input_path.write_text("hello", encoding="utf-8")
    output_path = tmp_path / "output.pdf"

    dummy_response = DummyPDFServicesResponse(b"%PDF")

    with (
        mock.patch("pdf_remote_converter.providers.adobe.PDFServices") as pdf_services,
        mock.patch("pdf_remote_converter.providers.adobe.ServicePrincipalCredentials") as credentials,
        mock.patch("pdf_remote_converter.providers.adobe.CreatePDFJob"),
    ):
        credentials.return_value = object()
        pdf_instance = pdf_services.return_value
        pdf_instance.upload.return_value = mock.MagicMock()
        pdf_instance.submit.return_value = "polling-url"
        pdf_instance.get_job_result.return_value = dummy_response
        pdf_instance.get_content.return_value = DummyStreamAsset(b"%PDF")

        provider = _build_provider()
        result = provider.convert(input_path, output_path)

    assert output_path.read_bytes() == b"%PDF"
    assert result.provider == "adobe"
    assert result.from_cache is False
    assert result.credits_used == 1


def test_adobe_convert_failure_quota(tmp_path: Path) -> None:
    """Ensure quota errors raise the expected exception."""
    input_path = tmp_path / "sample.docx"
    input_path.write_text("hello", encoding="utf-8")
    output_path = tmp_path / "output.pdf"

    with (
        mock.patch("pdf_remote_converter.providers.adobe.PDFServices") as pdf_services,
        mock.patch("pdf_remote_converter.providers.adobe.ServicePrincipalCredentials") as credentials,
        mock.patch(
            "pdf_remote_converter.providers.adobe.ServiceUsageException",
            new=RuntimeError,
        ),
        mock.patch("pdf_remote_converter.providers.adobe.CreatePDFJob"),
    ):
        credentials.return_value = object()
        pdf_instance = pdf_services.return_value
        pdf_instance.upload.return_value = mock.MagicMock()
        pdf_instance.submit.side_effect = RuntimeError("Quota exceeded")

        provider = _build_provider()

        with pytest.raises(QuotaExceededError):
            provider.convert(input_path, output_path)


def test_adobe_convert_failure_auth(tmp_path: Path) -> None:
    """Ensure auth errors raise the expected exception."""
    input_path = tmp_path / "sample.docx"
    input_path.write_text("hello", encoding="utf-8")
    output_path = tmp_path / "output.pdf"

    with (
        mock.patch("pdf_remote_converter.providers.adobe.PDFServices") as pdf_services,
        mock.patch("pdf_remote_converter.providers.adobe.ServicePrincipalCredentials") as credentials,
        mock.patch(
            "pdf_remote_converter.providers.adobe.ServiceApiException",
            new=RuntimeError,
        ),
    ):
        credentials.return_value = object()
        pdf_instance = pdf_services.return_value
        pdf_instance.upload.side_effect = RuntimeError("Unauthorized")

        provider = _build_provider()

        with pytest.raises(AuthenticationError):
            provider.convert(input_path, output_path)


def test_adobe_unsupported_format(tmp_path: Path) -> None:
    """Ensure unsupported formats raise InvalidFormatError."""
    input_path = tmp_path / "sample.txt"
    input_path.write_text("hello", encoding="utf-8")
    output_path = tmp_path / "output.pdf"

    provider = _build_provider()

    with pytest.raises(InvalidFormatError):
        provider.convert(input_path, output_path)


def test_adobe_is_healthy() -> None:
    """Verify health check behavior for missing credentials."""
    provider = AdobeProvider(client_id="", client_secret="")

    assert provider.is_healthy() is False


def test_adobe_convert_failure_sdk_exception(tmp_path: Path) -> None:
    """Ensure SDK failures raise ConversionError."""
    input_path = tmp_path / "sample.docx"
    input_path.write_text("hello", encoding="utf-8")
    output_path = tmp_path / "output.pdf"

    with (
        mock.patch("pdf_remote_converter.providers.adobe.PDFServices") as pdf_services,
        mock.patch("pdf_remote_converter.providers.adobe.ServicePrincipalCredentials") as credentials,
        mock.patch(
            "pdf_remote_converter.providers.adobe.SdkException",
            new=RuntimeError,
        ),
        mock.patch("pdf_remote_converter.providers.adobe.CreatePDFJob"),
    ):
        credentials.return_value = object()
        pdf_instance = pdf_services.return_value
        pdf_instance.upload.side_effect = RuntimeError("SDK exploded")

        provider = _build_provider()

        with pytest.raises(ConversionError, match="Adobe SDK failed"):
            provider.convert(input_path, output_path)


def test_adobe_convert_failure_os_error(tmp_path: Path) -> None:
    """Ensure file access errors raise ConversionError."""
    input_path = tmp_path / "sample.docx"
    input_path.write_text("hello", encoding="utf-8")
    output_path = tmp_path / "output.pdf"

    with (
        mock.patch("pdf_remote_converter.providers.adobe.PDFServices") as pdf_services,
        mock.patch("pdf_remote_converter.providers.adobe.ServicePrincipalCredentials") as credentials,
        mock.patch("pdf_remote_converter.providers.adobe.CreatePDFJob"),
    ):
        credentials.return_value = object()
        pdf_instance = pdf_services.return_value
        pdf_instance.upload.side_effect = OSError("disk on fire")

        provider = _build_provider()

        with pytest.raises(ConversionError, match="file access error"):
            provider.convert(input_path, output_path)


def test_adobe_unsupported_media_type(tmp_path: Path) -> None:
    """Ensure an unsupported input format raises InvalidFormatError."""
    input_path = tmp_path / "sample.txt"
    input_path.write_text("hello", encoding="utf-8")
    output_path = tmp_path / "output.pdf"

    with (
        mock.patch("pdf_remote_converter.providers.adobe.PDFServices"),
        mock.patch("pdf_remote_converter.providers.adobe.ServicePrincipalCredentials"),
    ):
        provider = _build_provider()

        with pytest.raises(InvalidFormatError, match="not supported by Adobe"):
            provider._perform_convert(input_path, output_path)


def _build_provider() -> AdobeProvider:
    # Test credentials - not real values
    return AdobeProvider(client_id="test_client_id", client_secret="test_secret_value")  # noqa: S106
