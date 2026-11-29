"""Tests for PDF Remote Converter CLI integration."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Never

import pytest
from conftest import CliResult, MockProvider

from pdf_remote_converter.config import ProviderSettings
from pdf_remote_converter.exceptions import AuthenticationError, ProviderNotConfiguredError
from pdf_remote_converter.providers.base import ProviderBackend
from pdf_remote_converter.providers.models import ConversionResult


def test_cli_convert_success(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, cli: Callable[..., CliResult]) -> None:
    """Test successful CLI conversion with configured provider."""
    input_file = tmp_path / "sample.docx"
    input_file.write_text("test content", encoding="utf-8")
    output_file = tmp_path / "output.pdf"

    def mock_get_configured(settings: ProviderSettings) -> list[MockProvider]:
        return [MockProvider()]

    def mock_convert_with_failover(
        input_path: Path,
        output_path: Path,
        providers: list[ProviderBackend],
        force: bool = False,
        **_kwargs: object,
    ) -> ConversionResult:
        output_path.write_bytes(b"%PDF-1.4")
        return ConversionResult(
            output_path=output_path,
            provider="mock",
            from_cache=False,
            credits_used=1,
        )

    monkeypatch.setenv("CLOUDCONVERT_API_KEY", "test-key")
    monkeypatch.setattr(
        "pdf_remote_converter.cli.commands.get_configured_providers",
        mock_get_configured,
    )
    monkeypatch.setattr(
        "pdf_remote_converter.cli.commands.convert_with_failover",
        mock_convert_with_failover,
    )

    result = cli("convert", str(input_file), str(output_file))

    assert result.exit_code == 0
    assert "Converted to" in result.stdout
    assert "mock" in result.stdout
    assert output_file.exists()


def test_cli_no_provider_configured(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, cli: Callable[..., CliResult]) -> None:
    """Test CLI error when no providers are configured."""
    input_file = tmp_path / "sample.docx"
    input_file.write_text("test", encoding="utf-8")
    output_file = tmp_path / "output.pdf"

    # Clear all provider env vars
    monkeypatch.delenv("CLOUDCONVERT_API_KEY", raising=False)
    monkeypatch.delenv("ADOBE_CLIENT_ID", raising=False)
    monkeypatch.delenv("ZAMZAR_API_KEY", raising=False)
    monkeypatch.delenv("PDF_REMOTE_CONVERTER_API_KEY", raising=False)

    result = cli("convert", str(input_file), str(output_file))

    assert result.exit_code == 1
    # Error output goes to stderr
    output = result.stdout + result.stderr
    assert "Error" in output


def test_cli_provider_auth_error(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, cli: Callable[..., CliResult]) -> None:
    """Test CLI error handling for authentication failures."""
    input_file = tmp_path / "sample.docx"
    input_file.write_text("test", encoding="utf-8")
    output_file = tmp_path / "output.pdf"

    def mock_get_configured(settings: ProviderSettings) -> list[MockProvider]:
        return [MockProvider()]

    def mock_convert_fail(
        input_path: Path,
        output_path: Path,
        providers: list[ProviderBackend],
        force: bool = False,
        **_kwargs: object,
    ) -> Never:
        raise AuthenticationError("Mock auth failed")

    monkeypatch.setenv("CLOUDCONVERT_API_KEY", "bad-key")
    monkeypatch.setattr(
        "pdf_remote_converter.cli.commands.get_configured_providers",
        mock_get_configured,
    )
    monkeypatch.setattr(
        "pdf_remote_converter.cli.commands.convert_with_failover",
        mock_convert_fail,
    )

    result = cli("convert", str(input_file), str(output_file))

    assert result.exit_code == 1
    # Error output goes to stderr
    output = result.stdout + result.stderr
    assert "Error" in output


def test_cli_cache_hit(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, cli: Callable[..., CliResult]) -> None:
    """Test CLI reports cache hit when applicable."""
    input_file = tmp_path / "sample.docx"
    input_file.write_text("cached content", encoding="utf-8")
    output_file = tmp_path / "output.pdf"

    def mock_get_configured(settings: ProviderSettings) -> list[MockProvider]:
        return [MockProvider()]

    def mock_convert_cached(
        input_path: Path,
        output_path: Path,
        providers: list[ProviderBackend],
        force: bool = False,
        **_kwargs: object,
    ) -> ConversionResult:
        output_path.write_bytes(b"%PDF-cached")
        return ConversionResult(
            output_path=output_path,
            provider="mock",
            from_cache=True,  # Indicate this came from cache
            credits_used=0,
        )

    monkeypatch.setenv("CLOUDCONVERT_API_KEY", "test-key")
    monkeypatch.setattr(
        "pdf_remote_converter.cli.commands.get_configured_providers",
        mock_get_configured,
    )
    monkeypatch.setattr(
        "pdf_remote_converter.cli.commands.convert_with_failover",
        mock_convert_cached,
    )

    result = cli("convert", str(input_file), str(output_file))

    assert result.exit_code == 0
    assert "from cache" in result.stdout


def test_cli_verbose_logging(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, cli: Callable[..., CliResult]) -> None:
    """Test CLI --verbose flag enables debug logging."""
    input_file = tmp_path / "sample.docx"
    input_file.write_text("test", encoding="utf-8")
    output_file = tmp_path / "output.pdf"

    verbose_called = False

    def mock_setup_logging(verbose: bool) -> None:
        nonlocal verbose_called
        verbose_called = verbose

    def mock_get_configured(settings: ProviderSettings) -> list[MockProvider]:
        return [MockProvider()]

    def mock_convert_with_failover(
        input_path: Path,
        output_path: Path,
        providers: list[ProviderBackend],
        force: bool = False,
        **_kwargs: object,
    ) -> ConversionResult:
        output_path.write_bytes(b"%PDF")
        return ConversionResult(
            output_path=output_path,
            provider="mock",
            from_cache=False,
            credits_used=1,
        )

    monkeypatch.setenv("CLOUDCONVERT_API_KEY", "test-key")
    monkeypatch.setattr(
        "pdf_remote_converter.cli.commands.setup_logging",
        mock_setup_logging,
    )
    monkeypatch.setattr(
        "pdf_remote_converter.cli.commands.get_configured_providers",
        mock_get_configured,
    )
    monkeypatch.setattr(
        "pdf_remote_converter.cli.commands.convert_with_failover",
        mock_convert_with_failover,
    )

    result = cli("convert", "--verbose", str(input_file), str(output_file))

    assert result.exit_code == 0
    assert verbose_called is True


def test_cli_force_flag(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, cli: Callable[..., CliResult]) -> None:
    """Test CLI --force flag bypasses cache."""
    input_file = tmp_path / "sample.docx"
    input_file.write_text("test", encoding="utf-8")
    output_file = tmp_path / "output.pdf"

    force_flag_received = False

    def mock_get_configured(settings: ProviderSettings) -> list[MockProvider]:
        return [MockProvider()]

    def mock_convert_with_failover(
        input_path: Path,
        output_path: Path,
        providers: list[ProviderBackend],
        force: bool = False,
        **_kwargs: object,
    ) -> ConversionResult:
        nonlocal force_flag_received
        force_flag_received = force
        output_path.write_bytes(b"%PDF")
        return ConversionResult(
            output_path=output_path,
            provider="mock",
            from_cache=False,
            credits_used=1,
        )

    monkeypatch.setenv("CLOUDCONVERT_API_KEY", "test-key")
    monkeypatch.setattr(
        "pdf_remote_converter.cli.commands.get_configured_providers",
        mock_get_configured,
    )
    monkeypatch.setattr(
        "pdf_remote_converter.cli.commands.convert_with_failover",
        mock_convert_with_failover,
    )

    result = cli("convert", "--force", str(input_file), str(output_file))

    assert result.exit_code == 0
    assert force_flag_received is True


def test_cli_explicit_provider(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, cli: Callable[..., CliResult]) -> None:
    """Test CLI --provider flag selects specific provider."""
    input_file = tmp_path / "sample.docx"
    input_file.write_text("test", encoding="utf-8")
    output_file = tmp_path / "output.pdf"

    selected_provider: str | None = None

    def mock_get_configured(settings: ProviderSettings) -> list[MockProvider]:
        return [MockProvider(name="cloudconvert"), MockProvider(name="adobe")]

    def mock_select_provider(preferred: str | None, settings: ProviderSettings) -> ProviderBackend:
        nonlocal selected_provider
        selected_provider = preferred
        return MockProvider(name=preferred or "cloudconvert")

    def mock_convert_with_failover(
        input_path: Path,
        output_path: Path,
        providers: list[ProviderBackend],
        force: bool = False,
        **_kwargs: object,
    ) -> ConversionResult:
        output_path.write_bytes(b"%PDF")
        return ConversionResult(
            output_path=output_path,
            provider=providers[0].name,
            from_cache=False,
            credits_used=1,
        )

    monkeypatch.setenv("CLOUDCONVERT_API_KEY", "test-key")
    monkeypatch.setenv("ADOBE_CLIENT_ID", "adobe-id")
    monkeypatch.setenv("ADOBE_CLIENT_SECRET", "adobe-secret")
    monkeypatch.setattr(
        "pdf_remote_converter.cli.commands.get_configured_providers",
        mock_get_configured,
    )
    monkeypatch.setattr(
        "pdf_remote_converter.cli.commands.select_provider",
        mock_select_provider,
    )
    monkeypatch.setattr(
        "pdf_remote_converter.cli.commands.convert_with_failover",
        mock_convert_with_failover,
    )

    result = cli("convert", "--provider", "adobe", str(input_file), str(output_file))

    assert result.exit_code == 0
    assert selected_provider == "adobe"


def test_cli_help(cli: Callable[..., CliResult]) -> None:
    """Test CLI help text is displayed correctly."""
    result = cli("--help")

    assert result.exit_code == 0
    assert "Converts MS Office documents" in result.stdout


def test_cli_convert_help(cli: Callable[..., CliResult]) -> None:
    """Test convert command help text is available."""
    result = cli("convert", "--help")

    assert result.exit_code == 0
    assert "Input Office file" in result.stdout or "help" in result.stdout.lower()


def test_cli_api_key_override(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, cli: Callable[..., CliResult]) -> None:
    """Test CLI --api-key overrides the generic API key in the settings."""
    input_file = tmp_path / "sample.docx"
    input_file.write_text("test", encoding="utf-8")
    output_file = tmp_path / "output.pdf"

    captured_settings: list[ProviderSettings] = []

    def mock_get_configured(settings: ProviderSettings) -> list[MockProvider]:
        captured_settings.append(settings)
        return [MockProvider()]

    def mock_convert_with_failover(
        input_path: Path,
        output_path: Path,
        providers: list[ProviderBackend],
        force: bool = False,
        **_kwargs: object,
    ) -> ConversionResult:
        output_path.write_bytes(b"%PDF")
        return ConversionResult(
            output_path=output_path,
            provider="mock",
            from_cache=False,
            credits_used=1,
        )

    monkeypatch.setenv("CLOUDCONVERT_API_KEY", "test-key")
    monkeypatch.setattr(
        "pdf_remote_converter.cli.commands.get_configured_providers",
        mock_get_configured,
    )
    monkeypatch.setattr(
        "pdf_remote_converter.cli.commands.convert_with_failover",
        mock_convert_with_failover,
    )

    result = cli("convert", "--api-key", "override-key", str(input_file), str(output_file))

    assert result.exit_code == 0
    assert captured_settings
    assert captured_settings[0].api_key == "override-key"


def test_cli_provider_selection_failure(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, cli: Callable[..., CliResult]) -> None:
    """Test CLI reports an error when the requested provider cannot be selected."""
    input_file = tmp_path / "sample.docx"
    input_file.write_text("test", encoding="utf-8")
    output_file = tmp_path / "output.pdf"

    def mock_get_configured(settings: ProviderSettings) -> list[MockProvider]:
        return [MockProvider(name="cloudconvert")]

    def mock_select_provider(preferred: str | None, settings: ProviderSettings) -> ProviderBackend:
        msg = "Provider 'adobe' not configured."
        raise ProviderNotConfiguredError(msg)

    monkeypatch.setenv("CLOUDCONVERT_API_KEY", "test-key")
    monkeypatch.setattr(
        "pdf_remote_converter.cli.commands.get_configured_providers",
        mock_get_configured,
    )
    monkeypatch.setattr(
        "pdf_remote_converter.cli.commands.select_provider",
        mock_select_provider,
    )

    result = cli("convert", "--provider", "adobe", str(input_file), str(output_file))

    assert result.exit_code == 1
    assert "Error" in result.stderr


def test_cli_convert_with_self_hosted_provider(cli: Callable[..., CliResult], tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Test the self-hosted provider is used without any other credentials."""
    input_file = tmp_path / "sample.docx"
    input_file.write_text("test", encoding="utf-8")
    output_file = tmp_path / "output.pdf"

    monkeypatch.delenv("CLOUDCONVERT_API_KEY", raising=False)
    monkeypatch.delenv("ADOBE_CLIENT_ID", raising=False)
    monkeypatch.delenv("ADOBE_CLIENT_SECRET", raising=False)
    monkeypatch.delenv("APYHUB_API_KEY", raising=False)
    monkeypatch.delenv("ZAMZAR_API_KEY", raising=False)
    monkeypatch.delenv("PDF_REMOTE_CONVERTER_API_KEY", raising=False)
    # An endpoint nothing listens on, so the conversion fails fast.
    monkeypatch.setenv("PDF_REMOTE_CONVERTER_LIBREOFFICE_URL", "http://127.0.0.1:1")

    result = cli("convert", "--provider", "libreoffice", str(input_file), str(output_file))

    assert result.exit_code == 1
    assert "Error" in result.stderr
    assert "libreoffice" in result.stderr
