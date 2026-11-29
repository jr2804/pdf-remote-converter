"""Version information for PDF Remote Converter."""

from __future__ import annotations

from importlib.metadata import PackageNotFoundError, version

__title__ = "pdf_remote_converter"
__description__ = (
    "Converts MS Office documents (Word, Excel, Powerpoint) to PDF via API providers/remote access. Supported providers offer a generous free tier."
)
__author__ = "Jan.Reimes"
__email__ = "Jan.Reimes@head-acoustics.com"
__license__ = "MIT"
__copyright__ = "Copyright 2026, Jan.Reimes"

try:
    __version__ = version("pdf-remote-converter")
except PackageNotFoundError:  # pragma: no cover - installed packages always have metadata
    __version__ = "0.0.0"  # Fallback for development mode
