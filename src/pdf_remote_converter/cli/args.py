"""CLI arguments, options, and flags for PDF Remote Converter."""

from __future__ import annotations

from pathlib import Path
from typing import Annotated

import typer

# Application name for environment variables
APP_NAME_UPPERCASE = "PDF_REMOTE_CONVERTER"

InputFile = Annotated[Path, typer.Argument(help="Input Office file to convert")]
OutputFile = Annotated[Path, typer.Option("--output", "-o", help="Output PDF file")]
Provider = Annotated[
    str | None,
    typer.Option("--provider", "-p", help="Provider: cloudconvert, adobe, zamzar"),
]
ApiKey = Annotated[str | None, typer.Option("--api-key", help="API key for provider")]
Force = Annotated[
    bool,
    typer.Option("--force/--no-force", help="Force fresh conversion (skip cache)"),
]
Verbose = Annotated[bool, typer.Option("--verbose", "-v", help="Enable verbose output")]
