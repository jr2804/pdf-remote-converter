"""Tests for configuration validation."""

from __future__ import annotations

from pathlib import Path

import pytest
from pydantic import ValidationError

from pdf_remote_converter.config import ProviderSettings


def test_adobe_requires_both_credentials() -> None:
    """Test Adobe credentials validation - both required."""
    with pytest.raises(ValidationError, match="Adobe requires both"):
        ProviderSettings(adobe_client_id="id", adobe_client_secret=None)


def test_adobe_secret_without_id_fails() -> None:
    """Test Adobe secret without ID fails validation."""
    with pytest.raises(ValidationError, match="Adobe requires both"):
        ProviderSettings(adobe_client_id=None, adobe_client_secret="secret")  # noqa: S106


def test_adobe_credentials_valid_when_both_present() -> None:
    """Test Adobe credentials are valid when both are configured."""
    settings = ProviderSettings(
        adobe_client_id="test-id",
        adobe_client_secret="test-secret",  # noqa: S106
    )
    creds = settings.get_adobe_credentials()
    assert creds == ("test-id", "test-secret")


def test_config_with_cloudconvert_key() -> None:
    """Test configuration with CloudConvert API key."""
    settings = ProviderSettings(cloudconvert_api_key="cc-key")
    assert settings.get_api_key("cloudconvert") == "cc-key"


def test_config_with_zamzar_key() -> None:
    """Test configuration with Zamzar API key."""
    settings = ProviderSettings(zamzar_api_key="zm-key")
    assert settings.get_api_key("zamzar") == "zm-key"


def test_config_fallback_api_key(monkeypatch: pytest.MonkeyPatch) -> None:
    """Test fallback to generic API key when provider-specific not set."""
    monkeypatch.setenv("PDF_REMOTE_CONVERTER_API_KEY", "generic-key")
    settings = ProviderSettings()
    assert settings.get_api_key("cloudconvert") == "generic-key"
    assert settings.get_api_key("zamzar") == "generic-key"


def test_config_provider_specific_overrides_fallback() -> None:
    """Test provider-specific key overrides generic fallback."""
    settings = ProviderSettings(
        cloudconvert_api_key="cc-key",
        api_key="generic-key",
    )
    assert settings.get_api_key("cloudconvert") == "cc-key"


def test_config_cache_dir_default() -> None:
    """Test cache directory has sensible default."""
    settings = ProviderSettings()
    assert ".cache" in str(settings.cache_dir)
    assert "pdf-remote-converter" in str(settings.cache_dir)


def test_config_cache_dir_custom(monkeypatch: pytest.MonkeyPatch) -> None:
    """Test custom cache directory path."""
    monkeypatch.setenv("PDF_REMOTE_CONVERTER_CACHE_DIR", "/tmp/test-cache")  # noqa: S108
    settings = ProviderSettings()
    # Compare using resolve() to handle path normalization across platforms
    assert str(settings.cache_dir).replace("\\", "/").endswith("tmp/test-cache")


def test_config_default_provider() -> None:
    """Test default provider is cloudconvert."""
    settings = ProviderSettings()
    assert settings.default_provider == "cloudconvert"


def test_config_accepts_field_names_as_keyword_arguments(tmp_path: Path) -> None:
    """Test aliased fields keep their value when passed by field name."""
    settings = ProviderSettings(
        api_key="generic-key",  # noqa: S106
        cache_dir=tmp_path,
        default_provider="adobe",
        poll_timeout_min=30,
        poll_timeout_max=120,
    )

    assert settings.api_key == "generic-key"
    assert settings.cache_dir == tmp_path
    assert settings.default_provider == "adobe"
    assert settings.poll_timeout_min == 30
    assert settings.poll_timeout_max == 120


def test_config_poll_timeout_defaults() -> None:
    """Test poll timeout range defaults."""
    settings = ProviderSettings()
    assert settings.poll_timeout_min == 60
    assert settings.poll_timeout_max == 600


def test_config_poll_timeout_min_from_env(monkeypatch: pytest.MonkeyPatch) -> None:
    """Test poll_timeout_min loaded from environment variable."""
    monkeypatch.setenv("PDF_REMOTE_CONVERTER_POLL_TIMEOUT_MIN", "30")
    settings = ProviderSettings()
    assert settings.poll_timeout_min == 30


def test_config_poll_timeout_max_from_env(monkeypatch: pytest.MonkeyPatch) -> None:
    """Test poll_timeout_max loaded from environment variable."""
    monkeypatch.setenv("PDF_REMOTE_CONVERTER_POLL_TIMEOUT_MAX", "900")
    settings = ProviderSettings()
    assert settings.poll_timeout_max == 900


def test_config_get_api_key_none_for_multi_credential_providers() -> None:
    """Test providers with dedicated credentials have no single API key."""
    settings = ProviderSettings(
        adobe_client_id="test-id",
        adobe_client_secret="test-secret",  # noqa: S106
        api_key="generic-key",
    )

    assert settings.get_api_key("adobe") is None
    assert settings.get_api_key("google_drive") is None
