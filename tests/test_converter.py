"""Tests for converter facade."""

from __future__ import annotations

from pathlib import Path

import pytest
from conftest import MockProvider

from pdf_remote_converter.config import ProviderSettings
from pdf_remote_converter.converter import Converter
from pdf_remote_converter.providers.models import ConversionResult


def test_converter_initialization() -> None:
    """Ensure converter stores provided settings."""
    settings = ProviderSettings(cloudconvert_api_key="cloud-key")
    converter = Converter(provider="cloudconvert", settings=settings)

    assert converter.settings is settings
    assert converter.provider_override == "cloudconvert"


def test_converter_convert(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Ensure converter uses configured provider to convert."""
    input_path = tmp_path / "input.docx"
    output_path = tmp_path / "output.pdf"
    input_path.write_text("data", encoding="utf-8")

    settings = ProviderSettings(cloudconvert_api_key="cloud-key")
    converter = Converter(settings=settings)

    def fake_convert_with_failover(
        input_file: Path,
        output_file: Path,
        providers: list[object],
        **_kwargs: object,
    ) -> ConversionResult:
        output_file.write_text("ok", encoding="utf-8")
        return ConversionResult(
            output_path=output_file,
            provider="cloudconvert",
            from_cache=False,
            credits_used=1,
        )

    monkeypatch.setattr(
        "pdf_remote_converter.converter.convert_with_failover",
        fake_convert_with_failover,
    )

    result = converter.convert(input_path, output_path)

    assert result.provider == "cloudconvert"
    assert output_path.read_text(encoding="utf-8") == "ok"


def test_converter_api_key_override(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Ensure an API key override is written into the settings."""
    input_path = tmp_path / "input.docx"
    output_path = tmp_path / "output.pdf"
    input_path.write_text("data", encoding="utf-8")

    settings = ProviderSettings(cloudconvert_api_key="cloud-key")
    converter = Converter(api_key="override-key", settings=settings)
    captured: list[ProviderSettings] = []

    def fake_get_configured_providers(provider_settings: ProviderSettings) -> list[object]:
        captured.append(provider_settings)
        return []

    def fake_convert_with_failover(
        input_file: Path,
        output_file: Path,
        providers: list[object],
        **_kwargs: object,
    ) -> ConversionResult:
        return ConversionResult(
            output_path=output_file,
            provider="cloudconvert",
            from_cache=False,
            credits_used=1,
        )

    monkeypatch.setattr(
        "pdf_remote_converter.converter.get_configured_providers",
        fake_get_configured_providers,
    )
    monkeypatch.setattr(
        "pdf_remote_converter.converter.convert_with_failover",
        fake_convert_with_failover,
    )

    converter.convert(input_path, output_path)

    assert captured[0].api_key == "override-key"
    assert settings.api_key == "override-key"


def test_converter_provider_override(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Ensure a provider override replaces the configured provider list."""
    input_path = tmp_path / "input.docx"
    output_path = tmp_path / "output.pdf"
    input_path.write_text("data", encoding="utf-8")

    settings = ProviderSettings(cloudconvert_api_key="cloud-key", zamzar_api_key="zamzar-key")
    converter = Converter(provider="zamzar", settings=settings)
    selected = MockProvider(name="zamzar")
    captured: list[list[object]] = []

    def fake_get_configured_providers(provider_settings: ProviderSettings) -> list[object]:
        return [MockProvider(name="cloudconvert")]

    def fake_select_provider(preferred: str | None, provider_settings: ProviderSettings) -> object:
        assert preferred == "zamzar"
        return selected

    def fake_convert_with_failover(
        input_file: Path,
        output_file: Path,
        providers: list[object],
        **_kwargs: object,
    ) -> ConversionResult:
        captured.append(providers)
        return ConversionResult(
            output_path=output_file,
            provider="zamzar",
            from_cache=False,
            credits_used=1,
        )

    monkeypatch.setattr(
        "pdf_remote_converter.converter.get_configured_providers",
        fake_get_configured_providers,
    )
    monkeypatch.setattr(
        "pdf_remote_converter.converter.select_provider",
        fake_select_provider,
    )
    monkeypatch.setattr(
        "pdf_remote_converter.converter.convert_with_failover",
        fake_convert_with_failover,
    )

    result = converter.convert(input_path, output_path)

    assert captured == [[selected]]
    assert result.provider == "zamzar"
