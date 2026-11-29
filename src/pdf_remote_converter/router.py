"""Provider routing and failover helpers."""

from __future__ import annotations

import hashlib
import logging
from pathlib import Path

from pdf_remote_converter.config import ProviderSettings
from pdf_remote_converter.estimator import estimate_timeout
from pdf_remote_converter.exceptions import (
    AllProvidersFailedError,
    ConversionError,
    FileTooLargeError,
    InvalidFormatError,
    NoProviderConfiguredError,
    ProviderNotConfiguredError,
)
from pdf_remote_converter.http import create_uncached_client
from pdf_remote_converter.providers import get_provider
from pdf_remote_converter.providers.base import ProviderBackend
from pdf_remote_converter.providers.models import ConversionResult

PROVIDER_PREFERENCE = ["cloudconvert", "adobe", "apyhub", "google_drive", "zamzar"]

logger = logging.getLogger(__name__)


def _get_cache_key(file_path: Path, provider: str) -> str:
    """Generate a cache key based on file hash and provider."""
    file_hash = _compute_file_hash(file_path)
    return f"{provider}:{file_hash}"


def _compute_file_hash(file_path: Path) -> str:
    """Compute SHA256 hash of a file for cache key."""
    sha256_hash = hashlib.sha256()
    sha256_hash.update(file_path.read_bytes())
    return sha256_hash.hexdigest()


def select_provider(preferred: str | None, settings: ProviderSettings) -> ProviderBackend:
    """Select the best available provider with automatic fallback preference."""
    configured = get_configured_providers(settings)

    if not configured:
        raise NoProviderConfiguredError(
            "No API keys configured. Set at least one provider API key.",
        )

    if preferred:
        provider = next((item for item in configured if item.name == preferred), None)
        if not provider:
            raise ProviderNotConfiguredError(
                f"Provider '{preferred}' not configured. Set {preferred.upper()}_API_KEY.",
            )
        return provider

    return configured[0]


def get_configured_providers(settings: ProviderSettings) -> list[ProviderBackend]:
    """Return providers that have API keys configured."""
    configured: list[ProviderBackend] = []
    for name in PROVIDER_PREFERENCE:
        if name == "adobe":
            credentials = settings.get_adobe_credentials()
            if credentials:
                configured.append(get_provider(name)(*credentials))
            continue
        if name == "google_drive":
            if settings.google_drive_credentials:
                configured.append(get_provider(name)(settings.google_drive_credentials))
            continue
        api_key = settings.get_api_key(name)
        if api_key:
            configured.append(get_provider(name)(api_key))
    return configured


def convert_with_failover(
    input_path: Path,
    output_path: Path,
    providers: list[ProviderBackend],
    force: bool = False,
    *,
    min_timeout: int = 60,
    max_timeout: int = 600,
) -> ConversionResult:
    """Convert with automatic failover to the next provider on error.

    Args:
        input_path: Input Office file to convert.
        output_path: Output PDF file path.
        providers: List of providers to try in order.
        force: If True, bypass HTTP cache (use fresh API calls).
        min_timeout: Minimum timeout for adaptive estimation.
        max_timeout: Maximum timeout for adaptive estimation.

    Returns:
        ConversionResult with output file path, provider name, cache status, and credits used.

    Raises:
        AllProvidersFailedError: When all providers fail conversion.
    """
    # If force flag is set, use uncached HTTP client for all providers
    if force:
        for provider in providers:
            provider.http_client = create_uncached_client()

    # Estimate an appropriate timeout based on document complexity
    estimated = estimate_timeout(input_path, min_timeout=min_timeout, max_timeout=max_timeout)
    logger.debug("Estimated poll timeout: %ds for %s", estimated, input_path)
    for provider in providers:
        provider.poll_timeout = estimated

    errors: list[tuple[str, Exception]] = []
    for provider in providers:
        try:
            return provider.convert(input_path, output_path)
        except (InvalidFormatError, FileTooLargeError):
            raise
        except ConversionError as exc:
            errors.append((provider.name, exc))
            continue

    raise AllProvidersFailedError(f"All providers failed: {errors}")
