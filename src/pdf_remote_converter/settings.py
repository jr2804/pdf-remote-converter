"""Settings resolution across the environment, the config file and the secrets.

This module bridges the two halves of the configuration: the environment
variables and the settings model on one side, the per-user configuration file
and the secret store on the other.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from pydantic import TypeAdapter

from pdf_remote_converter.config import ProviderSettings
from pdf_remote_converter.exceptions import ConfigurationError
from pdf_remote_converter.userconfig import (
    DEFAULT_PROVIDER_PREFERENCE,
    PROVIDER_PREFERENCE_KEY,
    SECRET_FIELDS,
    UserConfig,
    _parse_provider_preference,
    declared_secrets,
    load_config,
    resolve_secrets,
    set_secret,
    update_config,
)


def get_config_value(name: str, config: UserConfig | None = None) -> str | None:
    """Return the value a configuration name effectively has.

    Three kinds of name are understood: the provider preference chain, the
    settings of the application, and the names of the declared secrets. Every
    one of them resolves the same way the application resolves it, so the
    value shown is the value in use.

    Args:
        name: The name to look up.
        config: The user configuration. It is read from the default location
            when omitted.

    Returns:
        The value, or None when the name is not set.

    Raises:
        ConfigurationError: When the name is not a known one.
    """
    resolved_config = _reload(config)

    if name == PROVIDER_PREFERENCE_KEY:
        chain = resolved_config.provider_preference or list(DEFAULT_PROVIDER_PREFERENCE)
        return ", ".join(chain)

    if name in _setting_names():
        return _effective_settings(resolved_config).get(name)

    secret = _secret_name(name)
    if secret is not None and secret in declared_secrets(resolved_config):
        return _effective_secrets(resolved_config).get(secret) or None

    msg = f"Unknown configuration value '{name}'. {_known_names(resolved_config)}"
    raise ConfigurationError(msg)


def set_config_value(name: str, value: str, config: UserConfig | None = None) -> None:
    """Store a configuration value.

    The provider preference chain and the settings of the application are
    written to the configuration file. The declared secrets are written to the
    SecretSpec store.

    Args:
        name: The name to store.
        value: The value to store.
        config: The user configuration. It is read from the default location
            when omitted.

    Raises:
        ConfigurationError: When the name is not a known one, or the value is
            not valid for it.
    """
    resolved_config = config or load_config()

    if name == PROVIDER_PREFERENCE_KEY:
        chain = _parse_provider_preference(_split_chain(value), resolved_config.path)
        update_config(resolved_config.path, provider_preference=chain)
        return

    if name in _setting_names():
        _validate_setting_value(name, value)
        update_config(resolved_config.path, settings={name: _coerce_setting(name, value)})
        return

    secret = _secret_name(name)
    if secret is not None and secret in declared_secrets(resolved_config):
        set_secret(secret, value, resolved_config)
        return

    msg = f"Unknown configuration value '{name}'. {_known_names(resolved_config)}"
    raise ConfigurationError(msg)


def list_config_values(config: UserConfig | None = None) -> dict[str, str | None]:
    """Return every configuration value and the status of every secret.

    Args:
        config: The user configuration. It is read from the default location
            when omitted.

    Returns:
        The values by name. A secret that could not be resolved maps to None.
    """
    resolved_config = _reload(config)
    values: dict[str, str | None] = {}

    chain = resolved_config.provider_preference or list(DEFAULT_PROVIDER_PREFERENCE)
    values[PROVIDER_PREFERENCE_KEY] = ", ".join(chain)

    settings = _effective_settings(resolved_config)
    for name in _setting_names():
        values[name] = settings.get(name)

    secrets = _effective_secrets(resolved_config)
    for name in declared_secrets(resolved_config):
        values[name] = secrets.get(name) or None

    return values


def _reload(config: UserConfig | None) -> UserConfig:
    """Return the configuration, read from disk again.

    A configuration that was read before a change was written would otherwise
    report the values from before the change. A configuration whose file is
    not on disk is used as it is, so an injected configuration keeps its
    wiring.
    """
    if config is None:
        return load_config()
    if not config.path.exists():
        return config
    return load_config()


def _known_names(config: UserConfig) -> str:
    """Return the names that can be looked up, for an error message."""
    names = [PROVIDER_PREFERENCE_KEY, *_setting_names(), *sorted(declared_secrets(config))]
    return f"Known names: {', '.join(names)}."


def _secret_name(name: str) -> str | None:
    """Return the secret a name refers to, or None when it is not a secret.

    Both the declared name (``CLOUDCONVERT_API_KEY``) and the settings field
    it fills (``cloudconvert_api_key``) refer to the same secret.
    """
    if name in SECRET_FIELDS:
        return name
    for secret, field in SECRET_FIELDS.items():
        if field == name:
            return secret
    return None


def _effective_settings(config: UserConfig) -> dict[str, str | None]:
    """Return the value every stored setting effectively has."""
    settings = load_settings(config)
    effective: dict[str, str | None] = {}
    for name in _setting_names():
        value = getattr(settings, name, None)
        effective[name] = None if value is None else str(value)
    return effective


def _setting_names() -> tuple[str, ...]:
    """Return the names of the settings that can be stored in the config file.

    The credential fields are not among them: a credential belongs in the
    secret store, not in a configuration file in plain text.
    """
    credentials = set(SECRET_FIELDS.values())
    return tuple(sorted(name for name in ProviderSettings.model_fields if name not in credentials))


def _effective_secrets(config: UserConfig) -> dict[str, str]:
    """Return the value every secret effectively has.

    An environment variable wins over the stored secret, the same way it wins
    over the configuration file when the application runs.
    """
    resolved = resolve_secrets(config)
    settings = load_settings(config)

    effective: dict[str, str] = {}
    for name in declared_secrets(config):
        field = SECRET_FIELDS.get(name)
        value = getattr(settings, field, None) if field else None
        effective[name] = str(value) if value is not None else (resolved.get(name) or "")
    return effective


def _split_chain(value: str) -> list[str]:
    """Return the provider names of a comma-separated chain."""
    return [name.strip() for name in value.split(",") if name.strip()]


def _validate_setting_value(name: str, value: str) -> None:
    """Raise when a value does not fit the setting it is stored in."""
    ProviderSettings.model_fields[name]
    try:
        TypeAdapter(_annotation(name)).validate_python(_coerce_setting(name, value))
    except Exception as exc:
        msg = f"The value of '{name}' is not valid: {exc}"
        raise ConfigurationError(msg) from exc


def _coerce_setting(name: str, value: str) -> Any:
    """Return the value in the form the configuration file can hold.

    TOML has no path type, so a path is stored as the string it was given.
    The settings turn it back into a path when they read it.
    """
    annotation = ProviderSettings.model_fields[name].annotation
    if annotation is Path or (isinstance(annotation, type) and issubclass(annotation, Path)):
        return str(Path(value).expanduser())
    if annotation is int:
        return int(value)
    return value


def load_settings(config: UserConfig | None = None) -> ProviderSettings:
    """Return the settings from the environment, the config file and the secrets.

    The environment wins over the configuration file, and the configuration file
    wins over the stored secrets. The secrets fill in only what the other two
    did not provide.

    Args:
        config: The user configuration. It is read from the default location
            when omitted.

    Returns:
        The effective settings.

    Raises:
        ConfigurationError: When the configuration file holds an unknown
            setting, or only one half of the Adobe credentials.
    """
    resolved_config = config or load_config()
    settings = ProviderSettings()
    from_environment = set(settings.model_fields_set)

    from_file = _apply_settings(settings, resolved_config.settings, from_environment)
    _apply_secrets(settings, resolved_config, from_environment | from_file)

    if bool(settings.adobe_client_id) != bool(settings.adobe_client_secret):
        msg = "Adobe needs both ADOBE_CLIENT_ID and ADOBE_CLIENT_SECRET."
        raise ConfigurationError(msg)

    return settings


def resolve_provider_preference(
    settings: ProviderSettings | None = None,
    config: UserConfig | None = None,
) -> list[str]:
    """Return the effective fallback chain of providers.

    The chain comes from the user configuration file. When
    ``PDF_REMOTE_CONVERTER_DEFAULT_PROVIDER`` is set explicitly, that provider
    is moved to the front of the chain, because the environment overrides the
    file.

    Args:
        settings: The provider settings. They are read from the environment
            when omitted.
        config: The user configuration. It is read from the default location
            when omitted.

    Returns:
        The provider names in the order they should be tried.
    """
    resolved_settings = settings or ProviderSettings()
    chain = (config or load_config()).provider_preference or list(DEFAULT_PROVIDER_PREFERENCE)

    if "default_provider" not in resolved_settings.model_fields_set:
        return chain

    preferred = resolved_settings.default_provider
    if not preferred:
        return chain
    return [preferred, *(name for name in chain if name != preferred)]


def _apply_settings(settings: ProviderSettings, values: dict[str, Any], skip: set[str]) -> set[str]:
    """Apply the parameters of the configuration file to the settings.

    Returns:
        The names of the fields that were set.
    """
    applied: set[str] = set()
    for name, value in values.items():
        if name not in ProviderSettings.model_fields:
            known = ", ".join(sorted(ProviderSettings.model_fields))
            msg = f"Unknown setting '{name}' in the configuration file. Known settings: {known}."
            raise ConfigurationError(msg)
        if name in skip:
            continue
        settings.__dict__[name] = _validate_setting(name, value)
        applied.add(name)
    return applied


def _apply_secrets(settings: ProviderSettings, config: UserConfig, skip: set[str]) -> None:
    """Apply the stored secrets to the settings that are still empty."""
    for name, value in resolve_secrets(config).items():
        field_name = SECRET_FIELDS.get(name)
        if field_name is None or field_name in skip:
            continue
        settings.__dict__[field_name] = _validate_setting(field_name, value)


def _validate_setting(name: str, value: Any) -> Any:
    """Return the value converted to the type of the settings field."""
    try:
        return TypeAdapter(_annotation(name)).validate_python(value)
    except Exception as exc:
        msg = f"The value of '{name}' is not valid: {exc}"
        raise ConfigurationError(msg) from exc


def _annotation(name: str) -> Any:
    """Return the type annotation of a settings field."""
    return ProviderSettings.model_fields[name].annotation
