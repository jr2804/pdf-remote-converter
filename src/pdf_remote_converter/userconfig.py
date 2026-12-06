"""The per-user configuration file and the secrets it points at.

The user configuration file lives in ``~/.config/pdf-remote-converter/config.toml``
and holds two things: the fallback chain of providers, and where the
credentials come from. The credentials themselves are stored by SecretSpec, so
they never have to sit in the configuration file in plain text.

Reading goes through the layered hierarchy (see :mod:`pdf_remote_converter.configfiles`):
project files in the working directory and its parents win over the user file,
which wins over the machine-wide file. The ``[secrets]`` table is read from the
user file only.
"""

from __future__ import annotations

import logging
import os
import tomllib
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import secretspec
import tomlkit
from config_hierarchy.loading import Overlay

from pdf_remote_converter import configfiles
from pdf_remote_converter.configfiles import CONFIG_DIR_NAME, config_dir, config_path
from pdf_remote_converter.exceptions import ConfigurationError
from pdf_remote_converter.providers import PROVIDER_NAMES

SECRET_STORE_DIR_NAME = "secrets"
PROVIDER_PREFERENCE_KEY = "provider_preference"
SETTINGS_TABLE = "settings"
SECRETS_TABLE = "secrets"
DEFAULT_PROFILE = "default"
DEFAULT_RESOLUTION_REASON = "pdf-remote-converter provider credentials"
BUNDLED_SPEC_NAME = "secretspec.toml"
FILE_PROVIDER_PREFIX = "file:"

SECRET_FIELDS: dict[str, str] = {
    "CLOUDCONVERT_API_KEY": "cloudconvert_api_key",
    "ADOBE_CLIENT_ID": "adobe_client_id",
    "ADOBE_CLIENT_SECRET": "adobe_client_secret",
    "APYHUB_API_KEY": "apyhub_api_key",
    "ZAMZAR_API_KEY": "zamzar_api_key",
    "GOOGLE_DRIVE_CREDENTIALS": "google_drive_credentials",
    "PDF_REMOTE_CONVERTER_API_KEY": "api_key",
}

logger = logging.getLogger(__name__)
"""Secret name to the settings field it fills."""

DEFAULT_PROVIDER_PREFERENCE: list[str] = list(PROVIDER_NAMES)
"""The fallback chain used when the user configuration file does not set one."""


@dataclass(frozen=True, slots=True)
class UserConfig:
    """The parsed per-user configuration.

    Attributes:
        path: The configuration file the values came from.
        provider_preference: The fallback chain, empty when it is not set.
        settings: The non-secret parameters from the ``[settings]`` table.
        secret_provider: A single SecretSpec provider URI, or None.
        secret_providers: A chain of SecretSpec provider URIs, or None.
        secret_profile: The SecretSpec profile to resolve.
        secret_spec: The SecretSpec specification to read, or None for the
            bundled one.
        secret_reason: The reason passed to SecretSpec, which it requires.
    """

    path: Path
    provider_preference: list[str] = field(default_factory=list)
    settings: dict[str, Any] = field(default_factory=dict)
    secret_provider: str | None = None
    secret_providers: list[str] = field(default_factory=list)
    secret_profile: str = DEFAULT_PROFILE
    secret_spec: Path | None = None
    secret_reason: str = DEFAULT_RESOLUTION_REASON


@dataclass(frozen=True, slots=True)
class SecretStatus:
    """The status of one secret, without its value.

    Attributes:
        name: Secret name.
        status: ``resolved``, ``missing_optional`` or ``missing_required``.
        source_provider: The provider the value would come from.
    """

    name: str
    status: str
    source_provider: str | None


def load_provider_preference(path: Path | None = None) -> list[str]:
    """Return the fallback chain from the user configuration file.

    Args:
        path: The configuration file to read. The default location is used
            when omitted.

    Returns:
        The configured chain, or an empty list when the file does not set one.
    """
    return load_config(path).provider_preference


def resolve_secrets(config: UserConfig | None = None) -> dict[str, str]:
    """Return the resolved secrets.

    A resolution that fails is not fatal: the credentials may come from the
    environment alone, so the failure is logged and no secrets are returned.

    Args:
        config: The user configuration. It is read from the default location
            when omitted.

    Returns:
        The resolved secrets, by name.
    """
    resolved_config = config or load_config()
    try:
        with (
            secretspec.SecretSpec.builder()
            .with_inline_spec(
                _inline_spec(resolved_config),
                str(spec_path(resolved_config).parent),
            )
            .with_reason(resolved_config.secret_reason)
            .load() as resolved
        ):
            return {name: secret.get for name, secret in resolved.secrets.items() if secret.get is not None}
    except Exception as exc:  # noqa: BLE001 - the environment may still hold the credentials
        logger.warning("Could not resolve the secrets: %s", exc)
        return {}


