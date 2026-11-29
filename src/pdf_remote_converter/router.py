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
from pdf_remote_converter.providers import PROVIDER_NAMES, get_provider
from pdf_remote_converter.providers.base import ProviderBackend
from pdf_remote_converter.providers.models import ConversionResult
from pdf_remote_converter.settings import resolve_provider_preference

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
    """Select the provider to use for a run.

    An explicitly requested provider is built even when no other provider is
    configured, so the self-hosted backend can be used on its own. Without one,
    the head of the fallback chain that is ready to use is selected.
    """
    if preferred:
        if preferred not in PROVIDER_NAMES:
            msg = f"Provider '{preferred}' is not registered."
            raise ProviderNotConfiguredError(msg)
        provider = _create_provider(preferred, settings)
        if provider is None:
            msg = f"Provider '{preferred}' not configured. {_credential_hint(preferred)}"
            raise ProviderNotConfiguredError(msg)
        return provider

    configured = get_configured_providers(settings)
    if not configured:
        raise NoProviderConfiguredError(
            "No API keys configured. Set at least one provider API key.",
        )
    return configured[0]


def get_configured_providers(settings: ProviderSettings) -> list[ProviderBackend]:
    """Return the providers that are ready to use, in fallback-chain order.

    The order comes from the user configuration file, so the chain decides
    which provider is tried first and which one the failover falls back to. A
    provider without credentials is skipped.
    """
    configured: list[ProviderBackend] = []
    for name in resolve_provider_preference(settings):
        if name == "libreoffice" and not settings.libreoffice_url:
            # Self-hosted: no credentials are needed, but the endpoint must be
            # configured before the backend joins the automatic chain.
            continue
        provider = _create_provider(name, settings)
        if provider is not None:
            configured.append(provider)
    return configured


def _create_provider(name: str, settings: ProviderSettings) -> ProviderBackend | None:
    """Return the provider instance, or None when its credentials are missing."""
    if name == "adobe":
        credentials = settings.get_adobe_credentials()
        return get_provider(name)(*credentials) if credentials else None
    if name == "google_drive":
        if settings.google_drive_credentials:
            return get_provider(name)(settings.google_drive_credentials)
        return None
    if name == "libreoffice":
        # Self-hosted: the endpoint alone decides, the default one is used
        # when it is not set.
        return get_provider(name)(settings.libreoffice_url)
    api_key = settings.get_api_key(name)
    return get_provider(name)(api_key) if api_key else None


def _credential_hint(name: str) -> str:
    """Return the hint for the credentials a provider needs."""
    if name == "adobe":
        return "Set ADOBE_CLIENT_ID and ADOBE_CLIENT_SECRET."
    if name == "google_drive":
        return "Set GOOGLE_DRIVE_CREDENTIALS."
    return f"Set {name.upper()}_API_KEY."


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
