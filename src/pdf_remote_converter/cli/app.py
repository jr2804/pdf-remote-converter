"""Typer CLI app for PDF Remote Converter."""

from __future__ import annotations

from importlib.metadata import version

import typer


# Version management
def _get_version() -> str:
    """Get application version from package metadata."""
    try:
        return version("pdf_remote_converter")
    except Exception:
        return "0.0.0"  # Fallback for development mode


app = typer.Typer(
    name="pdf_remote_converter",
    help="Converts MS Office documents (Word, Excel, Powerpoint) to PDF via API providers/remote access. Supported providers offer a generous free tier.",
    add_completion=True,
    no_args_is_help=True,
)


@app.callback(invoke_without_command=True)
def _callback(
    version: bool = typer.Option(
        False,
        "--version",
        "-v",
        help="Show version and exit",
        is_eager=True,
    ),
) -> None:
    """Converts MS Office documents (Word, Excel, Powerpoint) to PDF via API providers/remote access. Supported providers offer a generous free tier."""
    if version:
        typer.echo(_get_version())
        raise typer.Exit()


def main() -> None:
    """Entry point for the CLI application."""
    app()


# Import commands to register them with app
from pdf_remote_converter.cli import commands  # noqa: E402, F401
