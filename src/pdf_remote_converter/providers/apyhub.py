"""ApyHub provider implementation."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import httpx

from pdf_remote_converter.exceptions import (
    AuthenticationError,
    ConversionError,
    ProviderUnavailableError,
)
from pdf_remote_converter.http import create_cached_client, is_from_cache
from pdf_remote_converter.providers.base import AbstractProvider
from pdf_remote_converter.providers.models import ConversionResult


class ApyHubProvider(AbstractProvider):
    """ApyHub file conversion API implementation.

    Supports synchronous conversion of Word (.doc, .docx), Spreadsheet (.xls, .xlsx),
    and Presentation (.ppt, .pptx) documents to PDF via three dedicated endpoints.
    """

    BASE_URL = "https://api.apyhub.com"
    monthly_quota = 150
    quota_detail = "Free tier: 150 conversions per month. ApyHub exposes no usage endpoint."
    WORD_ENDPOINT = "/convert/word-file/pdf-file"
    SPREADSHEET_ENDPOINT = "/convert/spreadsheet-file/pdf-file"
    PRESENTATION_ENDPOINT = "/convert/presentation-file/pdf-file"

    _FORMAT_ENDPOINTS: dict[str, str] = {
        "doc": WORD_ENDPOINT,
        "docx": WORD_ENDPOINT,
        "xls": SPREADSHEET_ENDPOINT,
        "xlsx": SPREADSHEET_ENDPOINT,
        "ppt": PRESENTATION_ENDPOINT,
        "pptx": PRESENTATION_ENDPOINT,
    }

    def __init__(self, api_key: str, http_client: httpx.Client | None = None, *, poll_timeout: int = 120) -> None:
        """Initialize ApyHub provider with API key and HTTP client."""
        self.api_key = api_key
        self.http_client = http_client or create_cached_client()
        self.supported_formats = {"doc", "docx", "xls", "xlsx", "ppt", "pptx"}
        self.quota_remaining = self.monthly_quota
        self.name = "apyhub"
        self.poll_timeout = poll_timeout

    def is_healthy(self) -> bool:
        """Return True when the provider is available and configured."""
        return bool(self.api_key) and self.quota_remaining > 0

    def _perform_convert(self, input_path: Path, output_path: Path) -> ConversionResult:
        """Convert the input Office document to PDF using ApyHub.

        ApyHub returns the converted PDF synchronously — no polling required.
        """
        input_format = input_path.suffix.lstrip(".").lower()
        endpoint = self._FORMAT_ENDPOINTS.get(input_format)
        if not endpoint:
            msg = f"Format '{input_format}' is not mapped to an ApyHub endpoint."
            raise ConversionError(msg)

        url = f"{self.BASE_URL}{endpoint}"
        response = self._request_raw(
            "POST",
            url,
            params={"output": output_path.name},
            files={"file": (input_path.name, input_path.read_bytes())},
        )
        output_path.write_bytes(response.content)

        from_cache = is_from_cache(response)
        return ConversionResult(
            output_path=output_path,
            provider=self.name,
            from_cache=from_cache,
            credits_used=1,
        )

    def _headers(self) -> dict[str, str]:
        """Return default headers for ApyHub requests."""
        return {"apy-token": self.api_key}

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
            raise AuthenticationError("ApyHub authentication failed.")
        if status_code == 500:
            raise ProviderUnavailableError("ApyHub service encountered an error.")

        message = self._error_message(response)
        raise ConversionError(message)

    @staticmethod
    def _error_message(response: httpx.Response) -> str:
        """Extract an error message from the response."""
        try:
            payload = response.json()
        except ValueError:
            return f"ApyHub request failed with status {response.status_code}."
        if isinstance(payload, dict):
            error = payload.get("error")
            if isinstance(error, dict):
                message = error.get("message")
                if message:
                    return str(message)
            message = payload.get("message")
            if message:
                return str(message)
        return f"ApyHub request failed with status {response.status_code}."
