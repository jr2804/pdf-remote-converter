"""Zamzar provider implementation."""

from __future__ import annotations

import base64
import time
from pathlib import Path
from typing import Any

import httpx
from hishel.httpx import SyncCacheClient

from pdf_remote_converter.exceptions import (
    AuthenticationError,
    ConversionError,
    ProviderUnavailableError,
    QuotaExceededError,
    RateLimitError,
)
from pdf_remote_converter.http import create_cached_client
from pdf_remote_converter.providers.base import AbstractProvider
from pdf_remote_converter.providers.models import ConversionResult


class ZamzarProvider(AbstractProvider):
    """Zamzar API implementation."""

    BASE_URL = "https://api.zamzar.com/v1"
    MAX_FILE_SIZE = 1 * 1024 * 1024  # 1MB free tier limit

    def __init__(self, api_key: str, http_client: SyncCacheClient | None = None, *, poll_timeout: int = 120) -> None:
        """Initialize Zamzar provider with API key and HTTP client."""
        self.api_key = api_key
        self.http_client = http_client or create_cached_client()
        self.supported_formats = {"doc", "docx", "xls", "xlsx", "ppt", "pptx"}
        self.monthly_quota = 100
        self.quota_remaining = self.monthly_quota
        self.name = "zamzar"
        self.poll_timeout = poll_timeout

    @property
    def max_file_size(self) -> int | None:
        """Return the maximum file size in bytes (1MB for Zamzar free tier)."""
        return self.MAX_FILE_SIZE

    def is_healthy(self) -> bool:
        """Return True when the provider is available and configured."""
        return bool(self.api_key) and self.quota_remaining > 0

    def _perform_convert(self, input_path: Path, output_path: Path) -> ConversionResult:
        """Convert the input Office document to PDF using Zamzar."""
        # Create conversion job using /jobs endpoint
        job_response = self._request_json(
            "POST",
            f"{self.BASE_URL}/jobs",
            files={"source_file": (input_path.name, input_path.read_bytes())},
            data={"target_format": "pdf"},
        )
        job_data = self._extract_data(job_response)
        job_id = job_data.get("id")
        if not job_id:
            raise ConversionError("Zamzar job creation did not return a job id.")

        target_file_id = self._poll_job(job_id)
        download_response = self._request_raw(
            "GET",
            f"{self.BASE_URL}/files/{target_file_id}/content",
        )
        output_path.write_bytes(download_response.content)

        return ConversionResult(
            output_path=output_path,
            provider=self.name,
            from_cache=bool(job_response.extensions.get("from_cache")),
            credits_used=1,
        )

    def _headers(self) -> dict[str, str]:
        """Return default headers for Zamzar requests."""
        token = base64.b64encode(f"{self.api_key}:".encode()).decode("utf-8")
        return {"Authorization": f"Basic {token}"}

    def _request_json(self, method: str, url: str, **kwargs: Any) -> httpx.Response:
        """Send a JSON request and return the response."""
        response = self._request_raw(method, url, **kwargs)
        return response

    def _request_raw(self, method: str, url: str, **kwargs: Any) -> httpx.Response:
        """Send a request and return the raw response."""
        headers = kwargs.pop("headers", {})
        merged_headers = {**self._headers(), **headers}
        response = self.http_client.request(method, url, headers=merged_headers, **kwargs)
        self._raise_for_status(response)
        return response

    def _raise_for_status(self, response: httpx.Response) -> None:
        """Raise provider-specific errors for failed responses."""
        status_code = response.status_code
        if status_code < 400:
            return

        if status_code == 401:
            raise AuthenticationError("Zamzar authentication failed.")
        if status_code == 402:
            raise QuotaExceededError("Zamzar quota exceeded.")
        if status_code == 429:
            raise RateLimitError("Zamzar rate limit exceeded.")
        if status_code == 503:
            raise ProviderUnavailableError("Zamzar service unavailable.")

        message = self._error_message(response)
        if "quota" in message.lower() or "credit" in message.lower():
            raise QuotaExceededError(message)
        raise ConversionError(message)

    def _poll_job(self, job_id: int) -> str:
        """Poll the job status until completion and return target file id."""
        poll_url = f"{self.BASE_URL}/jobs/{job_id}"
        for _ in range(self.poll_timeout):
            response = self._request_json("GET", poll_url)
            data = self._extract_data(response)
            status = data.get("status")
            if status == "successful":
                target_files = data.get("target_files") or []
                target_file = target_files[0] if target_files else None
                target_file_id = target_file.get("id") if isinstance(target_file, dict) else None
                if not target_file_id:
                    raise ConversionError("Zamzar conversion missing target file id.")
                return str(target_file_id)
            if status in {"failed", "cancelled"}:
                raise ConversionError("Zamzar conversion failed during processing.")
            time.sleep(1)
        raise ConversionError(f"Zamzar conversion polling timed out after {self.poll_timeout}s.")

    @staticmethod
    def _extract_data(response: httpx.Response) -> dict[str, Any]:
        """Return the data payload from a Zamzar response."""
        try:
            payload = response.json()
        except ValueError as exc:
            raise ConversionError("Zamzar response was not valid JSON.") from exc
        if isinstance(payload, dict) and isinstance(payload.get("data"), dict):
            return payload["data"]
        if isinstance(payload, dict):
            return payload
        raise ConversionError("Zamzar response missing expected data payload.")

    @staticmethod
    def _error_message(response: httpx.Response) -> str:
        """Extract an error message from the response."""
        try:
            payload = response.json()
        except ValueError:
            return f"Zamzar request failed with status {response.status_code}."
        if isinstance(payload, dict):
            message = payload.get("message") or payload.get("error")
            if message:
                return str(message)
        return f"Zamzar request failed with status {response.status_code}."
