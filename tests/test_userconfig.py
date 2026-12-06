"""Tests for the per-user configuration file and the secret store."""

from __future__ import annotations

import logging
import os
from collections.abc import Callable
from pathlib import Path

import pytest
from conftest import CliResult

from pdf_remote_converter.config import ProviderSettings
from pdf_remote_converter.exceptions import ConfigurationError, ProviderNotConfiguredError
from pdf_remote_converter.router import _credential_hint, select_provider
from pdf_remote_converter.settings import (
    _apply_secrets,
    _coerce_setting,
    _secret_name,
    get_config_value,
    list_config_values,
    load_settings,
    resolve_provider_preference,
    set_config_value,
)
from pdf_remote_converter.userconfig import (
    CONFIG_DIR_NAME,
    DEFAULT_PROVIDER_PREFERENCE,
    SECRET_FIELDS,
    UserConfig,
    _inline_spec,
    _read_toml,
    _secret_store_path,
    _spec_project,
    config_dir,
    config_path,
    declared_secrets,
    load_config,
    load_provider_preference,
    resolve_secrets,
    secret_providers,
    secret_statuses,
    set_secret,
    spec_path,
    update_config,
)


def test_config_path_follows_xdg_config_home(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """The configuration lives under XDG_CONFIG_HOME."""
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))

    assert config_dir() == tmp_path / "pdf-remote-converter"
    assert config_path() == tmp_path / "pdf-remote-converter" / "config.toml"


def test_config_path_defaults_to_home(monkeypatch: pytest.MonkeyPatch) -> None:
    """Without XDG_CONFIG_HOME the configuration lives in ~/.config."""
    monkeypatch.delenv("XDG_CONFIG_HOME", raising=False)

    assert config_dir() == Path.home() / ".config" / "pdf-remote-converter"


def test_load_config_without_file_returns_defaults() -> None:
    """A missing configuration file yields the defaults."""
    config = load_config(Path("/nonexistent/config.toml"))

    assert config.provider_preference == []
    assert config.settings == {}
    assert config.secret_provider is None
    assert config.secret_profile == "default"


def test_load_config_reads_all_sections(tmp_path: Path) -> None:
    """Every section of the configuration file is read."""
    path = _write_config(
        tmp_path / "config.toml",
        'provider_preference = ["zamzar", "cloudconvert"]\n'
        "\n"
        "[settings]\n"
        "poll_timeout_min = 45\n"
        "\n"
        "[secrets]\n"
        'provider = "file:/tmp/secrets"\n'
        'profile = "work"\n',
    )

    config = load_config(path)

    assert config.provider_preference == ["zamzar", "cloudconvert"]
    assert config.settings == {"poll_timeout_min": 45}
    assert config.secret_provider == "file:/tmp/secrets"
    assert config.secret_profile == "work"


def test_load_config_rejects_invalid_toml(tmp_path: Path) -> None:
    """A file that is not valid TOML is an error."""
    path = _write_config(tmp_path / "config.toml", "provider_preference = [unclosed\n")

    with pytest.raises(ConfigurationError, match="not valid TOML"):
        load_config(path)


def test_load_config_rejects_unknown_provider(tmp_path: Path) -> None:
    """An unknown provider in the chain is an error."""
    path = _write_config(tmp_path / "config.toml", 'provider_preference = ["nope"]\n')

    with pytest.raises(ConfigurationError, match="Unknown provider 'nope'"):
        load_config(path)


def test_load_config_rejects_duplicate_provider(tmp_path: Path) -> None:
    """A provider listed twice in the chain is an error."""
    path = _write_config(tmp_path / "config.toml", 'provider_proference = ["zamzar"]\nprovider_preference = ["zamzar", "zamzar"]\n')

    with pytest.raises(ConfigurationError, match="listed twice"):
        load_config(path)


def test_load_config_rejects_empty_chain(tmp_path: Path) -> None:
    """An empty chain is an error."""
    path = _write_config(tmp_path / "config.toml", "provider_preference = []\n")

    with pytest.raises(ConfigurationError, match="is empty"):
        load_config(path)


def test_load_config_rejects_non_string_chain_entry(tmp_path: Path) -> None:
    """A chain entry that is not a string is an error."""
    path = _write_config(tmp_path / "config.toml", "provider_preference = [1]\n")

    with pytest.raises(ConfigurationError, match="as strings"):
        load_config(path)


def test_load_config_rejects_non_list_chain(tmp_path: Path) -> None:
    """A chain that is not a list is an error."""
    path = _write_config(tmp_path / "config.toml", 'provider_preference = "zamzar"\n')

    with pytest.raises(ConfigurationError, match="must be a list"):
        load_config(path)


