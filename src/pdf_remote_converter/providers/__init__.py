"""Provider abstractions and registry helpers."""

from __future__ import annotations

from pdf_remote_converter.providers.adobe import AdobeProvider
from pdf_remote_converter.providers.apyhub import ApyHubProvider
from pdf_remote_converter.providers.base import AbstractProvider, ProviderBackend
from pdf_remote_converter.providers.cloudconvert import CloudConvertProvider
from pdf_remote_converter.providers.google_drive import GoogleDriveProvider
from pdf_remote_converter.providers.libreoffice import LibreOfficeProvider
from pdf_remote_converter.providers.models import ConversionResult
from pdf_remote_converter.providers.zamzar import ZamzarProvider

PROVIDERS: dict[str, type[ProviderBackend]] = {
    "cloudconvert": CloudConvertProvider,
    "adobe": AdobeProvider,
    "apyhub": ApyHubProvider,
    "google_drive": GoogleDriveProvider,
    "zamzar": ZamzarProvider,
    "libreoffice": LibreOfficeProvider,
}

PROVIDER_NAMES: tuple[str, ...] = tuple(PROVIDERS)


def get_provider(name: str) -> type[ProviderBackend]:
    """Return the provider backend class for the given name."""
    if name not in PROVIDERS:
        msg = f"Provider '{name}' is not registered."
        raise ValueError(msg)
    return PROVIDERS[name]


__all__ = [
    "PROVIDERS",
    "PROVIDER_NAMES",
    "AbstractProvider",
    "AdobeProvider",
    "ApyHubProvider",
    "CloudConvertProvider",
    "ConversionResult",
    "GoogleDriveProvider",
    "LibreOfficeProvider",
    "ProviderBackend",
    "ZamzarProvider",
    "get_provider",
]
