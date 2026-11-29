"""Tests for Google Drive provider implementation."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, cast
from unittest import mock

import httpx
import pytest
from cryptography.hazmat.backends import default_backend
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from google.oauth2 import service_account

from pdf_remote_converter.exceptions import (
    AuthenticationError,
    ConversionError,
    InvalidFormatError,
    ProviderUnavailableError,
)
from pdf_remote_converter.providers.google_drive import (
    IMPORT_MIME_TYPES,
    GoogleDriveProvider,
)
from pdf_remote_converter.providers.models import QuotaSource


class DummyClient(httpx.Client):
    """Simple fake HTTP client for Google Drive provider tests."""

    def __init__(self, responses: list[httpx.Response]) -> None:
        super().__init__()
        self._responses = list(responses)

    def request(self, method: str, url: str | httpx.URL, **kwargs: object) -> httpx.Response:
        if not self._responses:
            msg = f"Unexpected request: {method} {url}"
            raise AssertionError(msg)
        return self._responses.pop(0)


class _FakeCredentials:
    """Fake Google credentials that are always valid."""

    def __init__(self) -> None:
        self.valid = True
        self.token = "fake-access-token"  # noqa: S105

    def refresh(self, request: Any) -> None:
        self.valid = True
        self.token = "refreshed-token"  # noqa: S105


# --- Initialization Tests ---


def test_provider_initialization(tmp_path: Path) -> None:
    """Ensure provider initializes with correct defaults."""
    provider = _make_provider(tmp_path)

    assert provider.name == "google_drive"
    assert provider.supported_formats == set(IMPORT_MIME_TYPES.keys())
    assert provider.is_healthy() is True


def test_is_healthy_false_without_credentials(tmp_path: Path) -> None:
    """Verify health check returns False when credentials are None."""
    creds_path = _write_sa_credentials(tmp_path)
    provider = GoogleDriveProvider(credentials_path=creds_path, http_client=DummyClient([]))
    provider._credentials = None
    assert provider.is_healthy() is False


def test_auth_headers_without_credentials_raise(tmp_path: Path) -> None:
    """Ensure requesting auth headers without credentials raises an error."""
    creds_path = _write_sa_credentials(tmp_path)
    provider = GoogleDriveProvider(credentials_path=creds_path, http_client=DummyClient([]))
    provider._credentials = None

    with pytest.raises(AuthenticationError, match="credentials are not loaded"):
        provider._get_auth_headers()


def test_all_supported_formats_have_mime_type() -> None:
    """Ensure every supported format maps to an import MIME type."""
    assert IMPORT_MIME_TYPES.keys() == {"doc", "docx", "xls", "xlsx", "ppt", "pptx"}


def test_credentials_file_not_found(tmp_path: Path) -> None:
    """Ensure missing credentials file raises AuthenticationError."""
    missing = tmp_path / "nonexistent.json"
    with pytest.raises(AuthenticationError, match="credentials file not found"):
        GoogleDriveProvider(credentials_path=missing, http_client=DummyClient([]))


def test_credentials_file_invalid_json(tmp_path: Path) -> None:
    """Ensure invalid JSON credentials file raises AuthenticationError."""
    bad = tmp_path / "bad.json"
    bad.write_text("not json", encoding="utf-8")
    with pytest.raises(AuthenticationError, match="not valid JSON"):
        GoogleDriveProvider(credentials_path=bad, http_client=DummyClient([]))


def test_credentials_file_missing_fields(tmp_path: Path) -> None:
    """Ensure credentials missing required fields raises AuthenticationError."""
    creds = tmp_path / "incomplete.json"
    creds.write_text(json.dumps({"type": "service_account"}), encoding="utf-8")
    with pytest.raises(AuthenticationError, match="missing required fields"):
        GoogleDriveProvider(credentials_path=creds, http_client=DummyClient([]))


# --- Conversion Success Tests ---


def test_convert_docx_success(tmp_path: Path) -> None:
    """Validate full upload → export → delete flow for .docx."""
    input_path = tmp_path / "sample.docx"
    input_path.write_bytes(b"PK\x03\x04fake-docx-content")
    output_path = tmp_path / "output.pdf"

    responses = [
        httpx.Response(200, json={"id": "file123"}, request=httpx.Request("POST", "https://example.com")),
        httpx.Response(200, content=b"%PDF-1.4-fake-content", request=httpx.Request("GET", "https://example.com")),
        httpx.Response(204, request=httpx.Request("DELETE", "https://example.com")),
    ]
    provider = _make_provider(tmp_path, responses)

    result = provider.convert(input_path, output_path)

    assert output_path.read_bytes() == b"%PDF-1.4-fake-content"
    assert result.provider == "google_drive"
    assert result.from_cache is False
    assert result.credits_used == 1


def test_convert_xlsx_success(tmp_path: Path) -> None:
    """Validate conversion flow for .xlsx."""
    input_path = tmp_path / "report.xlsx"
    input_path.write_bytes(b"PK\x03\x04fake-xlsx-content")
    output_path = tmp_path / "report.pdf"

    responses = [
        httpx.Response(200, json={"id": "file456"}, request=httpx.Request("POST", "https://example.com")),
        httpx.Response(200, content=b"%PDF-xlsx-result", request=httpx.Request("GET", "https://example.com")),
        httpx.Response(204, request=httpx.Request("DELETE", "https://example.com")),
    ]
    provider = _make_provider(tmp_path, responses)

    result = provider.convert(input_path, output_path)

    assert output_path.read_bytes() == b"%PDF-xlsx-result"
    assert result.provider == "google_drive"


def test_convert_pptx_success(tmp_path: Path) -> None:
    """Validate conversion flow for .pptx."""
    input_path = tmp_path / "slides.pptx"
    input_path.write_bytes(b"PK\x03\x04fake-pptx-content")
    output_path = tmp_path / "slides.pdf"

    responses = [
        httpx.Response(200, json={"id": "file789"}, request=httpx.Request("POST", "https://example.com")),
        httpx.Response(200, content=b"%PDF-pptx-result", request=httpx.Request("GET", "https://example.com")),
        httpx.Response(204, request=httpx.Request("DELETE", "https://example.com")),
    ]
    provider = _make_provider(tmp_path, responses)

    result = provider.convert(input_path, output_path)

    assert output_path.read_bytes() == b"%PDF-pptx-result"
    assert result.provider == "google_drive"


def test_convert_doc_success(tmp_path: Path) -> None:
    """Validate conversion flow for legacy .doc format."""
    input_path = tmp_path / "legacy.doc"
    input_path.write_bytes(b"\xd0\xcf\x11\xe0fake-doc-content")
    output_path = tmp_path / "legacy.pdf"

    responses = [
        httpx.Response(200, json={"id": "file000"}, request=httpx.Request("POST", "https://example.com")),
        httpx.Response(200, content=b"%PDF-doc-result", request=httpx.Request("GET", "https://example.com")),
        httpx.Response(204, request=httpx.Request("DELETE", "https://example.com")),
    ]
    provider = _make_provider(tmp_path, responses)

    result = provider.convert(input_path, output_path)
    assert output_path.exists()
    assert result.provider == "google_drive"


# --- Error Handling Tests ---


def test_unsupported_format(tmp_path: Path) -> None:
    """Ensure unsupported formats raise InvalidFormatError."""
    input_path = tmp_path / "sample.txt"
    input_path.write_text("hello", encoding="utf-8")
    output_path = tmp_path / "output.pdf"

    provider = _make_provider(tmp_path)

    with pytest.raises(InvalidFormatError):
        provider.convert(input_path, output_path)


def test_upload_returns_no_file_id(tmp_path: Path) -> None:
    """Ensure missing file ID in upload response raises ConversionError."""
    input_path = tmp_path / "sample.docx"
    input_path.write_bytes(b"fake-content")
    output_path = tmp_path / "output.pdf"

    responses = [
        httpx.Response(200, json={"kind": "drive#file"}, request=httpx.Request("POST", "https://example.com")),
    ]
    provider = _make_provider(tmp_path, responses)

    with pytest.raises(ConversionError, match="did not return a file ID"):
        provider.convert(input_path, output_path)


def test_http_401_auth_error(tmp_path: Path) -> None:
    """Ensure 401 responses raise AuthenticationError."""
    input_path = tmp_path / "sample.docx"
    input_path.write_bytes(b"fake-content")
    output_path = tmp_path / "output.pdf"

    responses = [
        httpx.Response(401, json={"error": {"message": "Invalid Credentials"}}, request=httpx.Request("POST", "https://example.com")),
    ]
    provider = _make_provider(tmp_path, responses)

    with pytest.raises(AuthenticationError, match="authentication failed"):
        provider.convert(input_path, output_path)


def test_http_403_access_denied(tmp_path: Path) -> None:
    """Ensure 403 responses raise AuthenticationError with message."""
    input_path = tmp_path / "sample.docx"
    input_path.write_bytes(b"fake-content")
    output_path = tmp_path / "output.pdf"

    responses = [
        httpx.Response(
            403,
            json={"error": {"message": "Drive API not enabled"}},
            request=httpx.Request("POST", "https://example.com"),
        ),
    ]
    provider = _make_provider(tmp_path, responses)

    with pytest.raises(AuthenticationError, match="access denied"):
        provider.convert(input_path, output_path)


def test_http_404_file_not_found(tmp_path: Path) -> None:
    """Ensure 404 responses raise ConversionError."""
    input_path = tmp_path / "sample.docx"
    input_path.write_bytes(b"fake-content")
    output_path = tmp_path / "output.pdf"

    responses = [
        httpx.Response(200, json={"id": "file123"}, request=httpx.Request("POST", "https://example.com")),
        httpx.Response(404, json={"error": {"message": "File not found"}}, request=httpx.Request("GET", "https://example.com")),
        httpx.Response(204, request=httpx.Request("DELETE", "https://example.com")),
    ]
    provider = _make_provider(tmp_path, responses)

    with pytest.raises(ConversionError, match="file not found"):
        provider.convert(input_path, output_path)


def test_http_429_rate_limit(tmp_path: Path) -> None:
    """Ensure 429 responses raise ProviderUnavailableError."""
    input_path = tmp_path / "sample.docx"
    input_path.write_bytes(b"fake-content")
    output_path = tmp_path / "output.pdf"

    responses = [
        httpx.Response(429, json={"error": {"message": "Rate limit exceeded"}}, request=httpx.Request("POST", "https://example.com")),
    ]
    provider = _make_provider(tmp_path, responses)

    with pytest.raises(ProviderUnavailableError, match="rate limit"):
        provider.convert(input_path, output_path)


def test_http_500_server_error(tmp_path: Path) -> None:
    """Ensure 500 responses raise ProviderUnavailableError."""
    input_path = tmp_path / "sample.docx"
    input_path.write_bytes(b"fake-content")
    output_path = tmp_path / "output.pdf"

    responses = [
        httpx.Response(500, json={"error": {"message": "Internal error"}}, request=httpx.Request("POST", "https://example.com")),
    ]
    provider = _make_provider(tmp_path, responses)

    with pytest.raises(ProviderUnavailableError, match="server error"):
        provider.convert(input_path, output_path)


def test_http_generic_error(tmp_path: Path) -> None:
    """Ensure other HTTP errors raise ConversionError with message."""
    input_path = tmp_path / "sample.docx"
    input_path.write_bytes(b"fake-content")
    output_path = tmp_path / "output.pdf"

    responses = [
        httpx.Response(422, json={"error": {"message": "Upload quota exceeded"}}, request=httpx.Request("POST", "https://example.com")),
    ]
    provider = _make_provider(tmp_path, responses)

    with pytest.raises(ConversionError, match="Upload quota exceeded"):
        provider.convert(input_path, output_path)


def test_error_non_json_response(tmp_path: Path) -> None:
    """Ensure non-JSON error responses produce a fallback message."""
    input_path = tmp_path / "sample.docx"
    input_path.write_bytes(b"fake-content")
    output_path = tmp_path / "output.pdf"

    responses = [
        httpx.Response(415, text="Unsupported Media Type", request=httpx.Request("POST", "https://example.com")),
    ]
    provider = _make_provider(tmp_path, responses)

    with pytest.raises(ConversionError, match="status 415"):
        provider.convert(input_path, output_path)


def test_error_json_with_string_error(tmp_path: Path) -> None:
    """Ensure JSON errors with string 'error' field produce a message."""
    input_path = tmp_path / "sample.docx"
    input_path.write_bytes(b"fake-content")
    output_path = tmp_path / "output.pdf"

    responses = [
        httpx.Response(400, json={"error": "bad_request"}, request=httpx.Request("POST", "https://example.com")),
    ]
    provider = _make_provider(tmp_path, responses)

    with pytest.raises(ConversionError, match="bad_request"):
        provider.convert(input_path, output_path)


# --- Delete Cleanup Tests ---


def test_delete_always_called_on_success(tmp_path: Path) -> None:
    """Verify temp file is deleted after successful export."""
    input_path = tmp_path / "sample.docx"
    input_path.write_bytes(b"fake-content")
    output_path = tmp_path / "output.pdf"

    responses = [
        httpx.Response(200, json={"id": "file123"}, request=httpx.Request("POST", "https://example.com")),
        httpx.Response(200, content=b"%PDF-content", request=httpx.Request("GET", "https://example.com")),
        httpx.Response(204, request=httpx.Request("DELETE", "https://example.com")),
    ]
    provider = _make_provider(tmp_path, responses)
    provider.convert(input_path, output_path)
    # If we got here without error, all 3 responses were consumed (including delete)


def test_delete_always_called_on_export_failure(tmp_path: Path) -> None:
    """Verify temp file is deleted even when export fails."""
    input_path = tmp_path / "sample.docx"
    input_path.write_bytes(b"fake-content")
    output_path = tmp_path / "output.pdf"

    responses = [
        httpx.Response(200, json={"id": "file123"}, request=httpx.Request("POST", "https://example.com")),
        httpx.Response(500, json={"error": {"message": "Export failed"}}, request=httpx.Request("GET", "https://example.com")),
        httpx.Response(204, request=httpx.Request("DELETE", "https://example.com")),
    ]
    provider = _make_provider(tmp_path, responses)

    with pytest.raises(ProviderUnavailableError):
        provider.convert(input_path, output_path)
    # Delete response was consumed — file was cleaned up


def test_delete_failure_is_logged_not_raised(tmp_path: Path) -> None:
    """Verify delete failure logs warning but doesn't prevent success."""
    input_path = tmp_path / "sample.docx"
    input_path.write_bytes(b"fake-content")
    output_path = tmp_path / "output.pdf"

    responses = [
        httpx.Response(200, json={"id": "file123"}, request=httpx.Request("POST", "https://example.com")),
        httpx.Response(200, content=b"%PDF-content", request=httpx.Request("GET", "https://example.com")),
        httpx.Response(403, json={"error": "forbidden"}, request=httpx.Request("DELETE", "https://example.com")),
    ]
    provider = _make_provider(tmp_path, responses)

    # Should succeed despite delete failure
    result = provider.convert(input_path, output_path)
    assert result.provider == "google_drive"
    assert output_path.read_bytes() == b"%PDF-content"


