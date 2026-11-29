"""Cyclopts CLI app for PDF Remote Converter."""

from __future__ import annotations

from importlib.metadata import version

from cyclopts import App
from cyclopts.completion import ShellDetectionError, detect_shell

from pdf_remote_converter.cli import commands


# Version management
def _get_version() -> str:
    """Get application version from package metadata."""
    try:
        return version("pdf-remote-converter")
    except Exception:
        return "0.0.0"  # Fallback for development mode


app = App(
    name="pdf-remote-converter",
    help="Converts MS Office documents (Word, Excel, Powerpoint) to PDF via API providers/remote access. Supported providers offer a generous free tier.",
    version=_get_version,
    version_flags=["--version", "-v"],
)

# Register commands. Commands are plain functions in commands.py — no
# @app.command decorators there, no import of `app`: this avoids the
# circular import (commands.py <-> app.py) and keeps pyreorder from
# re-sorting this file into a broken state.
app.command(commands.convert)
app.command(commands.quota)

# The `config` group holds the commands that read and write the per-user
# configuration file.
config_app = App(
    name="config",
    help="Read and write the per-user configuration in ~/.config/pdf-remote-converter/config.toml.",
)
config_app.command(commands.config_get, name="get")
config_app.command(commands.config_set, name="set")
config_app.command(commands.config_list, name="list")
config_app.command(commands.config_path, name="path")
app.command(config_app)


# Enable `pdf-remote-converter --install-completion`.
app.register_install_completion_command()


def show_completion() -> None:
    """Show completion for the current shell, to copy it or customize the installation."""
    try:
        shell = detect_shell()
    except ShellDetectionError:
        shell = "bash"
    print(app.generate_completion(shell=shell))


# Enable `pdf-remote-converter --show-completion`.
app.command(show_completion, name="--show-completion")


def main() -> None:
    """Entry point for the CLI application."""
    app()