def secret_statuses(config: UserConfig | None = None) -> list[SecretStatus]:
    """Return the status of every declared secret, without any values.

    Args:
        config: The user configuration. It is read from the default location
            when omitted.

    Returns:
        One status per declared secret.
    """
    resolved_config = config or load_config()
    try:
        report = (
            secretspec.SecretSpec.builder()
            .with_inline_spec(
                _inline_spec(resolved_config),
                str(spec_path(resolved_config).parent),
            )
            .with_reason(resolved_config.secret_reason)
            .report()
        )
    except Exception as exc:  # noqa: BLE001 - the report is a convenience, not a requirement
        logger.warning("Could not read the secret status: %s", exc)
        return []

    return [SecretStatus(name=secret.name, status=secret.status, source_provider=secret.source_provider) for secret in report.secrets]


def set_secret(name: str, value: str, config: UserConfig | None = None) -> Path:
    """Store a secret in the configured SecretSpec file store.

    Args:
        name: The secret name.
        value: The value to store.
        config: The user configuration. It is read from the default location
            when omitted.

    Returns:
        The path of the file the value was written to.

    Raises:
        ConfigurationError: When the provider cannot be written to, or the
            secret is not declared.
    """
    resolved_config = config or load_config()
    providers = secret_providers(resolved_config)
    if len(providers) != 1 or not providers[0].startswith(FILE_PROVIDER_PREFIX):
        msg = (
            f"The secret provider '{providers[0] if providers else ''}' cannot be written from Python. "
            f"Use a single '{FILE_PROVIDER_PREFIX}' provider to store secrets."
        )
        raise ConfigurationError(msg)

    declared = declared_secrets(resolved_config)
    if name not in declared:
        known = ", ".join(sorted(declared))
        msg = f"Unknown secret '{name}'. Declared secrets: {known}."
        raise ConfigurationError(msg)

    target = _secret_store_path(resolved_config, providers[0], name)
    target.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    target.write_text(value, encoding="utf-8")
    os.chmod(target, 0o600)
    return target


def declared_secrets(config: UserConfig | None = None) -> dict[str, dict[str, Any]]:
    """Return the secrets the specification declares for the active profile.

    Args:
        config: The user configuration. It is read from the default location
            when omitted.

    Returns:
        The declared secrets, by name.
    """
    resolved_config = config or load_config()
    path = spec_path(resolved_config)
    if not path.exists():
        return {}
    try:
        data = _read_toml(path)
    except ConfigurationError:
        return {}
    profiles = data.get("profiles")
    if not isinstance(profiles, dict):
        return {}
    profile = profiles.get(resolved_config.secret_profile)
    if not isinstance(profile, dict):
        profile = profiles.get(DEFAULT_PROFILE)
    if not isinstance(profile, dict):
        return {}
    return {name: value for name, value in profile.items() if isinstance(value, dict)}


def load_config(path: Path | None = None) -> UserConfig:
    """Return the parsed user configuration.

    Without an explicit path the configuration is read through the layered
    hierarchy: project files in the working directory and its parents, then
    the user file, then the machine-wide file, with the closest match winning.
    The ``[secrets]`` table is an exception: it is read from the user file
    only, because the secret-store wiring must not change with the directory
    the application runs from.

    Args:
        path: The configuration file to read. Passing a path reads exactly
            that file; the default location is used when omitted.

    Returns:
        The configuration. No file at all yields the defaults.

    Raises:
        ConfigurationError: When a file cannot be read or holds invalid values.
    """
    if path is not None:
        return _load_single(path)
    return _load_layered()


def _load_single(resolved: Path) -> UserConfig:
    """Read one configuration file, ignoring the hierarchy."""
    if not resolved.exists():
        return UserConfig(path=resolved)

    data = _read_toml(resolved)
    settings = _read_table(data, SETTINGS_TABLE, resolved)
    secrets = _read_table(data, SECRETS_TABLE, resolved)
    return _build(resolved, data.get(PROVIDER_PREFERENCE_KEY), settings, secrets, resolved)


def _load_layered() -> UserConfig:
    """Read the layered configuration hierarchy."""
    user_path = config_path()
    files = configfiles.discovered_files()
    if not files:
        return UserConfig(path=user_path)

    merged = configfiles.read_layers(files)
    overlay = merged.overlay()
    _log_layer_conflicts(overlay)

    data = overlay.data
    settings_path = _origin(overlay, SETTINGS_TABLE, user_path)
    settings = _read_table(data, SETTINGS_TABLE, settings_path)

    # The secret-store wiring comes from the user layer only: which store the
    # credentials live in must not depend on the project directory.
    secrets: dict[str, Any] = {}
    if user_path.exists():
        user_data = _read_toml(user_path)
        secrets = _read_table(user_data, SECRETS_TABLE, user_path)

    return _build(user_path, data.get(PROVIDER_PREFERENCE_KEY), settings, secrets, _origin(overlay, PROVIDER_PREFERENCE_KEY, user_path))


