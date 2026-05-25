---
title: High-Level API
---

# High-Level API

## `Converter`

The `Converter` class is the main entry point for document conversion.

### `Converter.convert`

```python
from pdf_remote_converter.converter import Converter

def convert(
    input_path: Path,
    output_path: Path,
    provider: str | None = None,
    no_cache: bool = False,
) -> ConversionResult:
    """
    Convert a document to PDF.

    Args:
        input_path: Path to the input file.
        output_path: Path to the output PDF file.
        provider: Optional provider name (e.g., "cloudconvert").
        no_cache: Disable HTTP caching.

    Returns:
        ConversionResult: Result of the conversion.

    Raises:
        FileNotFoundError: If `input_path` does not exist.
        AllProvidersFailedError: If all providers fail.
    """
```

### `Converter.__init__`

```python
from pdf_remote_converter.config import Config

def __init__(self, config: Config | None = None):
    """
    Initialize the Converter.

    Args:
        config: Optional `Config` instance. If not provided, defaults are loaded from environment variables.
    """
```

## `Config`

Pydantic settings for environment variables.

```python
from pydantic import BaseSettings, Field


class Config(BaseSettings):
    cloudconvert_api_key: str | None = Field(None, env="CLOUDCONVERT_API_KEY")
    adobe_client_id: str | None = Field(None, env="ADOBE_CLIENT_ID")
    adobe_client_secret: str | None = Field(None, env="ADOBE_CLIENT_SECRET")
    apyhub_api_key: str | None = Field(None, env="APYHUB_API_KEY")
    google_drive_credentials: str | None = Field(None, env="GOOGLE_DRIVE_CREDENTIALS")
    zamzar_api_key: str | None = Field(None, env="ZAMZAR_API_KEY")
    api_key: str | None = Field(None, env="PDF_REMOTE_CONVERTER_API_KEY")
    default_provider: str = Field("cloudconvert", env="PDF_REMOTE_CONVERTER_DEFAULT_PROVIDER")
    cache_dir: str = Field("~/.cache/pdf-remote-converter", env="PDF_REMOTE_CONVERTER_CACHE_DIR")
    poll_timeout_min: int = Field(60, env="PDF_REMOTE_CONVERTER_POLL_TIMEOUT_MIN")
    poll_timeout_max: int = Field(600, env="PDF_REMOTE_CONVERTER_POLL_TIMEOUT_MAX")
```

## Related

- [Provider Protocols](providers.md) - Low-level provider interfaces.
- [Architecture](../developer-guide/architecture.md) - How these components fit together.
- [Configuration](../user-guide/configuration.md) - Environment variable details.