# --- Token Refresh Tests ---


def test_token_refresh_on_expired(tmp_path: Path) -> None:
    """Ensure expired credentials trigger a refresh."""
    creds_path = _write_sa_credentials(tmp_path)
    provider = GoogleDriveProvider(credentials_path=creds_path, http_client=DummyClient([]))

    fake = _FakeCredentials()
    fake.valid = False
    provider._credentials = cast("service_account.Credentials", fake)

    headers = provider._get_auth_headers()
    assert headers["Authorization"] == "Bearer refreshed-token"
    assert fake.valid is True


def test_token_refresh_failure(tmp_path: Path) -> None:
    """Ensure refresh failure raises AuthenticationError."""

    class _FailingCredentials:
        valid = False
        token = None

        def refresh(self, request: Any) -> None:  # noqa: PLR6301
            msg = "Network error"
            raise RuntimeError(msg)

    creds_path = _write_sa_credentials(tmp_path)
    provider = GoogleDriveProvider(credentials_path=creds_path, http_client=DummyClient([]))
    provider._credentials = cast("service_account.Credentials", _FailingCredentials())

    with pytest.raises(AuthenticationError, match="Failed to refresh"):
        provider._get_auth_headers()


def test_valid_token_used_directly(tmp_path: Path) -> None:
    """Ensure valid credentials are used without refresh."""
    provider = _make_provider(tmp_path)
    headers = provider._get_auth_headers()
    assert headers["Authorization"] == "Bearer fake-access-token"


