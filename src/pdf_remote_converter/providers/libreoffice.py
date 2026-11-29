"""Self-hosted LibreOffice provider implementation.

Converts Office documents to PDF with a locally hosted LibreOffice, reached
through the HTTP API of a Gotenberg service. The document is posted as a
multipart upload and the converted PDF comes back in the response body.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

import httpx

from pdf_remote_converter.exceptions import ConversionError, ProviderUnavailableError
from pdf_remote_converter.http import create_cached_client, is_from_cache
from pdf_remote_converter.providers.base import AbstractProvider
from pdf_remote_converter.providers.models import ConversionResult, QuotaInfo, QuotaSource

logger = logging.getLogger(__name__)


class LibreOfficeProvider(AbstractProvider):
    """Self-hosted LibreOffice conversion through a Gotenberg service.

    The service needs no API key, only the base URL of the instance. It runs
    the conversion synchronously: the response body is the converted PDF.
    """

    DEFAULT_BASE_URL = "http://localhost:3000"
    CONVERT_PATH = "/forms/libreoffice/convert"
    monthly_quota = 0  # self-hosted: the limit is the capacity of the host
    quota_detail = "Self-hosted service; the limit is the capacity of the host you run."
    quota_unit = "conversions"

    def __init__(
        self,
        base_url: str | None = None,
        http_client: httpx.Client | None = None,
        *,
        poll_timeout: int = 120,
    ) -> None:
        """Initialize the provider with the base URL of the LibreOffice service.

        Args:
            base_url: Base URL of the Gotenberg instance; the default is used
                when it is not given.
            http_client: Optional HTTP client (created if not provided).
            poll_timeout: Request timeout in seconds.
        """
        self.base_url = (base_url or self.DEFAULT_BASE_URL).rstrip("/")
        self.http_client = http_client or create_cached_client()
        self.supported_formats = {"doc", "docx", "xls", "xlsx", "ppt", "pptx", "odt", "ods", "odp"}
        self.quota_remaining = 0
        self.name = "libreoffice"
        self.poll_timeout = poll_timeout

    def is_healthy(self) -> bool:
        """Return True — the service is available once its URL is configured."""
        return bool(self.base_url)

    def get_quota(self) -> QuotaInfo:
        """Return the quota information of the self-hosted service.

        A self-hosted service has no provider-side allowance; the limit is the
        capacity of the machine it runs on.
        """
        return QuotaInfo(
            provider=self.name,
            limit=None,
            remaining=None,
            unit=self.quota_unit,
            source=QuotaSource.UNAVAILABLE,
            detail=self.quota_detail,
        )

    def _perform_convert(self, input_path: Path, output_path: Path) -> ConversionResult:
        """Convert the input document to PDF through the LibreOffice route.

        The document is sent as a multipart upload; the response body is the
        converted PDF.
        """
        url = f"{self.base_url}{self.CONVERT_PATH}"
        response = self._request_raw(
            "POST",
            url,
            files={"files": (input_path.name, input_path.read_bytes())},
        )
        self._raise_for_status(response)

        pdf_bytes = response.content
        if not pdf_bytes.startswith(b"%PDF"):
            msg = f"The LibreOffice service at {self.base_url} did not return a PDF."
            raise ConversionError(msg)

        output_path.write_bytes(pdf_bytes)
        logger.debug("Converted %s to PDF via the LibreOffice service at %s", input_path.name, self.base_url)

        return ConversionResult(
            output_path=output_path,
            provider=self.name,
            from_cache=is_from_cache(response),
            credits_used=1,
        )

    def _request_raw(self, method: str, url: str, **kwargs: Any) -> httpx.Response:
        """Send a request and return the raw response.

        Transport failures mean the service is not reachable, which is a
        temporary condition: they are reported as provider errors so the
        failover can continue with the next provider.
        """
        try:
            return self.http_client.request(method, url, timeout=self.poll_timeout, **kwargs)
        except httpx.TimeoutException as exc:
            msg = f"The LibreOffice service at {self.base_url} did not answer within {self.poll_timeout} seconds."
            raise ProviderUnavailableError(msg) from exc
        except httpx.TransportError as exc:
            msg = f"Cannot reach the LibreOffice service at {self.base_url}: {exc}"
            raise ProviderUnavailableError(msg) from exc

    def _raise_for_status(self, response: httpx.Response) -> None:
        """Raise provider-specific errors for failed responses."""
        status_code = response.status_code
        if status_code < 400:
            return

        if status_code >= 500:
            msg = f"The LibreOffice service at {self.base_url} failed with status {status_code}."
            raise ProviderUnavailableError(msg)

        msg = f"The LibreOffice service at {self.base_url} rejected the document: {self._error_message(response)}"
        raise ConversionError(msg)

    @staticmethod
    def _error_message(response: httpx.Response) -> str:
        """Extract the error message from a response."""
        message = response.text.strip()
        if message:
            return message[:500]
        return f"request failed with status {response.status_code}"
