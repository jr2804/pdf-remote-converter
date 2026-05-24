"""High-level converter facade for programmatic usage."""

from __future__ import annotations

from pathlib import Path

from pdf_remote_converter.config import ProviderSettings
from pdf_remote_converter.providers.models import ConversionResult
from pdf_remote_converter.router import (
    convert_with_failover,
    get_configured_providers,
    select_provider,
)


class Converter:
    """High-level converter API for programmatic usage."""

    def __init__(
        self,
        provider: str | None = None,
        api_key: str | None = None,
        settings: ProviderSettings | None = None,
    ) -> None:
        """Initialize converter with optional provider overrides."""
        self.settings = settings or ProviderSettings()
        self.provider_override = provider
        self.api_key_override = api_key

    def convert(self, input_path: str | Path, output_path: str | Path) -> ConversionResult:
        """Convert an input document to PDF."""
        input_path = Path(input_path)
        output_path = Path(output_path)

        settings = self.settings
        if self.api_key_override:
            settings.api_key = self.api_key_override

        providers = get_configured_providers(settings)

        if self.provider_override:
            selected = select_provider(self.provider_override, settings)
            providers = [selected]

        return convert_with_failover(
            input_path,
            output_path,
            providers,
            min_timeout=self.settings.poll_timeout_min,
            max_timeout=self.settings.poll_timeout_max,
        )
