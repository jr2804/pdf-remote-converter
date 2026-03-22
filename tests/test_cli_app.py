"""Tests for CLI app initialization."""

from __future__ import annotations

from unittest.mock import patch

from typer.testing import CliRunner

from pdf_remote_converter.cli.app import _get_version, app

runner = CliRunner()


def test_cli_app_version() -> None:
    """Test --version flag shows version."""
    result = runner.invoke(app, ["--version"])

    assert result.exit_code == 0
    # Version should be displayed (could be 0.0.0 in dev mode)
    assert "0.0.0" in result.stdout or "version" in result.stdout.lower()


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


def test_cli_app_no_args_shows_help() -> None:
    """Test running app with no arguments shows help."""
    result = runner.invoke(app, [])

    # Exit code 0 for help, or can be non-zero based on no_args_is_help
    assert result.exit_code in (0, 2)
    output = result.stdout or result.stderr or ""
    assert "convert" in output.lower() or "help" in output.lower()
