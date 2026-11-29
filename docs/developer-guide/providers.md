---
title: Adding a New Provider
---

## Adding a New Provider

### Step 1: Implement the `ProviderBackend` Protocol

Create a new file in `src/pdf_remote_converter/providers/` (e.g., `new_provider.py`):

```python
from pathlib import Path
from pdf_remote_converter.providers.base import ProviderBackend
from pdf_remote_converter.providers.models import ConversionResult


class NewProvider(ProviderBackend):
    name = "new_provider"
    supported_formats = {".docx", ".xlsx", ".pptx"}
    monthly_quota = 100
    quota_remaining = 100

    def __init__(self, api_key: str):
        self.api_key = api_key

    def convert(self, input_path: Path, output_path: Path) -> ConversionResult:
        # Implement conversion logic here.
        return ConversionResult(
            provider=self.name,
            success=True,
            file_size=input_path.stat().st_size,
        )

    def is_healthy(self) -> bool:
        # Implement health check logic here.
        return True

    def get_quota(self) -> QuotaInfo:
        # Implement quota reporting here. The base class reports the
        # free-tier limit; override it when the provider exposes usage.
        return super().get_quota()
```

### Step 2: Register the Provider

Add the provider to `src/pdf_remote_converter/providers/__init__.py`:

```python
from .new_provider import NewProvider

__all__ = ["CloudConvertProvider", "AdobeProvider", "ApyHubProvider", "GoogleDriveProvider", "ZamzarProvider", "NewProvider"]
```

### Step 3: Add Configuration

Update `src/pdf_remote_converter/config.py` to include the new provider's API key:

```python
class ProviderSettings(BaseSettings):
    new_provider_api_key: str | None = None
```

### Step 4: Update the Router

Register the provider in `PROVIDERS` in `src/pdf_remote_converter/providers/__init__.py`. The registry sets the
default fallback chain, and the router builds the provider from the settings by itself. If the credential is a
secret, add its name and settings field to `SECRET_FIELDS` in `src/pdf_remote_converter/userconfig.py` and
declare it in `src/pdf_remote_converter/secretspec.toml`.

### Step 5: Test the Provider

Add tests in `tests/test_new_provider.py`:

```python
def test_new_provider_conversion():
    provider = NewProvider(api_key="test_key")
    result = provider.convert(Path("input.docx"), Path("output.pdf"))
    assert result.success
```

### A provider without an API key

Not every backend needs credentials. `LibreOfficeProvider` is the reference for
a self-hosted service: it takes the base URL of the instance instead of a key,
reports no quota (the limit is the capacity of the host), and turns an
unreachable service into a `ProviderUnavailableError` so the failover can
continue.

Such a provider joins the automatic chain only when it is configured, while an
explicitly requested provider is always built — see
[Supported Providers](../user-guide/providers.md) for how the routing decides.

### Step 6: Report the Quota

If the provider exposes usage, override `get_quota()` and return a `QuotaInfo`.
Send the request with `extensions=cache_bypass()` so a stale balance is never
served from the HTTP cache — see `CloudConvertProvider` for an example.

```python
from pdf_remote_converter.http import cache_bypass
from pdf_remote_converter.providers.models import QuotaInfo, QuotaSource


def get_quota(self) -> QuotaInfo:
    """Return the remaining credits reported by the provider."""
    response = self._request_raw("GET", f"{self.BASE_URL}/usage", extensions=cache_bypass())
    return QuotaInfo(
        provider=self.name,
        limit=None,
        remaining=response.json()["remaining"],
        unit="credits",
        source=QuotaSource.REMOTE,
        detail="Remaining conversion credits.",
    )
```

A provider without a usage endpoint needs no override: the base implementation
reports the free-tier limit.

### Related

- [Architecture](architecture.md) - Provider architecture overview.
- [Provider Protocols](../reference/providers.md) - Protocol definition.
- [Testing](testing.md) - Testing guidelines and examples.