def test_load_config_rejects_non_table_section(tmp_path: Path) -> None:
    """A section that is not a table is an error."""
    path = _write_config(tmp_path / "config.toml", "settings = 5\n")

    with pytest.raises(ConfigurationError, match="must be a table"):
        load_config(path)


def test_load_config_rejects_provider_and_providers(tmp_path: Path) -> None:
    """Setting both a provider and a provider chain is an error."""
    path = _write_config(
        tmp_path / "config.toml",
        '[secrets]\nprovider = "file:/tmp/s"\nproviders = ["env://"]\n',
    )

    with pytest.raises(ConfigurationError, match="not both"):
        load_config(path)


def test_load_config_rejects_non_string_provider(tmp_path: Path) -> None:
    """A provider that is not a string is an error."""
    path = _write_config(tmp_path / "config.toml", "[secrets]\nprovider = 5\n")

    with pytest.raises(ConfigurationError, match="must be a string"):
        load_config(path)


def test_load_config_rejects_non_string_profile(tmp_path: Path) -> None:
    """A profile that is not a string is an error."""
    path = _write_config(tmp_path / "config.toml", "[secrets]\nprofile = 5\n")

    with pytest.raises(ConfigurationError, match="must be a string"):
        load_config(path)


def test_load_config_rejects_non_string_reason(tmp_path: Path) -> None:
    """A reason that is not a string is an error."""
    path = _write_config(tmp_path / "config.toml", "[secrets]\nreason = 5\n")

    with pytest.raises(ConfigurationError, match="must be a string"):
        load_config(path)


def test_load_config_rejects_non_string_spec(tmp_path: Path) -> None:
    """A specification path that is not a string is an error."""
    path = _write_config(tmp_path / "config.toml", "[secrets]\nspec = 5\n")

    with pytest.raises(ConfigurationError, match="must be a string"):
        load_config(path)


def test_load_config_rejects_non_string_providers(tmp_path: Path) -> None:
    """A provider chain that is not a list of strings is an error."""
    path = _write_config(tmp_path / "config.toml", "[secrets]\nproviders = [5]\n")

    with pytest.raises(ConfigurationError, match="must be a list of strings"):
        load_config(path)


def test_load_provider_preference(tmp_path: Path) -> None:
    """The chain is read from the configuration file."""
    path = _write_config(tmp_path / "config.toml", 'provider_preference = ["adobe"]\n')

    assert load_provider_preference(path) == ["adobe"]


