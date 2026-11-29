"""Configuration settings for PDF Remote Converter."""

from __future__ import annotations

from pathlib import Path

from pydantic import Field, ValidationInfo, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class ProviderSettings(BaseSettings):
    """API credentials and application settings loaded from environment variables."""

    # `populate_by_name` keeps the environment-variable aliases working while
    # still accepting the field names, so `ProviderSettings(api_key=...)` does
    # not silently drop the value.
    model_config = SettingsConfigDict(env_prefix="", case_sensitive=False, extra="ignore", populate_by_name=True)

    cloudconvert_api_key: str | None = None
    adobe_client_id: str | None = None
    adobe_client_secret: str | None = None
    apyhub_api_key: str | None = None
    zamzar_api_key: str | None = None
    google_drive_credentials: Path | None = Field(
        default=None,
        validation_alias="GOOGLE_DRIVE_CREDENTIALS",
        description="Path to Google Drive service account JSON key file",
    )
    libreoffice_url: str | None = Field(
        default=None,
        validation_alias="PDF_REMOTE_CONVERTER_LIBREOFFICE_URL",
        description="Base URL of a self-hosted Gotenberg service (default: http://localhost:3000)",
    )
    api_key: str | None = Field(default=None, validation_alias="PDF_REMOTE_CONVERTER_API_KEY")
    cache_dir: Path = Field(
        default=Path("~/.cache/pdf-remote-converter").expanduser(),
        validation_alias="PDF_REMOTE_CONVERTER_CACHE_DIR",
    )
    default_provider: str = Field(
        default="cloudconvert",
        validation_alias="PDF_REMOTE_CONVERTER_DEFAULT_PROVIDER",
    )
    poll_timeout_min: int = Field(
        default=60,
        validation_alias="PDF_REMOTE_CONVERTER_POLL_TIMEOUT_MIN",
        description="Minimum timeout for adaptive estimation (seconds)",
    )
    poll_timeout_max: int = Field(
        default=600,
        validation_alias="PDF_REMOTE_CONVERTER_POLL_TIMEOUT_MAX",
        description="Maximum timeout for adaptive estimation (seconds)",
    )

    def get_api_key(self, provider: str) -> str | None:
        """Return the provider-specific API key or the generic fallback."""
        normalized = provider.lower()
        if normalized in ("adobe", "google_drive", "libreoffice"):
            return None
        key = getattr(self, f"{normalized}_api_key", None)
        return key or self.api_key

    def get_adobe_credentials(self) -> tuple[str, str] | None:
        """Return Adobe client credentials if both values are configured."""
        if self.adobe_client_id and self.adobe_client_secret:
            return (self.adobe_client_id, self.adobe_client_secret)
        return None

    @field_validator("adobe_client_secret")
    @classmethod
    def adobe_requires_both_credentials(cls, v: str | None, info: ValidationInfo) -> str | None:
        """Validate Adobe requires both client_id and client_secret."""
        client_id = info.data.get("adobe_client_id")
        if client_id and not v:
            msg = "Adobe requires both ADOBE_CLIENT_ID and ADOBE_CLIENT_SECRET"
            raise ValueError(msg)
        if v and not client_id:
            msg = "Adobe requires both ADOBE_CLIENT_ID and ADOBE_CLIENT_SECRET"
            raise ValueError(msg)
        return v
