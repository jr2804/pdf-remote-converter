"""Tests for provider base classes and protocols."""

from __future__ import annotations

from pathlib import Path
from typing import cast

import pytest

from pdf_remote_converter.providers.base import AbstractProvider, ProviderBackend
from pdf_remote_converter.providers.models import ConversionResult


def test_conversion_result_fields(tmp_path: Path) -> None:
    """Ensure ConversionResult stores expected fields."""
    output_path = tmp_path / "output.pdf"
    result = ConversionResult(
        output_path=output_path,
        provider="mock",
        from_cache=True,
        credits_used=2,
    )

    assert result.output_path == output_path
    assert result.provider == "mock"
    assert result.from_cache is True
    assert result.credits_used == 2


def test_provider_backend_protocol(mock_provider: ProviderBackend) -> None:
    """Confirm that the mock provider satisfies the protocol."""
    provider = cast(ProviderBackend, mock_provider)

    assert provider.name == "mock"
    assert "docx" in provider.supported_formats
    assert provider.monthly_quota == 100
    assert provider.quota_remaining == 100
    assert provider.is_healthy() is True


def test_abstract_provider_is_healthy() -> None:
    """Verify the default health behavior."""
    provider = AbstractProvider(
        name="base",
        supported_formats={"docx"},
        monthly_quota=10,
        quota_remaining=0,
    )

    assert provider.is_healthy() is False


def test_mock_provider_conversion_flow(
    mock_provider: ProviderBackend,
    temp_input_file: Path,
    temp_output_dir: Path,
) -> None:
    """Ensure mock provider conversion writes output file."""
    output_path = temp_output_dir / "result.pdf"
    result = mock_provider.convert(temp_input_file, output_path)

    assert output_path.exists()
    assert result.output_path == output_path
    assert result.provider == "mock"
    assert result.from_cache is False
    assert result.credits_used == 1


def test_abstract_provider_perform_convert_not_implemented(tmp_path: Path) -> None:
    """Ensure the base provider raises NotImplementedError for conversions."""
    provider = AbstractProvider(
        name="base",
        supported_formats={"docx"},
        monthly_quota=10,
        quota_remaining=10,
    )
    input_path = tmp_path / "sample.docx"
    input_path.write_text("hello", encoding="utf-8")

    with pytest.raises(NotImplementedError):
        provider.convert(input_path, tmp_path / "output.pdf")