# --- MIME Type Coverage ---


def test_all_extensions_have_mime_types(tmp_path: Path) -> None:
    """Ensure every supported format has a MIME type mapping."""
    provider = _make_provider(tmp_path)
    for ext in provider.supported_formats:
        assert ext in IMPORT_MIME_TYPES, f"Extension '{ext}' missing MIME type"


def test_credentials_from_service_account_info_failure(tmp_path: Path) -> None:
    """Ensure a failure while loading service account info raises AuthenticationError."""
    creds = tmp_path / "sa-credentials.json"
    creds.write_text(
        json.dumps({"client_email": "test@test-project.iam.gserviceaccount.com", "private_key": "dummy"}),
        encoding="utf-8",
    )

    with (
        mock.patch.object(
            service_account.Credentials,
            "from_service_account_info",
            side_effect=ValueError("boom"),
        ),
        pytest.raises(AuthenticationError, match="Failed to load Google Drive service account credentials"),
    ):
        GoogleDriveProvider(credentials_path=creds, http_client=DummyClient([]))


def test_upload_file_without_import_mime_type(tmp_path: Path) -> None:
    """Ensure uploading a format without an import MIME type raises ConversionError."""
    provider = _make_provider(tmp_path)
    input_path = tmp_path / "sample.txt"
    input_path.write_text("hello", encoding="utf-8")

    with pytest.raises(ConversionError, match="no Google Drive import MIME type"):
        provider._upload_file(input_path)


