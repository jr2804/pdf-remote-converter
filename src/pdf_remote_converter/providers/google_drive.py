"""Google Drive provider implementation.

Converts Office documents to PDF by uploading to Google Drive and exporting as PDF.
Uses a Google Cloud Service Account for authentication — no browser interaction required.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

import httpx
from google.auth.transport.requests import Request as GoogleRequest
from google.oauth2 import service_account

from pdf_remote_converter.exceptions import (
    AuthenticationError,
    ConversionError,
    ProviderUnavailableError,
)
from pdf_remote_converter.http import cache_bypass, create_cached_client
from pdf_remote_converter.providers.base import AbstractProvider
from pdf_remote_converter.providers.models import ConversionResult, QuotaInfo, QuotaSource

# Maps file extension → Google Drive import MIME type
IMPORT_MIME_TYPES: dict[str, str] = {
    "doc": "application/msword",
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "xls": "application/vnd.ms-excel",
    "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "ppt": "application/vnd.ms-powerpoint",
    "pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
}

EXPORT_MIME_TYPE = "application/pdf"

# Google Drive API scopes — only need write + read for conversion
SCOPES = ["https://www.googleapis.com/auth/drive.file"]

logger = logging.getLogger(__name__)


class GoogleDriveProvider(AbstractProvider):
    """Google Drive file conversion via upload-export-delete flow.

    Uploads an Office file to Google Drive, exports it as PDF using
    Google Docs/Sheets/Slides conversion, then deletes the temporary file.
    Authentication uses a Google Cloud Service Account (JSON key file).
    """

    BASE_URL = "https://www.googleapis.com/drive/v3"
    UPLOAD_URL = "https://www.googleapis.com/upload/drive/v3"
    monthly_quota = 0  # effectively unlimited for individual use
    quota_detail = "No monthly conversion quota; the storage quota is reported instead."
    quota_unit = "bytes"

    def __init__(
        self,
        credentials_path: Path,
        http_client: httpx.Client | None = None,
        *,
        poll_timeout: int = 120,
    ) -> None:
        """Initialize Google Drive provider with service account credentials.

        Args:
            credentials_path: Path to the service account JSON key file.
            http_client: Optional cached HTTP client (created if not provided).
            poll_timeout: Timeout in seconds for API requests.
        """
        self.credentials_path = credentials_path
        self.http_client = http_client or create_cached_client()
        self.supported_formats = set(IMPORT_MIME_TYPES.keys())
        self.quota_remaining = 0
        self.name = "google_drive"
        self.poll_timeout = poll_timeout
        self._credentials: service_account.Credentials | None = self._load_credentials(credentials_path)

    def is_healthy(self) -> bool:
        """Return True when credentials are loaded and valid."""
        return self._credentials is not None

    def get_quota(self) -> QuotaInfo:
        """Return the storage quota of the Google Drive account.

        Drive has no conversion quota; the binding limits are the account
        storage quota and the API rate limits. The storage quota is reported by
        the ``about`` resource, which returns byte counts as strings.
        """
        response = self._request_raw(
            "GET",
            f"{self.BASE_URL}/about",
            params={"fields": "storageQuota"},
            extensions=cache_bypass(),
        )
        payload = response.json()
        quota = payload.get("storageQuota") or {}

        limit = self._parse_bytes(quota.get("limit"))
        usage = self._parse_bytes(quota.get("usage"))
        remaining = limit - usage if limit is not None and usage is not None else None

        extras: list[tuple[str, str]] = []
        for field, label in (
            ("usage", "used"),
            ("usageInDrive", "used in Drive"),
            ("usageInDriveTrash", "used in trash"),
        ):
            value = self._parse_bytes(quota.get(field))
            if value is not None:
                extras.append((label, f"{value} bytes"))

        return QuotaInfo(
            provider=self.name,
            limit=limit,
            remaining=remaining,
            unit="bytes",
            source=QuotaSource.REMOTE,
            detail="Drive storage quota; usage can lag until the next Drive change.",
            extras=tuple(extras),
        )

    def _get_auth_headers(self) -> dict[str, str]:
        """Return Authorization headers with a fresh access token."""
        if self._credentials is None:
            msg = "Google Drive credentials are not loaded."
            raise AuthenticationError(msg)
        if not self._credentials.valid:
            try:
                self._credentials.refresh(GoogleRequest())
            except Exception as exc:
                raise AuthenticationError(f"Failed to refresh Google Drive access token: {exc}") from exc
        return {"Authorization": f"Bearer {self._credentials.token}"}

    def _perform_convert(self, input_path: Path, output_path: Path) -> ConversionResult:
        """Convert the input Office document to PDF via Google Drive.

        Flow: upload → export as PDF → delete temp file from Drive.
        """
        file_id = self._upload_file(input_path)
        try:
            pdf_bytes = self._export_pdf(file_id)
        finally:
            self._delete_file(file_id)

        output_path.write_bytes(pdf_bytes)
        return ConversionResult(
            output_path=output_path,
            provider=self.name,
            from_cache=False,
            credits_used=1,
        )

    def _upload_file(self, input_path: Path) -> str:
        """Upload an Office file to Google Drive using multipart upload.

        Returns the file ID of the uploaded file.
        """
        input_format = input_path.suffix.lstrip(".").lower()
        mime_type = IMPORT_MIME_TYPES.get(input_format)
        if not mime_type:
            msg = f"Format '{input_format}' has no Google Drive import MIME type."
            raise ConversionError(msg)

        # Build multipart request: metadata part + file binary part
        boundary = "google_drive_upload_boundary"
        file_bytes = input_path.read_bytes()

        metadata = json.dumps({"name": input_path.name, "mimeType": mime_type})
        body = (
            (f"--{boundary}\r\nContent-Type: application/json; charset=UTF-8\r\n\r\n{metadata}\r\n--{boundary}\r\nContent-Type: {mime_type}\r\n\r\n").encode()
            + file_bytes
            + f"\r\n--{boundary}--\r\n".encode()
        )

        url = f"{self.UPLOAD_URL}/files"
        headers = {
            **self._get_auth_headers(),
            "Content-Type": f"multipart/related; boundary={boundary}",
        }

        response = self._request_raw("POST", url, content=body, headers=headers)
        data = response.json()
        file_id = data.get("id")
        if not file_id:
            raise ConversionError("Google Drive upload did not return a file ID.")
        logger.debug("Uploaded %s to Google Drive as file ID %s", input_path.name, file_id)
        return file_id

    def _export_pdf(self, file_id: str) -> bytes:
        """Export a Google Drive file as PDF bytes."""
        url = f"{self.BASE_URL}/files/{file_id}/export"
        response = self._request_raw("GET", url, params={"mimeType": EXPORT_MIME_TYPE})
        logger.debug("Exported Google Drive file %s as PDF (%d bytes)", file_id, len(response.content))
        return response.content

    def _delete_file(self, file_id: str) -> None:
        """Delete a file from Google Drive (cleanup). Errors are logged, not raised."""
        url = f"{self.BASE_URL}/files/{file_id}"
        try:
            self._request_raw("DELETE", url)
            logger.debug("Deleted Google Drive file %s", file_id)
        except Exception:
            logger.warning("Failed to delete Google Drive file %s (orphaned)", file_id)

    def _request_raw(self, method: str, url: str, **kwargs: Any) -> httpx.Response:
        """Send an authenticated request and return the raw response."""
        headers = kwargs.pop("headers", {})
        merged_headers = {**self._get_auth_headers(), **headers}
        response = self.http_client.request(method, url, headers=merged_headers, **kwargs)
        self._raise_for_status(response)
        return response

    def _raise_for_status(self, response: httpx.Response) -> None:
        """Raise provider-specific errors for failed responses."""
        status_code = response.status_code
        if status_code < 400:
            return

        if status_code == 401:
            raise AuthenticationError("Google Drive authentication failed.")
        if status_code == 403:
            message = self._error_message(response)
            raise AuthenticationError(f"Google Drive access denied: {message}")
        if status_code == 404:
            raise ConversionError("Google Drive file not found (may have been deleted).")
        if status_code == 429:
            raise ProviderUnavailableError("Google Drive rate limit exceeded.")
        if status_code >= 500:
            raise ProviderUnavailableError(f"Google Drive server error: {status_code}")

        message = self._error_message(response)
        raise ConversionError(message)

    @staticmethod
    def _parse_bytes(value: object) -> int | None:
        """Return a byte count from an API value, or None when it is absent."""
        if value is None:
            return None
        try:
            return int(str(value))
        except ValueError:
            return None

    @staticmethod
    def _load_credentials(credentials_path: Path) -> service_account.Credentials:
        """Load and validate service account credentials from a JSON key file."""
        if not credentials_path.exists():
            msg = f"Google Drive credentials file not found: {credentials_path}"
            raise AuthenticationError(msg)

        try:
            raw = json.loads(credentials_path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, UnicodeDecodeError) as exc:
            msg = f"Google Drive credentials file is not valid JSON: {credentials_path}"
            raise AuthenticationError(msg) from exc

        if "client_email" not in raw or "private_key" not in raw:
            msg = f"Google Drive credentials file missing required fields: {credentials_path}"
            raise AuthenticationError(msg)

        try:
            return service_account.Credentials.from_service_account_info(raw, scopes=SCOPES)
        except Exception as exc:
            msg = f"Failed to load Google Drive service account credentials: {exc}"
            raise AuthenticationError(msg) from exc

    @staticmethod
    def _error_message(response: httpx.Response) -> str:
        """Extract an error message from the response."""
        try:
            payload = response.json()
        except ValueError:
            return f"Google Drive request failed with status {response.status_code}."
        if isinstance(payload, dict):
            error = payload.get("error", {})
            if isinstance(error, dict):
                message = error.get("message")
                if message:
                    return str(message)
            if isinstance(error, str):
                return error
        return f"Google Drive request failed with status {response.status_code}."
