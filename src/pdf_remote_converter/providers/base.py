"""Provider protocol definitions and shared base implementation."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from pdf_remote_converter.providers.models import ConversionResult


class ProviderBackend(Protocol):
    """Protocol for conversion providers."""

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

    def convert(self, input_path: Path, output_path: Path) -> ConversionResult:
        """Convert an input file to PDF."""

    def is_healthy(self) -> bool:
        """Return whether the provider is available and configured."""


@dataclass
class AbstractProvider:
    """Base class with shared provider behavior."""

    name: str
    supported_formats: set[str]
    monthly_quota: int
    quota_remaining: int

    def is_healthy(self) -> bool:
        """Return True when the provider is available for use."""
        return self.quota_remaining > 0

    def convert(self, input_path: Path, output_path: Path) -> ConversionResult:
        """Convert the input file to PDF.

        Subclasses must implement the conversion logic.
        """
        raise NotImplementedError