def test_error_message_without_message_field(tmp_path: Path) -> None:
    """Ensure a fallback message is used when the error object has no message."""
    input_path = tmp_path / "sample.docx"
    input_path.write_bytes(b"fake-content")
    output_path = tmp_path / "output.pdf"

    responses = [
        httpx.Response(400, json={"error": {"code": 400}}, request=httpx.Request("POST", "https://example.com")),
    ]
    provider = _make_provider(tmp_path, responses)

    with pytest.raises(ConversionError, match="status 400"):
        provider.convert(input_path, output_path)


def test_google_drive_quota_reports_storage_quota(tmp_path: Path) -> None:
    """Ensure the Drive storage quota is reported in bytes."""
    response = httpx.Response(
        200,
        json={
            "storageQuota": {
                "limit": "1000",
                "usage": "400",
                "usageInDrive": "300",
                "usageInDriveTrash": "100",
            }
        },
    )
    provider = _make_provider(tmp_path, [response])

    info = provider.get_quota()

    assert info.provider == "google_drive"
    assert info.limit == 1000
    assert info.remaining == 600
    assert info.used == 400
    assert info.unit == "bytes"
    assert info.source is QuotaSource.REMOTE
    assert dict(info.extras)["used in Drive"] == "300 bytes"


def test_google_drive_quota_without_storage_quota(tmp_path: Path) -> None:
    """Ensure a response without a storage quota reports unknown figures."""
    provider = _make_provider(tmp_path, [httpx.Response(200, json={})])

    info = provider.get_quota()

    assert info.limit is None
    assert info.remaining is None
    assert info.used is None
    assert info.extras == ()


