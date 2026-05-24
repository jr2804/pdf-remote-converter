"""CLI command implementations for PDF Remote Converter."""

from __future__ import annotations

import logging
from pathlib import Path

import typer

from pdf_remote_converter.cli import args
from pdf_remote_converter.cli.app import app
from pdf_remote_converter.config import ProviderSettings
from pdf_remote_converter.logging import setup_logging
from pdf_remote_converter.router import (
    convert_with_failover,
    get_configured_providers,
    select_provider,
)

logger = logging.getLogger(__name__)

# Application name for environment variables
APP_NAME_UPPERCASE = "PDF_REMOTE_CONVERTER"


@app.command()
def convert(
    input_file: args.InputFile,
    output_file: args.OutputFile,
    provider: args.Provider = None,
    api_key: args.ApiKey = None,
    force: args.Force = False,
    verbose: args.Verbose = False,
) -> None:
    """Convert Office document to PDF using configured providers."""
    setup_logging(verbose)

    settings = ProviderSettings()
    if api_key:
        settings.api_key = api_key
    providers = get_configured_providers(settings)

    if not providers:
        typer.echo("Error: No providers configured. Set at least one API key.", err=True)
        raise typer.Exit(1)

    if provider:
        try:
            selected = select_provider(provider, settings)
            providers = [selected]
        except Exception as exc:
            typer.echo(f"Error: {exc}", err=True)
            raise typer.Exit(1) from exc

    try:
        result = convert_with_failover(
            Path(input_file),
            Path(output_file),
            providers,
            force=force,
            min_timeout=settings.poll_timeout_min,
            max_timeout=settings.poll_timeout_max,
        )
        typer.echo(f"Converted to {output_file} using {result.provider}")
        if result.from_cache:
            typer.echo("(from cache)")
    except Exception as exc:
        typer.echo(f"Error: {exc}", err=True)
        raise typer.Exit(1) from exc
