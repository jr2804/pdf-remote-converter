"""pdf_remote_converter package."""

from __future__ import annotations

import importlib.metadata

from pdf_remote_converter.converter import Converter
from pdf_remote_converter.providers import (
    AdobeProvider,
    CloudConvertProvider,
    ZamzarProvider,
    get_provider,
)
from pdf_remote_converter.providers.models import ConversionResult

try:
    __version__ = importlib.metadata.version(__name__)
except importlib.metadata.PackageNotFoundError:
    __version__ = "0.0.0"  # Fallback for development mode

__all__ = [
    "AdobeProvider",
    "CloudConvertProvider",
    "ConversionResult",
    "Converter",
    "ZamzarProvider",
    "get_provider",
]
