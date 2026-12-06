"""The layered configuration files, discovered by config-hierarchy.

The hierarchy mirrors mise's convention: ``pdf-remote-converter.toml`` and
``.config/pdf-remote-converter/config.toml`` in the working directory and every
parent directory (the closest match wins, ``*.local.toml`` variants over the
shared files, ``conf.d`` drop-ins), the user configuration in
``~/.config/pdf-remote-converter/`` and a machine-wide file in
``/etc/pdf-remote-converter/``. This module is the only place that talks to the
config-hierarchy library: reads and merges come through here, while policy
(validation, environment precedence, secrets) stays in the rest of the package.
"""

from __future__ import annotations

import os
from pathlib import Path

from config_hierarchy import Hierarchy, HierarchyError
from config_hierarchy.loading import MergedConfig
from config_hierarchy.loading import load as load_layers

from pdf_remote_converter.exceptions import ConfigurationError

CONFIG_DIR_NAME = "pdf-remote-converter"
CONFIG_FILE_NAME = "config.toml"

_SYSTEM_ROOT = Path("/etc")


def config_path() -> Path:
    """Return the path of the user configuration file."""
    return config_dir() / CONFIG_FILE_NAME


def discovered_files() -> tuple[Path, ...]:
    """Return the configuration files that exist, highest precedence first.

    Raises:
        ConfigurationError: When the files cannot be discovered or expanded.
    """
    try:
        return tuple(hierarchy().discover())
    except HierarchyError as exc:
        raise ConfigurationError(str(exc)) from exc


def discovered_locations() -> tuple[tuple[str, Path], ...]:
    """Return ``(scope, path)`` for every configuration file that exists.

    Scopes are ``project``, ``user`` and ``system``; the order is the
    precedence order (the closest project match first).

    Raises:
        ConfigurationError: When the hierarchy cannot be built.
    """
    try:
        return tuple((location.scope, location.path) for location in hierarchy().locations() if location.path.exists())
    except HierarchyError as exc:
        raise ConfigurationError(str(exc)) from exc


def hierarchy() -> Hierarchy:
    """Return this application's configuration hierarchy.

    The user scope is pinned to the base directory ``config_dir()`` computes,
    so the reader and the writer cannot disagree about where the user file
    lives, and the behaviour does not depend on when the environment is read.
    """
    return Hierarchy.for_app(CONFIG_DIR_NAME, system_root=_SYSTEM_ROOT, xdg_config_home=config_dir().parent)


def config_dir() -> Path:
    """Return the directory holding the user configuration.

    ``XDG_CONFIG_HOME`` replaces ``~/.config`` when it is set.
    """
    xdg_config_home = os.environ.get("XDG_CONFIG_HOME")
    base = Path(xdg_config_home).expanduser() if xdg_config_home else Path.home() / ".config"
    return base / CONFIG_DIR_NAME


def read_layers(files: tuple[Path, ...]) -> MergedConfig:
    """Read and merge the given configuration files.

    Args:
        files: The files to read, highest precedence first.

    Returns:
        The merged configuration, with the provenance of every value.

    Raises:
        ConfigurationError: When a file cannot be read or parsed.
    """
    try:
        return load_layers(files, strict=True)
    except HierarchyError as exc:
        raise ConfigurationError(str(exc)) from exc
