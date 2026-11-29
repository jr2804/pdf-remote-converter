"""Tests for CLI app initialization."""

from __future__ import annotations

from collections.abc import Callable
from unittest.mock import patch

import pytest
from conftest import CliResult
from cyclopts.completion import ShellDetectionError

from pdf_remote_converter.cli.app import _get_version, show_completion


class StubApp:
    """Minimal stand-in for the Cyclopts app that captures completion calls."""

    def __init__(self, script: str = "# completion script") -> None:
        """Store the script returned by generate_completion."""
        self.script = script
        self.shells: list[str | None] = []

    def generate_completion(self, *, shell: str | None = None) -> str:
        """Record the requested shell and return the stub script."""
        self.shells.append(shell)
        return self.script


def test_cli_app_version(cli: Callable[..., CliResult]) -> None:
    """Test --version flag shows version."""
    result = cli("--version")

    assert result.exit_code == 0
    # A version string is printed on stdout (CalVer in releases, 0.0.0 in dev mode)
    assert result.stdout.strip()


def test_get_version_from_metadata() -> None:
    """Test _get_version retrieves version from package metadata."""
    version = _get_version()

    # Should return either a valid version or fallback
    assert isinstance(version, str)
    assert len(version) > 0


def test_get_version_fallback() -> None:
    """Test _get_version falls back to 0.0.0 when metadata unavailable."""
    # When package is not installed, it should return fallback
    with patch("pdf_remote_converter.cli.app.version", side_effect=Exception("Not found")):
        version = _get_version()
        assert version == "0.0.0"


def test_cli_app_no_args_shows_help(cli: Callable[..., CliResult]) -> None:
    """Test running app with no arguments shows help."""
    result = cli()

    # Exit code 0 for help, or can be non-zero based on no_args_is_help
    assert result.exit_code in (0, 2)
    output = result.stdout + result.stderr
    assert "convert" in output.lower() or "help" in output.lower()


def test_show_completion_uses_detected_shell(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    """Test show_completion prints a script for the detected shell."""
    stub = StubApp()
    monkeypatch.setattr("pdf_remote_converter.cli.app.app", stub)
    _patch_detect_shell(monkeypatch, lambda: "fish")

    show_completion()

    assert stub.shells == ["fish"]
    assert "# completion script" in capsys.readouterr().out


def test_show_completion_falls_back_to_bash(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    """Test show_completion falls back to bash when shell detection fails."""
    stub = StubApp()
    monkeypatch.setattr("pdf_remote_converter.cli.app.app", stub)

    def _fail_detection() -> str:
        msg = "no shell detected"
        raise ShellDetectionError(msg)

    _patch_detect_shell(monkeypatch, _fail_detection)

    show_completion()

    assert stub.shells == ["bash"]
    assert "# completion script" in capsys.readouterr().out


def _patch_detect_shell(monkeypatch: pytest.MonkeyPatch, replacement: Callable[[], str]) -> None:
    """Patch the shell detection used by the CLI app.

    The helper is looked up both in the CLI module and in the Cyclopts
    completion package, so the patch works no matter where it is imported.
    """
    monkeypatch.setattr("cyclopts.completion.detect_shell", replacement, raising=False)
    monkeypatch.setattr("pdf_remote_converter.cli.app.detect_shell", replacement, raising=False)
