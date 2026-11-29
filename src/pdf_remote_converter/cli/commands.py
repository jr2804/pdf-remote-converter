"""CLI command implementations for PDF Remote Converter."""

from __future__ import annotations

import json
import logging
import sys
from pathlib import Path

from pdf_remote_converter.cli import args
from pdf_remote_converter.cli.render import format_quota_table, quota_to_dict
from pdf_remote_converter.config import ProviderSettings
from pdf_remote_converter.logging import setup_logging
from pdf_remote_converter.quota import query_quota
from pdf_remote_converter.router import (
    convert_with_failover,
    get_configured_providers,
    select_provider,
)

# Application name for environment variables
APP_NAME_UPPERCASE = "PDF_REMOTE_CONVERTER"

logger = logging.getLogger(__name__)


# Convert command


def convert(
    input_file: args.InputFile,
    output_file: args.OutputFile,
    /,
    *,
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
        print("Error: No providers configured. Set at least one API key.", file=sys.stderr)
        raise SystemExit(1)

    if provider:
        try:
            selected = select_provider(provider, settings)
            providers = [selected]
        except Exception as exc:
            print(f"Error: {exc}", file=sys.stderr)
            raise SystemExit(1) from exc

    try:
        result = convert_with_failover(
            Path(input_file),
            Path(output_file),
            providers,
            force=force,
            min_timeout=settings.poll_timeout_min,
            max_timeout=settings.poll_timeout_max,
        )
        print(f"Converted to {output_file} using {result.provider}")
        if result.from_cache:
            print("(from cache)")
    except Exception as exc:
        print(f"Error: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc


# Quota command


def quota(
    *,
    provider: args.Provider = None,
    json_output: args.JsonOutput = False,
    verbose: args.Verbose = False,
) -> None:
    """Show quota and usage information for the provider backends."""
    setup_logging(verbose)

    try:
        reports = query_quota(ProviderSettings(), provider)
    except Exception as exc:
        print(f"Error: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc

    if json_output:
        print(json.dumps([quota_to_dict(report) for report in reports], indent=2))
        return

    print(format_quota_table(reports))
