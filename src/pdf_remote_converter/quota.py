"""Quota and usage reporting across provider backends."""

from __future__ import annotations

import logging

from pdf_remote_converter.config import ProviderSettings
from pdf_remote_converter.exceptions import ProviderNotConfiguredError
from pdf_remote_converter.providers import PROVIDER_NAMES, get_provider
from pdf_remote_converter.providers.base import ProviderBackend
from pdf_remote_converter.providers.models import QuotaInfo, QuotaSource
from pdf_remote_converter.router import get_configured_providers
from pdf_remote_converter.settings import load_settings, resolve_provider_preference

logger = logging.getLogger(__name__)


def query_quota(
    settings: ProviderSettings | None = None,
    provider: str | None = None,
) -> list[QuotaInfo]:
    """Query quota and usage information for the provider backends.

    Providers that expose a usage endpoint report live figures; the others
    report their documented free-tier limit. A provider whose usage endpoint
    fails yields a QuotaInfo carrying the error in ``detail`` rather than
    raising, so one broken provider cannot hide the others.

    Args:
        settings: Provider settings, loaded from the environment when omitted.
        provider: Restrict the query to a single provider by name.

    Returns:
        One QuotaInfo per provider. The providers of the fallback chain come
        first, in chain order; the rest follow in registration order.
    """
    resolved = settings or load_settings()
    configured = {backend.name: backend for backend in get_configured_providers(resolved)}

    if provider is not None:
        normalized = provider.lower()
        if normalized not in PROVIDER_NAMES:
            msg = f"Unknown provider '{provider}'. Known providers: {', '.join(PROVIDER_NAMES)}."
            raise ProviderNotConfiguredError(msg)
        names = [normalized]
    else:
        names = _provider_order(resolved)

    results: list[QuotaInfo] = []
    for name in names:
        backend = configured.get(name)
        if backend is None:
            results.append(_unconfigured_quota(name))
            continue
        results.append(_query_backend(backend))
    return results


def _provider_order(settings: ProviderSettings) -> list[str]:
    """Return every provider name, the fallback chain first."""
    chain = resolve_provider_preference(settings)
    return [*chain, *(name for name in PROVIDER_NAMES if name not in chain)]


def _query_backend(backend: ProviderBackend) -> QuotaInfo:
    """Return the quota of a single provider, turning failures into a report."""
    try:
        return backend.get_quota()
    except Exception as exc:  # noqa: BLE001 - one provider must not break the report
        logger.warning("Failed to query %s quota: %s", backend.name, exc)
        return QuotaInfo(
            provider=backend.name,
            source=QuotaSource.UNAVAILABLE,
            detail=f"Quota query failed: {exc}",
        )


def _unconfigured_quota(name: str) -> QuotaInfo:
    """Return the documented free-tier limit of a provider without credentials."""
    backend_class = get_provider(name)
    limit = getattr(backend_class, "monthly_quota", None)
    detail = getattr(backend_class, "quota_detail", "Provider exposes no usage endpoint.")
    if not limit:
        return QuotaInfo(
            provider=name,
            unit=getattr(backend_class, "quota_unit", "conversions"),
            source=QuotaSource.UNAVAILABLE,
            detail=detail,
        )
    return QuotaInfo(
        provider=name,
        limit=limit,
        unit="conversions/month",
        source=QuotaSource.STATIC,
        detail=f"No credentials configured. {detail}",
    )