def test_secret_providers_default_to_the_store(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """Without a configured provider the file store is used."""
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    config = UserConfig(path=tmp_path / "config.toml")

    providers = secret_providers(config)

    assert providers[0].startswith("file:")
    assert providers[0].endswith("secrets")


def test_secret_providers_from_configuration(tmp_path: Path) -> None:
    """A configured provider replaces the default chain."""
    config = UserConfig(path=tmp_path / "config.toml", secret_provider="keyring://")

    assert secret_providers(config) == ["keyring://"]


def test_resolve_provider_preference_uses_the_chain(tmp_path: Path) -> None:
    """The chain from the configuration file is the effective one."""
    path = _write_config(tmp_path / "config.toml", 'provider_preference = ["zamzar", "adobe"]\n')

    assert resolve_provider_preference(ProviderSettings(), load_config(path)) == ["zamzar", "adobe"]


def test_resolve_provider_preference_defaults_when_unset(tmp_path: Path) -> None:
    """Without a chain the default one is used."""
    assert resolve_provider_preference(ProviderSettings(), UserConfig(path=tmp_path / "config.toml")) == DEFAULT_PROVIDER_PREFERENCE


def test_resolve_provider_preference_env_moves_the_head(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """An explicitly set default provider moves to the front of the chain."""
    monkeypatch.setenv("PDF_REMOTE_CONVERTER_DEFAULT_PROVIDER", "zamzar")
    path = _write_config(tmp_path / "config.toml", 'provider_preference = ["adobe", "cloudconvert"]\n')

    chain = resolve_provider_preference(ProviderSettings(), load_config(path))

    assert chain[0] == "zamzar"
    assert set(chain) == {"zamzar", "adobe", "cloudconvert"}


def test_resolve_provider_preference_ignores_the_field_default(tmp_path: Path) -> None:
    """The unset default provider does not move to the front of the chain."""
    path = _write_config(tmp_path / "config.toml", 'provider_preference = ["adobe", "cloudconvert"]\n')

    chain = resolve_provider_preference(ProviderSettings(), load_config(path))

    assert chain == ["adobe", "cloudconvert"]


def test_update_config_keeps_comments(tmp_path: Path) -> None:
    """Updating the file keeps the comments it already has."""
    path = _write_config(tmp_path / "config.toml", '# my chain\nprovider_preference = ["zamzar"]\n')

    update_config(path, settings={"poll_timeout_min": 30})

    content = path.read_text(encoding="utf-8")
    assert "# my chain" in content
    assert "poll_timeout_min = 30" in content


def test_update_config_creates_the_file(tmp_path: Path) -> None:
    """Updating a file that does not exist creates it."""
    path = tmp_path / "sub" / "config.toml"

    update_config(path, provider_preference=["zamzar"])

    assert path.exists()
    assert load_config(path).provider_preference == ["zamzar"]


def test_set_and_get_config_value_for_the_chain(tmp_path: Path) -> None:
    """The chain is stored and read back."""
    path = tmp_path / "config.toml"
    config = UserConfig(path=path)

    set_config_value("provider_preference", "zamzar, cloudconvert", config)

    assert load_config(path).provider_preference == ["zamzar", "cloudconvert"]
    assert get_config_value("provider_preference", config) == "zamzar, cloudconvert"


def test_set_config_value_rejects_an_unknown_provider(tmp_path: Path) -> None:
    """An unknown provider in the chain is an error."""
    config = UserConfig(path=tmp_path / "config.toml")

    with pytest.raises(ConfigurationError, match="Unknown provider"):
        set_config_value("provider_preference", "nope", config)


def test_set_and_get_config_value_for_a_setting(tmp_path: Path) -> None:
    """A setting is stored in the file and read back."""
    path = tmp_path / "config.toml"
    config = UserConfig(path=path)

    set_config_value("poll_timeout_min", "45", config)

    assert load_config(path).settings == {"poll_timeout_min": 45}
    assert get_config_value("poll_timeout_min", config) == "45"


def test_set_config_value_rejects_an_invalid_setting(tmp_path: Path) -> None:
    """A value that does not fit the setting is an error."""
    config = UserConfig(path=tmp_path / "config.toml")

    with pytest.raises(ConfigurationError, match="not valid"):
        set_config_value("poll_timeout_min", "soon", config)


def test_set_config_value_rejects_an_unknown_name(tmp_path: Path) -> None:
    """An unknown name is an error."""
    config = UserConfig(path=tmp_path / "config.toml")

    with pytest.raises(ConfigurationError, match="Unknown configuration value"):
        set_config_value("nonsense", "value", config)


def test_get_config_value_rejects_an_unknown_name(tmp_path: Path) -> None:
    """An unknown name is an error."""
    config = UserConfig(path=tmp_path / "config.toml")

    with pytest.raises(ConfigurationError, match="Unknown configuration value"):
        get_config_value("nonsense", config)


def test_list_config_values_covers_everything(tmp_path: Path) -> None:
    """The listing holds the chain, the settings and the secrets."""
    config = UserConfig(path=tmp_path / "config.toml")

    values = list_config_values(config)

    assert "provider_preference" in values
    assert "poll_timeout_min" in values
    assert "CLOUDCONVERT_API_KEY" in values


def test_declared_secrets_come_from_the_bundled_spec() -> None:
    """The bundled specification declares the credentials."""
    config = UserConfig(path=Path("/nonexistent/config.toml"))

    declared = declared_secrets(config)

    assert set(declared) == set(SECRET_FIELDS)


def test_spec_path_defaults_to_the_bundled_spec() -> None:
    """The bundled specification is used when none is configured."""
    config = UserConfig(path=Path("/nonexistent/config.toml"))

    assert spec_path(config).name == "secretspec.toml"


def test_set_secret_writes_to_the_file_store(tmp_path: Path) -> None:
    """A secret is written to the file store."""
    config = UserConfig(path=tmp_path / "config.toml", secret_provider=f"file:{tmp_path / 'store'}")

    target = set_secret("CLOUDCONVERT_API_KEY", "the-key", config)

    assert target.read_text(encoding="utf-8") == "the-key"


@pytest.mark.skipif(os.name == "nt", reason="Windows has no POSIX permission bits")
def test_set_secret_is_readable_by_its_owner_only(tmp_path: Path) -> None:
    """The stored secret is not readable by anyone else."""
    config = UserConfig(path=tmp_path / "config.toml", secret_provider=f"file:{tmp_path / 'store'}")

    target = set_secret("CLOUDCONVERT_API_KEY", "the-key", config)

    assert target.stat().st_mode & 0o777 == 0o600


def test_set_secret_rejects_an_unknown_secret(tmp_path: Path) -> None:
    """A secret that is not declared is an error."""
    config = UserConfig(path=tmp_path / "config.toml", secret_provider=f"file:{tmp_path / 'store'}")

    with pytest.raises(ConfigurationError, match="Unknown secret"):
        set_secret("NOT_A_SECRET", "value", config)


def test_set_secret_rejects_a_provider_that_cannot_be_written(tmp_path: Path) -> None:
    """Only a file provider can be written from Python."""
    config = UserConfig(path=tmp_path / "config.toml", secret_provider="keyring://")

    with pytest.raises(ConfigurationError, match="cannot be written from Python"):
        set_secret("CLOUDCONVERT_API_KEY", "value", config)


def test_set_secret_rejects_a_chain_of_providers(tmp_path: Path) -> None:
    """A chain of providers cannot be written to either."""
    config = UserConfig(path=tmp_path / "config.toml", secret_providers=["file:/tmp/store", "env://"])

    with pytest.raises(ConfigurationError, match="cannot be written from Python"):
        set_secret("CLOUDCONVERT_API_KEY", "value", config)


def test_resolve_secrets_reads_the_file_store(tmp_path: Path) -> None:
    """A stored secret is resolved."""
    config = UserConfig(path=tmp_path / "config.toml", secret_provider=f"file:{tmp_path / 'store'}")
    set_secret("CLOUDCONVERT_API_KEY", "stored-key", config)

    resolved = resolve_secrets(config)

    assert resolved["CLOUDCONVERT_API_KEY"] == "stored-key"


def test_resolve_secrets_survives_a_broken_provider(tmp_path: Path) -> None:
    """A provider that fails yields no secrets instead of raising."""
    config = UserConfig(path=tmp_path / "config.toml", secret_provider="nonexistent://")

    assert resolve_secrets(config) == {}


def test_secret_statuses_report_the_missing_secrets(tmp_path: Path) -> None:
    """The status of every declared secret is reported."""
    config = UserConfig(path=tmp_path / "config.toml", secret_provider=f"file:{tmp_path / 'store'}")

    statuses = secret_statuses(config)

    assert {status.name for status in statuses} == set(SECRET_FIELDS)
    assert all(status.status.startswith("missing") for status in statuses)


def test_secret_statuses_survive_a_broken_provider(tmp_path: Path) -> None:
    """A provider that fails yields no statuses instead of raising."""
    config = UserConfig(path=tmp_path / "config.toml", secret_provider="nonexistent://")

    assert secret_statuses(config) == []


def test_load_settings_reads_the_config_file(tmp_path: Path) -> None:
    """A setting from the configuration file reaches the settings."""
    path = _write_config(tmp_path / "config.toml", "[settings]\npoll_timeout_min = 45\n")

    settings = load_settings(load_config(path))

    assert settings.poll_timeout_min == 45


def test_load_settings_reads_the_secret_store(tmp_path: Path) -> None:
    """A stored secret reaches the settings."""
    path = tmp_path / "config.toml"
    config = UserConfig(path=path, secret_provider=f"file:{tmp_path / 'store'}")
    set_secret("CLOUDCONVERT_API_KEY", "stored-key", config)

    settings = load_settings(config)

    assert settings.cloudconvert_api_key == "stored-key"


def test_load_settings_rejects_an_unknown_setting(tmp_path: Path) -> None:
    """A setting that does not exist is an error."""
    path = _write_config(tmp_path / "config.toml", "[settings]\nnonsense = 1\n")

    with pytest.raises(ConfigurationError, match="Unknown setting 'nonsense'"):
        load_settings(load_config(path))


def test_load_settings_rejects_an_invalid_setting(tmp_path: Path) -> None:
    """A value that does not fit the setting is an error."""
    path = _write_config(tmp_path / "config.toml", '[settings]\npoll_timeout_min = "soon"\n')

    with pytest.raises(ConfigurationError, match="not valid"):
        load_settings(load_config(path))


def test_load_settings_rejects_half_the_adobe_credentials(tmp_path: Path) -> None:
    """Only one half of the Adobe credentials is an error."""
    path = _write_config(tmp_path / "config.toml", '[secrets]\nprovider = "file:/tmp/store"\n')

    config = UserConfig(path=path, secret_provider="file:/tmp/store")
    set_secret("ADOBE_CLIENT_ID", "the-id", config)

    with pytest.raises(ConfigurationError, match="both ADOBE_CLIENT_ID"):
        load_settings(config)


def test_credential_hint_for_adobe() -> None:
    """The Adobe hint names both credentials."""
    assert "ADOBE_CLIENT_ID" in _credential_hint("adobe")


def test_credential_hint_for_google_drive() -> None:
    """The Google Drive hint names the credentials path."""
    assert "GOOGLE_DRIVE_CREDENTIALS" in _credential_hint("google_drive")


def test_resolve_provider_preference_with_an_empty_default(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """An empty default provider leaves the chain alone."""
    monkeypatch.setenv("PDF_REMOTE_CONVERTER_DEFAULT_PROVIDER", "")
    path = _write_config(tmp_path / "config.toml", 'provider_preference = ["adobe"]\n')

    chain = resolve_provider_preference(ProviderSettings(), load_config(path))

    assert chain == ["adobe"]


def test_load_settings_skips_a_setting_the_environment_set(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """The environment wins over the configuration file."""
    monkeypatch.setenv("POLL_TIMEOUT_MIN", "30")
    path = _write_config(tmp_path / "config.toml", "[settings]\npoll_timeout_min = 45\n")

    settings = load_settings(load_config(path))

    assert settings.poll_timeout_min == 30


def test_cli_config_path(cli: Callable[..., CliResult], tmp_path: Path) -> None:
    """The path command prints the configuration file path."""
    result = cli("config", "path")

    assert result.exit_code == 0
    assert result.stdout.strip().endswith("config.toml")


def test_cli_config_get(cli: Callable[..., CliResult]) -> None:
    """The get command prints the value."""
    result = cli("config", "get", "provider_preference")

    assert result.exit_code == 0
    assert "cloudconvert" in result.stdout


def test_cli_config_get_reports_an_unset_value(cli: Callable[..., CliResult]) -> None:
    """A value that is not set is an error."""
    result = cli("config", "get", "CLOUDCONVERT_API_KEY")

    assert result.exit_code == 1
    assert "is not set" in result.stderr


def test_cli_config_get_rejects_an_unknown_name(cli: Callable[..., CliResult]) -> None:
    """An unknown name is an error."""
    result = cli("config", "get", "nonsense")

    assert result.exit_code == 1
    assert "Unknown configuration value" in result.stderr


def test_cli_config_set_stores_the_chain(cli: Callable[..., CliResult], tmp_path: Path) -> None:
    """The set command stores the chain in the configuration file."""
    result = cli("config", "set", "provider_preference", "zamzar,cloudconvert")

    assert result.exit_code == 0
    assert "Set provider_preference." in result.stdout
    assert load_config(config_path()).provider_preference == ["zamzar", "cloudconvert"]


def test_cli_config_set_stores_a_secret(cli: Callable[..., CliResult]) -> None:
    """The set command stores a secret in the secret store."""
    result = cli("config", "set", "CLOUDCONVERT_API_KEY", "the-key")

    assert result.exit_code == 0
    assert get_config_value("CLOUDCONVERT_API_KEY") == "the-key"


def test_cli_config_list_masks_a_secret(cli: Callable[..., CliResult]) -> None:
    """The list command never prints the value of a secret."""
    cli("config", "set", "CLOUDCONVERT_API_KEY", "the-key")

    result = cli("config", "list")

    assert result.exit_code == 0
    assert "CLOUDCONVERT_API_KEY = (set)" in result.stdout
    assert "the-key" not in result.stdout


def test_cli_config_set_prompts_for_a_missing_value(cli: Callable[..., CliResult], monkeypatch: pytest.MonkeyPatch) -> None:
    """Without a value the command reads it from the prompt."""
    monkeypatch.setattr("pdf_remote_converter.cli.commands.getpass", lambda _: "45")

    result = cli("config", "set", "poll_timeout_min")

    assert result.exit_code == 0
    assert get_config_value("poll_timeout_min") == "45"


def test_cli_config_set_rejects_an_unknown_name(cli: Callable[..., CliResult]) -> None:
    """An unknown name is an error."""
    result = cli("config", "set", "nonsense", "value")

    assert result.exit_code == 1
    assert "Unknown configuration value" in result.stderr


def test_cli_config_list(cli: Callable[..., CliResult]) -> None:
    """The list command prints every value."""
    result = cli("config", "list")

    assert result.exit_code == 0
    assert "provider_preference" in result.stdout
    assert "CLOUDCONVERT_API_KEY" in result.stdout


def test_declared_secrets_with_a_missing_spec(tmp_path: Path) -> None:
    """A specification that does not exist declares no secrets."""
    config = UserConfig(path=tmp_path / "config.toml", secret_spec=tmp_path / "missing.toml")

    assert declared_secrets(config) == {}


def test_declared_secrets_with_an_unreadable_spec(tmp_path: Path) -> None:
    """A specification that cannot be read declares no secrets."""
    spec = _write_config(tmp_path / "secretspec.toml", "not = [valid\n")
    config = UserConfig(path=tmp_path / "config.toml", secret_spec=spec)

    assert declared_secrets(config) == {}


def test_declared_secrets_fall_back_to_the_default_profile(tmp_path: Path) -> None:
    """A profile that does not exist falls back to the default one."""
    spec = _write_config(
        tmp_path / "secretspec.toml",
        '[profiles.default]\nSOME_SECRET = { description = "A secret", required = false }\n',
    )
    config = UserConfig(path=tmp_path / "config.toml", secret_spec=spec, secret_profile="work")

    assert "SOME_SECRET" in declared_secrets(config)


def test_inline_spec_survives_an_unreadable_spec(tmp_path: Path) -> None:
    """An unreadable specification still yields a usable inline spec."""
    spec = _write_config(tmp_path / "secretspec.toml", "not = [valid\n")
    config = UserConfig(path=tmp_path / "config.toml", secret_spec=spec)

    inline = _inline_spec(config)

    assert inline["project"]["name"] == "pdf-remote-converter"
    assert inline["defaults"]["providers"] == secret_providers(config)


def test_spec_project_falls_back_to_the_default(tmp_path: Path) -> None:
    """A specification without a project name uses the default one."""
    spec = _write_config(tmp_path / "secretspec.toml", "[profiles.default]\n")

    assert _spec_project(spec) == "pdf-remote-converter"


def test_spec_project_of_a_missing_spec(tmp_path: Path) -> None:
    """A specification that does not exist uses the default project name."""
    assert _spec_project(tmp_path / "missing.toml") == "pdf-remote-converter"


def test_secret_store_path_with_a_relative_root(tmp_path: Path) -> None:
    """A relative store root resolves against the specification directory."""
    spec = _write_config(tmp_path / "secretspec.toml", '[project]\nname = "demo"\n')
    config = UserConfig(path=tmp_path / "config.toml", secret_spec=spec)

    target = _secret_store_path(config, "file:./store", "SOME_SECRET")

    assert target == tmp_path / "store" / "demo" / "default" / "SOME_SECRET"


def test_setting_a_path_value(tmp_path: Path) -> None:
    """A path setting is stored as a path."""
    config = UserConfig(path=tmp_path / "config.toml")

    set_config_value("cache_dir", "~/cache", config)

    assert load_config(config.path).settings["cache_dir"] == str(Path.home() / "cache")


def test_secret_name_by_field_name() -> None:
    """The settings field of a secret refers to the same secret."""
    assert _secret_name("cloudconvert_api_key") == "CLOUDCONVERT_API_KEY"
    assert _secret_name("CLOUDCONVERT_API_KEY") == "CLOUDCONVERT_API_KEY"
    assert _secret_name("nonsense") is None


def test_get_config_value_by_field_name(tmp_path: Path) -> None:
    """A secret can be looked up by the settings field it fills."""
    config = UserConfig(path=tmp_path / "config.toml", secret_provider=f"file:{tmp_path / 'store'}")
    set_secret("CLOUDCONVERT_API_KEY", "the-key", config)

    assert get_config_value("cloudconvert_api_key", config) == "the-key"


def test_set_config_value_by_field_name(tmp_path: Path) -> None:
    """A secret can be stored by the settings field it fills."""
    config = UserConfig(path=tmp_path / "config.toml", secret_provider=f"file:{tmp_path / 'store'}")

    set_config_value("cloudconvert_api_key", "the-key", config)

    assert get_config_value("CLOUDCONVERT_API_KEY", config) == "the-key"


def test_int_setting_is_coerced(tmp_path: Path) -> None:
    """An integer setting is stored as a number."""
    assert _coerce_setting("poll_timeout_min", "45") == 45


def test_config_list_reports_a_failure(cli: Callable[..., CliResult], monkeypatch: pytest.MonkeyPatch) -> None:
    """A failure while listing is an error."""
    monkeypatch.setattr(
        "pdf_remote_converter.cli.commands.list_config_values",
        lambda: (_ for _ in ()).throw(ConfigurationError("broken")),
    )

    result = cli("config", "list")

    assert result.exit_code == 1
    assert "broken" in result.stderr


def test_a_secret_that_fills_no_field_is_ignored(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """A secret that no setting uses is ignored."""
    spec = _write_config(
        tmp_path / "secretspec.toml",
        '[profiles.default]\nSOME_OTHER_SECRET = { description = "Unrelated", required = false }\n',
    )
    config = UserConfig(path=tmp_path / "config.toml", secret_spec=spec, secret_provider=f"file:{tmp_path / 'store'}")
    set_secret("SOME_OTHER_SECRET", "the-value", config)
    settings = ProviderSettings()

    _apply_secrets(settings, config, set())

    assert settings.cloudconvert_api_key is None


def test_router_credential_hint_for_a_key_provider() -> None:
    """The hint of a key-based provider names its variable."""
    assert _credential_hint("zamzar") == "Set ZAMZAR_API_KEY."


def test_select_provider_reports_the_credentials_of_google_drive() -> None:
    """A Google Drive provider without credentials names the variable."""
    settings = ProviderSettings(google_drive_credentials=None)

    with pytest.raises(ProviderNotConfiguredError, match="GOOGLE_DRIVE_CREDENTIALS"):
        select_provider("google_drive", settings)


def test_declared_secrets_without_profiles(tmp_path: Path) -> None:
    """A specification without profiles declares no secrets."""
    spec = _write_config(tmp_path / "secretspec.toml", '[project]\nname = "demo"\n')
    config = UserConfig(path=tmp_path / "config.toml", secret_spec=spec)

    assert declared_secrets(config) == {}


def test_declared_secrets_without_the_default_profile(tmp_path: Path) -> None:
    """A specification without the default profile declares no secrets."""
    spec = _write_config(tmp_path / "secretspec.toml", '[profiles.other]\nA = { description = "x" }\n')
    config = UserConfig(path=tmp_path / "config.toml", secret_spec=spec)

    assert declared_secrets(config) == {}


def test_coerce_setting_of_a_string_setting() -> None:
    """A string setting is stored as it was given."""
    assert _coerce_setting("default_provider", "zamzar") == "zamzar"


def test_spec_project_of_a_spec_without_a_project(tmp_path: Path) -> None:
    """A specification without a project table uses the default name."""
    spec = _write_config(tmp_path / "secretspec.toml", "[profiles.default]\n")

    assert _spec_project(spec) == "pdf-remote-converter"


def test_read_toml_reports_an_unreadable_file(tmp_path: Path) -> None:
    """A file that cannot be read is an error."""
    with pytest.raises(ConfigurationError, match="Could not read"):
        _read_toml(tmp_path / "missing.toml")


def test_spec_project_of_an_unreadable_spec(tmp_path: Path) -> None:
    """A specification that cannot be read uses the default project name."""
    spec = _write_config(tmp_path / "secretspec.toml", "not = [valid\n")

    assert _spec_project(spec) == "pdf-remote-converter"


def test_load_config_layered_merges_the_layers(project_layer: Path) -> None:
    """Project layers and the user file are merged, the closest match wins."""
    _write_config(
        project_layer / f"{CONFIG_DIR_NAME}.toml",
        'provider_preference = ["zamzar"]\n\n[settings]\npoll_timeout_min = 45\n',
    )
    _write_config(config_path(), '[settings]\npoll_timeout_min = 30\nonly_user = "keep"\n')

    config = load_config()

    assert config.path == config_path()
    assert config.provider_preference == ["zamzar"]
    assert config.settings == {"poll_timeout_min": 45, "only_user": "keep"}


def test_load_config_layered_prefers_the_local_variant(project_layer: Path) -> None:
    """The .local variant of a project file wins over the shared files."""
    _write_config(project_layer / f"{CONFIG_DIR_NAME}.local.toml", '[settings]\nshared = "local"\n')
    _write_config(project_layer / f"{CONFIG_DIR_NAME}.toml", '[settings]\nshared = "root"\n')

    assert load_config().settings == {"shared": "local"}


def test_load_config_layered_reads_secrets_from_the_user_file_only(project_layer: Path) -> None:
    """The secret-store wiring of a project layer is ignored."""
    _write_config(project_layer / f"{CONFIG_DIR_NAME}.toml", '[secrets]\nprovider = "file:/project-store"\n')
    _write_config(config_path(), '[secrets]\nprofile = "work"\n')

    config = load_config()

    assert config.secret_provider is None
    assert config.secret_profile == "work"


def test_load_config_layered_resolves_the_spec_against_the_user_file(project_layer: Path) -> None:
    """A relative specification moves with the user configuration."""
    _write_config(config_path(), '[secrets]\nspec = "my-spec.toml"\n')

    assert load_config().secret_spec == config_path().parent / "my-spec.toml"


def test_load_config_layered_without_files(project_layer: Path) -> None:
    """Without any configuration file the defaults are used."""
    config = load_config()

    assert config.path == config_path()
    assert config.provider_preference == []
    assert config.settings == {}
    assert config.secret_profile == "default"


def test_load_config_layered_reports_an_invalid_layer(project_layer: Path) -> None:
    """A project layer that is not valid TOML is an error."""
    _write_config(project_layer / f"{CONFIG_DIR_NAME}.toml", "provider_preference = [unclosed\n")

    with pytest.raises(ConfigurationError, match="TOML"):
        load_config()


def test_load_config_layered_rejects_an_unknown_provider(project_layer: Path) -> None:
    """An unknown provider in any layer is an error."""
    _write_config(project_layer / f"{CONFIG_DIR_NAME}.toml", 'provider_preference = ["nope"]\n')

    with pytest.raises(ConfigurationError, match="Unknown provider 'nope'"):
        load_config()


def test_load_config_layered_reports_the_origin_of_a_bad_table(project_layer: Path) -> None:
    """A section that is not a table is an error naming its layer."""
    _write_config(project_layer / f"{CONFIG_DIR_NAME}.toml", "settings = 5\n")

    with pytest.raises(ConfigurationError, match="must be a table"):
        load_config()


def test_load_config_layered_reports_layer_conflicts(project_layer: Path, caplog: pytest.LogCaptureFixture) -> None:
    """Layers that both set settings are reported at verbose-log level."""
    _write_config(project_layer / f"{CONFIG_DIR_NAME}.toml", "[settings]\npoll_timeout_min = 45\n")
    _write_config(config_path(), "[settings]\npoll_timeout_min = 30\n")

    with caplog.at_level(logging.DEBUG, logger="pdf_remote_converter.userconfig"):
        load_config()

    assert "set by several layers" in caplog.text


def test_load_config_single_resolves_the_spec_against_the_file(tmp_path: Path) -> None:
    """A relative specification moves with the file that declares it."""
    path = _write_config(tmp_path / "configs" / "config.toml", '[secrets]\nspec = "my-spec.toml"\n')

    assert load_config(path).secret_spec == path.parent / "my-spec.toml"


def test_load_settings_reads_the_layered_config(project_layer: Path) -> None:
    """A setting from a project layer reaches the settings."""
    _write_config(project_layer / f"{CONFIG_DIR_NAME}.toml", "[settings]\npoll_timeout_min = 45\n")

    assert load_settings(load_config()).poll_timeout_min == 45


def test_update_config_leaves_no_temporary_file(tmp_path: Path) -> None:
    """The atomic write does not leave a temporary sibling behind."""
    path = _write_config(tmp_path / "config.toml", 'provider_preference = ["zamzar"]\n')

    update_config(path, settings={"poll_timeout_min": 30})

    assert load_config(path).settings == {"poll_timeout_min": 30}
    assert not (tmp_path / "config.toml.tmp").exists()


def test_update_config_cleans_up_a_failed_write(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """A failed atomic write removes its temporary sibling and reports the error."""
    path = _write_config(tmp_path / "config.toml", 'provider_preference = ["zamzar"]\n')

    def broken_replace(source: Path, target: Path) -> None:
        raise OSError("disk full")

    monkeypatch.setattr("pdf_remote_converter.userconfig.os.replace", broken_replace)

    with pytest.raises(OSError, match="disk full"):
        update_config(path, settings={"poll_timeout_min": 30})

    assert not (tmp_path / "config.toml.tmp").exists()


def test_cli_config_path_lists_the_layers(cli: Callable[..., CliResult], project_layer: Path) -> None:
    """The path command names every layer that exists."""
    _write_config(project_layer / f"{CONFIG_DIR_NAME}.toml", "[settings]\nfrom_project = 42\n")
    _write_config(config_path(), "[settings]\nfrom_user = 1\n")

    result = cli("config", "path")

    assert result.exit_code == 0
    assert "project: " in result.stdout
    assert "user: " in result.stdout


def test_cli_config_set_writes_the_user_layer(cli: Callable[..., CliResult], project_layer: Path) -> None:
    """The set command stores values in the user file, not in a project layer."""
    project_file = _write_config(project_layer / f"{CONFIG_DIR_NAME}.toml", '[settings]\nshared = "project"\n')

    result = cli("config", "set", "poll_timeout_min", "45")

    assert result.exit_code == 0
    assert load_config(config_path()).settings["poll_timeout_min"] == 45
    assert "poll_timeout_min" not in project_file.read_text(encoding="utf-8")


@pytest.fixture
def project_layer(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Path:
    """Run from an isolated project directory for layered reads."""
    monkeypatch.chdir(tmp_path)
    return tmp_path


def _write_config(path: Path, content: str) -> Path:
    """Write a configuration file and return its path."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    return path
