"""CLI command implementations for PDF Remote Converter."""

from __future__ import annotations

import json
import logging
import sys
from getpass import getpass
from pathlib import Path

from pdf_remote_converter.cli import args
from pdf_remote_converter.cli.render import format_quota_table, quota_to_dict
from pdf_remote_converter.configfiles import config_path as user_config_path
from pdf_remote_converter.configfiles import discovered_locations
from pdf_remote_converter.logging import setup_logging
from pdf_remote_converter.quota import query_quota
from pdf_remote_converter.router import (
    convert_with_failover,
    get_configured_providers,
    select_provider,
)
from pdf_remote_converter.settings import (
    get_config_value,
    list_config_values,
    load_settings,
    set_config_value,
)
from pdf_remote_converter.userconfig import SECRET_FIELDS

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

    settings = load_settings()
    if api_key:
        settings.api_key = api_key

    if provider:
        try:
            providers = [select_provider(provider, settings)]
        except Exception as exc:
            print(f"Error: {exc}", file=sys.stderr)
            raise SystemExit(1) from exc
    else:
        providers = get_configured_providers(settings)
        if not providers:
            print("Error: No providers configured. Set at least one API key.", file=sys.stderr)
            raise SystemExit(1)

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
        reports = query_quota(load_settings(), provider)
    except Exception as exc:
        print(f"Error: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc

    if json_output:
        print(json.dumps([quota_to_dict(report) for report in reports], indent=2))
        return

    print(format_quota_table(reports))


# Config commands


def config_get(name: str) -> None:
    """Print a configuration value."""
    try:
        value = get_config_value(name)
    except Exception as exc:
        print(f"Error: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc

    if value is None:
        print(f"Error: '{name}' is not set.", file=sys.stderr)
        raise SystemExit(1)

    print(value)


def config_set(name: str, /, value: str | None = None) -> None:
    """Store a configuration value.

    Without a value it is read from the terminal without echo, which keeps a
    credential out of the shell history.
    """
    if value is None:
        value = getpass(f"Value of {name}: ")

    try:
        set_config_value(name, value)
    except Exception as exc:
        print(f"Error: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc

    print(f"Set {name}.")


def config_list() -> None:
    """List the configuration values and the status of the secrets."""
    try:
        values = list_config_values()
    except Exception as exc:
        print(f"Error: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc

    for name, value in values.items():
        # A credential is never printed: the output may be logged or shared.
        shown = "(set)" if name in SECRET_FIELDS and value is not None else value
        print(f"{name} = {shown if shown is not None else '(not set)'}")


def config_path() -> None:
    """Print the configuration files that exist, closest match first."""
    print(str(user_config_path()))
    locations = discovered_locations()
    if any(scope != "user" for scope, _ in locations):
        for scope, path in locations:
            print(f"{scope}: {path}")
