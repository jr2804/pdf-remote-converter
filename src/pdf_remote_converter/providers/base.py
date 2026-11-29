"""Provider protocol definitions and shared base implementation."""

from __future__ import annotations

from pathlib import Path
from typing import Protocol

import httpx

from pdf_remote_converter.exceptions import FileTooLargeError, InvalidFormatError
from pdf_remote_converter.providers.models import ConversionResult, QuotaInfo, QuotaSource


class ProviderBackend(Protocol):
    """Protocol for conversion providers."""

    def __init__(self, *args: object, **kwargs: object) -> None:
        """Accept the provider-specific constructor arguments."""

    @property
    def name(self) -> str:
        """Return the provider name."""

    @property
    def supported_formats(self) -> set[str]:
        """Return the supported input formats for the provider."""

    @property
    def monthly_quota(self) -> int:
        """Return the monthly quota for the provider."""

    @property
    def quota_remaining(self) -> int:
        """Return the remaining quota for the provider."""

    @property
    def max_file_size(self) -> int | None:
        """Return the maximum file size in bytes, or None if no limit."""

    def convert(self, input_path: Path, output_path: Path) -> ConversionResult:
        """Convert an input file to PDF."""

    def is_healthy(self) -> bool:
        """Return whether the provider is available and configured."""

    def get_quota(self) -> QuotaInfo:
        """Return the provider's quota and usage information."""

    # Mutable state the router sets before a conversion run.
    http_client: httpx.Client
    poll_timeout: int


class AbstractProvider:
    """Base class with shared provider behavior."""

    name: str
    supported_formats: set[str]
    monthly_quota: int
    quota_remaining: int
    quota_detail: str = "Provider exposes no usage endpoint; the free-tier limit is reported."
    quota_unit: str = "conversions"

    def __init__(
        self,
        name: str,
        supported_formats: set[str],
        monthly_quota: int,
        quota_remaining: int,
        poll_timeout: int = 120,
    ) -> None:
        """Initialize the provider with shared configuration."""
        self.name = name
        self.supported_formats = supported_formats
        self.monthly_quota = monthly_quota
        self.quota_remaining = quota_remaining
        self.poll_timeout = poll_timeout

    @property
    def max_file_size(self) -> int | None:
        """Return the maximum file size in bytes, or None if no limit."""
        return None

    def is_healthy(self) -> bool:
        """Return True when the provider is available for use."""
        return self.quota_remaining > 0

    def get_quota(self) -> QuotaInfo:
        """Return the provider's quota and usage information.

        The base implementation reports the configured free-tier limit. Providers
        that expose a usage endpoint override this with live figures.
        """
        return QuotaInfo(
            provider=self.name,
            limit=self.monthly_quota or None,
            unit="conversions/month",
            source=QuotaSource.STATIC,
            detail=self.quota_detail,
        )

    def convert(self, input_path: Path, output_path: Path) -> ConversionResult:
        """Convert the input file to PDF.

        Performs format and file size validation before delegating to
        the provider-specific implementation via _perform_convert().
        """
        input_format = input_path.suffix.lstrip(".").lower()
        if input_format not in self.supported_formats:
            raise InvalidFormatError(f"Format '{input_format}' is not supported by {self.name}.")

        if self.max_file_size is not None:
            file_size = input_path.stat().st_size
            if file_size > self.max_file_size:
                raise FileTooLargeError(f"{self.name} supports files up to {self.max_file_size} bytes.")

        return self._perform_convert(input_path, output_path)

    def _perform_convert(self, input_path: Path, output_path: Path) -> ConversionResult:
        """Perform the actual conversion.

        Subclasses must implement this method to provide provider-specific logic.
        """
        raise NotImplementedError