def _build(
    path: Path,
    preference: object,
    settings: dict[str, Any],
    secrets: dict[str, Any],
    origin: Path,
) -> UserConfig:
    """Validate the raw configuration pieces into a :class:`UserConfig`."""
    provider = _read_string(secrets, "provider", origin)
    providers = _read_string_list(secrets, "providers", origin)
    if provider and providers:
        msg = f"Set either 'provider' or 'providers' in [{SECRETS_TABLE}] of {origin}, not both."
        raise ConfigurationError(msg)

    profile = _read_string(secrets, "profile", origin) or DEFAULT_PROFILE
    reason = _read_string(secrets, "reason", origin) or DEFAULT_RESOLUTION_REASON
    spec = _read_string(secrets, "spec", origin)
    spec_path = _resolve_spec(spec, path)

    return UserConfig(
        path=path,
        provider_preference=_parse_provider_preference(preference, origin),
        settings=settings,
        secret_provider=provider,
        secret_providers=providers,
        secret_profile=profile,
        secret_spec=spec_path,
        secret_reason=reason,
    )


def _resolve_spec(spec: str | None, config_file: Path) -> Path | None:
    """Resolve the SecretSpec specification against the file that declares it.

    A relative ``spec`` is resolved against the directory of the configuration
    file that declares it, so the specification moves with its configuration
    instead of with the working directory.
    """
    if not spec:
        return None
    candidate = Path(spec).expanduser()
    if not candidate.is_absolute():
        candidate = config_file.parent / candidate
    return candidate


def _origin(overlay: Overlay, key: str, fallback: Path) -> Path:
    """Return the file that set ``key`` (or a key under it), for error messages."""
    for setting in overlay.settings:
        if setting.key == key or setting.key.startswith(f"{key}."):
            return setting.path
    return fallback


def _log_layer_conflicts(overlay: Overlay) -> None:
    """Report the layers that both set settings, at verbose-log level."""
    contributors: list[Path] = []
    for setting in overlay.settings:
        if not setting.key.startswith(f"{SETTINGS_TABLE}."):
            continue
        if setting.path not in contributors:
            contributors.append(setting.path)
        for overridden in setting.overridden:
            if overridden.path not in contributors:
                contributors.append(overridden.path)
    if len(contributors) > 1:
        logger.debug(
            "The [%s] table is set by several layers, the closest match wins: %s",
            SETTINGS_TABLE,
            " -> ".join(str(path) for path in contributors),
        )


def update_config(
    path: Path,
    *,
    provider_preference: list[str] | None = None,
    settings: dict[str, Any] | None = None,
    secrets: dict[str, Any] | None = None,
) -> None:
    """Update the configuration file, keeping the comments it already has.

    Args:
        path: The configuration file to update.
        provider_preference: The fallback chain to store.
        settings: The parameters to store in the ``[settings]`` table.
        secrets: The values to store in the ``[secrets]`` table.
    """
    document = tomlkit.parse(path.read_text(encoding="utf-8")) if path.exists() else tomlkit.document()

    if provider_preference is not None:
        document[PROVIDER_PREFERENCE_KEY] = list(provider_preference)

    for table_name, values in ((SETTINGS_TABLE, settings), (SECRETS_TABLE, secrets)):
        if not values:
            continue
        table = document.setdefault(table_name, tomlkit.table())
        for key, value in values.items():
            table[key] = value

    _write_atomically(path, tomlkit.dumps(document))


