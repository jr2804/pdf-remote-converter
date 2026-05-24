"""Tests for converter facade."""

from __future__ import annotations

from pathlib import Path

import pytest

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
