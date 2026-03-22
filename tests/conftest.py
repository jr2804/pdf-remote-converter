"""Pytest configuration and fixtures for PDF Remote Converter."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pytest

from pdf_remote_converter.config import ProviderSettings
from pdf_remote_converter.providers.models import ConversionResult


@dataclass
class MockProvider:
    """Simple mock provider for test usage."""

    name: str = "mock"
    supported_formats: set[str] | None = None
    monthly_quota: int = 100
    quota_remaining: int = 100

    def __post_init__(self) -> None:
        """Apply default supported formats."""
        if self.supported_formats is None:
            self.supported_formats = {"docx", "xlsx", "pptx"}

    def convert(self, input_path: Path, output_path: Path) -> ConversionResult:
        """Simulate a conversion by creating an output file."""
        output_path.write_bytes(input_path.read_bytes())
        return ConversionResult(
            output_path=output_path,
            provider=self.name,
            from_cache=False,
            credits_used=1,
        )

    def is_healthy(self) -> bool:
        """Return True when quota remains."""
        return self.quota_remaining > 0


@pytest.fixture
def mock_provider() -> MockProvider:
    """Return a mock provider instance."""
    return MockProvider()


@pytest.fixture
def temp_input_file(tmp_path: Path) -> Path:
    """Create a temporary Office file for conversion tests."""
    input_path = tmp_path / "sample.docx"
    input_path.write_text("sample", encoding="utf-8")
    return input_path


@pytest.fixture
def temp_output_dir(tmp_path: Path) -> Path:
    """Return a temporary output directory."""
    output_dir = tmp_path / "output"
    output_dir.mkdir(parents=True, exist_ok=True)
    return output_dir


@pytest.fixture
def provider_settings(cache: pytest.Cache) -> ProviderSettings:
    """Return mocked provider settings for tests."""
    cache_dir = Path(str(cache.mkdir("provider-settings")))
    return ProviderSettings(
        cloudconvert_api_key="cloud-key",
        adobe_client_id=None,
        zamzar_api_key="zamzar-key",
        api_key="generic-key",
        cache_dir=cache_dir,
        default_provider="cloudconvert",
    )