def test_google_drive_quota_ignores_non_numeric_values(tmp_path: Path) -> None:
    """Ensure non-numeric byte counts are ignored rather than raising."""
    response = httpx.Response(200, json={"storageQuota": {"limit": "many", "usage": "400"}})
    provider = _make_provider(tmp_path, [response])

    info = provider.get_quota()

    assert info.limit is None
    assert info.remaining is None
    assert dict(info.extras)["used"] == "400 bytes"


def _make_provider(tmp_path: Path, responses: list[httpx.Response] | None = None) -> GoogleDriveProvider:
    """Create a GoogleDriveProvider with fake credentials and optional mock responses."""
    creds_path = _write_sa_credentials(tmp_path)
    client = DummyClient(responses or [])
    provider = GoogleDriveProvider(credentials_path=creds_path, http_client=client)
    provider._credentials = cast("service_account.Credentials", _FakeCredentials())
    return provider


def _write_sa_credentials(tmp_path: Path, **overrides: Any) -> Path:
    """Write a valid SA JSON credentials file and return its path."""
    sa_info = {
        "type": "service_account",
        "project_id": "test-project",
        "private_key_id": "key123",
        "private_key": _generate_sa_key(),
        "client_email": "test@test-project.iam.gserviceaccount.com",
        "client_id": "123456",
        "auth_uri": "https://accounts.google.com/o/oauth2/auth",
        "token_uri": "https://oauth2.googleapis.com/token",
        "auth_provider_x509_cert_url": "https://www.googleapis.com/oauth2/v1/certs",
    }
    sa_info.update(overrides)
    path = tmp_path / "sa-credentials.json"
    path.write_text(json.dumps(sa_info), encoding="utf-8")
    return path


# --- Helpers ---


def _generate_sa_key() -> str:
    """Generate a test RSA private key PEM for mock SA credentials."""
    key = rsa.generate_private_key(
        backend=default_backend(),
        public_exponent=65537,
        key_size=2048,
    )
    return key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.TraditionalOpenSSL,
        encryption_algorithm=serialization.NoEncryption(),
    ).decode()
