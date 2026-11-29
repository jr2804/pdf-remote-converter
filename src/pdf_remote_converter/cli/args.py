"""CLI arguments, options, and flags for PDF Remote Converter."""

from __future__ import annotations

from pathlib import Path
from typing import Annotated

from cyclopts import Parameter

# Application name for environment variables
APP_NAME_UPPERCASE = "PDF_REMOTE_CONVERTER"

# Global options

# Command-specific arguments

InputFile = Annotated[Path, Parameter(help="Input Office file to convert")]
OutputFile = Annotated[Path, Parameter(help="Output PDF file path")]
Provider = Annotated[
    str | None,
    Parameter(
        name="--provider",
        alias="-p",
        help="Provider: cloudconvert, adobe, apyhub, google_drive, zamzar, libreoffice",
    ),
]
ApiKey = Annotated[
    str | None,
    Parameter(name="--api-key", help="API key for provider"),
]
Force = Annotated[
    bool,
    Parameter(help="Force fresh conversion (skip cache)"),
]
JsonOutput = Annotated[
    bool,
    Parameter(name="--json", help="Emit the report as JSON"),
]
Verbose = Annotated[
    bool,
    Parameter(
        name="--verbose",
        alias="-v",
        help="Enable verbose output",
        negative="",
    ),
]
