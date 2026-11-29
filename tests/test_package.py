"""Smoke tests for the generated package scaffold."""

from __future__ import annotations

import runpy
from importlib.metadata import PackageNotFoundError
from pathlib import Path

import pytest
from conftest import MockProvider

import pdf_remote_converter
from pdf_remote_converter import __about__
from pdf_remote_converter.cli import app as cli_app
from pdf_remote_converter.cli import commands
from pdf_remote_converter.providers.models import ConversionResult


def test_package_exposes_version() -> None:
    """Importing the package and its metadata module must work."""
    assert pdf_remote_converter.__version__
    assert __about__.__title__ == "pdf_remote_converter"


def test_cli_version_uses_metadata() -> None:
    """The CLI version callback reads installed package metadata."""
    assert cli_app._get_version()


def test_cli_version_falls_back_without_metadata(monkeypatch: pytest.MonkeyPatch) -> None:
    """The CLI still reports a version when package metadata is unavailable."""

    def missing(_name: str) -> str:
        raise PackageNotFoundError

    monkeypatch.setattr(cli_app, "version", missing)

    assert cli_app._get_version() == "0.0.0"


def test_cli_main_invokes_app(monkeypatch: pytest.MonkeyPatch) -> None:
    """The console entry point delegates to the Cyclopts app."""
    invoked: list[bool] = []
    monkeypatch.setattr(cli_app, "app", lambda: invoked.append(True))

    cli_app.main()

    assert invoked == [True]


def test_dunder_main_invokes_main(monkeypatch: pytest.MonkeyPatch) -> None:
    """`python -m pdf_remote_converter` runs the CLI entry point."""
    invoked: list[bool] = []
    monkeypatch.setattr(cli_app, "main", lambda: invoked.append(True))

    runpy.run_module("pdf_remote_converter", run_name="__main__")

    assert invoked == [True]


def test_convert_command_is_registered() -> None:
    """The convert command is registered on the app."""
    assert commands.convert is not None
    assert "convert" in cli_app.app._commands


def test_convert_command_writes_output(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """The convert command converts a document and reports the provider."""
    input_file = tmp_path / "sample.docx"
    input_file.write_text("sample", encoding="utf-8")
    output_file = tmp_path / "output.pdf"

    def mock_get_configured(_settings: object) -> list[object]:
        return [MockProvider()]

    def mock_convert_with_failover(
        input_path: Path,
        output_path: Path,
        providers: list[object],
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

    monkeypatch.setattr(
        "pdf_remote_converter.cli.commands.get_configured_providers",
        mock_get_configured,
    )
    monkeypatch.setattr(
        "pdf_remote_converter.cli.commands.convert_with_failover",
        mock_convert_with_failover,
    )

    commands.convert(input_file, output_file)

    out = capsys.readouterr().out
    assert "Converted to" in out
    assert "mock" in out
    assert output_file.exists()