def _write_atomically(path: Path, text: str) -> None:
    """Write a file through a temporary sibling, so readers never see a torn file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f"{path.name}.tmp")
    try:
        temporary.write_text(text, encoding="utf-8")
        os.replace(temporary, path)
    except OSError:
        temporary.unlink(missing_ok=True)
        raise


def _inline_spec(config: UserConfig) -> dict[str, Any]:
    """Return the SecretSpec specification of a configuration, in inline form.

    The inline form lets the provider chain come from the configuration file
    rather than from the specification on disk.
    """
    path = spec_path(config)
    spec: dict[str, Any] = {"project": {"name": CONFIG_DIR_NAME, "revision": "1.0"}, "profiles": {}}

    if path.exists():
        try:
            data = _read_toml(path)
        except ConfigurationError:
            data = {}
        project = data.get("project")
        if isinstance(project, dict) and isinstance(project.get("name"), str):
            spec["project"] = project
        profiles = data.get("profiles")
        if isinstance(profiles, dict):
            for name, profile in profiles.items():
                if isinstance(profile, dict):
                    spec["profiles"][name] = {"secrets": {k: v for k, v in profile.items() if isinstance(v, dict)}}

    spec["defaults"] = {"providers": secret_providers(config)}
    return spec


def secret_providers(config: UserConfig) -> list[str]:
    """Return the SecretSpec provider chain a configuration resolves through."""
    if config.secret_provider:
        return [config.secret_provider]
    if config.secret_providers:
        return list(config.secret_providers)
    return default_secret_providers()


def default_secret_providers() -> list[str]:
    """Return the SecretSpec providers the credentials are read from by default.

    Only the file store is listed: it is the one provider that can both be
    read and written from Python, so ``config set`` works out of the box. The
    environment needs no provider of its own — the settings read the
    environment variables directly, and they win over the stored secrets.
    """
    return [f"{FILE_PROVIDER_PREFIX}{secret_store_path()}"]


def secret_store_path() -> Path:
    """Return the directory the credentials are stored in by default."""
    return config_dir() / SECRET_STORE_DIR_NAME


def _secret_store_path(config: UserConfig, provider: str, name: str) -> Path:
    """Return the path a secret occupies in the file store."""
    raw_root = provider.removeprefix(FILE_PROVIDER_PREFIX).strip()
    root = Path(raw_root).expanduser()
    if not root.is_absolute():
        root = spec_path(config).parent / root
    project = _spec_project(spec_path(config))
    return root / project / config.secret_profile / name


def spec_path(config: UserConfig) -> Path:
    """Return the SecretSpec specification to use for a configuration."""
    return config.secret_spec or bundled_spec_path()


def bundled_spec_path() -> Path:
    """Return the path of the SecretSpec specification shipped with the package."""
    return Path(__file__).parent / BUNDLED_SPEC_NAME


def _spec_project(path: Path) -> str:
    """Return the project name of a SecretSpec specification."""
    if not path.exists():
        return CONFIG_DIR_NAME
    try:
        data = _read_toml(path)
    except ConfigurationError:
        return CONFIG_DIR_NAME
    project = data.get("project")
    if isinstance(project, dict):
        name = project.get("name")
        if isinstance(name, str) and name:
            return name
    return CONFIG_DIR_NAME


def _parse_provider_preference(value: object, path: Path) -> list[str]:
    """Return the validated fallback chain from a raw configuration value."""
    if value is None:
        return []
    if not isinstance(value, list):
        msg = f"'{PROVIDER_PREFERENCE_KEY}' in {path} must be a list of provider names."
        raise ConfigurationError(msg)
    if not value:
        msg = f"'{PROVIDER_PREFERENCE_KEY}' in {path} is empty; it must name at least one provider."
        raise ConfigurationError(msg)

    names: list[str] = []
    for entry in value:
        if not isinstance(entry, str):
            msg = f"'{PROVIDER_PREFERENCE_KEY}' in {path} must contain provider names as strings, got {entry!r}."
            raise ConfigurationError(msg)
        if entry not in PROVIDER_NAMES:
            known = ", ".join(PROVIDER_NAMES)
            msg = f"Unknown provider '{entry}' in {path}. Known providers: {known}."
            raise ConfigurationError(msg)
        if entry in names:
            msg = f"Provider '{entry}' is listed twice in {path}."
            raise ConfigurationError(msg)
        names.append(entry)
    return names


def _read_toml(path: Path) -> dict[str, Any]:
    """Return the parsed content of a TOML file."""
    try:
        with path.open("rb") as handle:
            data = tomllib.load(handle)
    except OSError as exc:
        msg = f"Could not read the configuration file {path}: {exc}"
        raise ConfigurationError(msg) from exc
    except tomllib.TOMLDecodeError as exc:
        msg = f"The configuration file {path} is not valid TOML: {exc}"
        raise ConfigurationError(msg) from exc
    return data


def _read_table(data: Mapping[str, Any], name: str, path: Path) -> dict[str, Any]:
    """Return a table from the parsed configuration, or an empty one."""
    table = data.get(name)
    if table is None:
        return {}
    if not isinstance(table, dict):
        msg = f"'{name}' in {path} must be a table."
        raise ConfigurationError(msg)
    return dict(table)


def _read_string(table: dict[str, Any], name: str, path: Path) -> str | None:
    """Return a string value from a table, or None when it is not set."""
    value = table.get(name)
    if value is None:
        return None
    if not isinstance(value, str):
        msg = f"'{name}' in {path} must be a string."
        raise ConfigurationError(msg)
    return value


def _read_string_list(table: dict[str, Any], name: str, path: Path) -> list[str]:
    """Return a list of strings from a table, or an empty one."""
    value = table.get(name)
    if value is None:
        return []
    if not isinstance(value, list) or not all(isinstance(entry, str) for entry in value):
        msg = f"'{name}' in {path} must be a list of strings."
        raise ConfigurationError(msg)
    return list(value)
