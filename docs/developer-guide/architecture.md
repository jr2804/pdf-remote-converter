---
title: Architecture
---

## Architecture

### Overview

PDF Remote Converter is structured as a Python CLI tool and library. It uses a provider-based
architecture to support multiple cloud API backends with failover and HTTP caching.

### Key Components

| Component | Purpose |
|-----------|---------|
| [`Converter`](../reference/api.md) | High-level facade for document conversion. |
| [`Router`](../reference/api.md) | Provider selection and failover logic. |
| [`ProviderBackend`](../reference/providers.md) | Protocol for provider implementations. |
| [`ProviderSettings`](../reference/api.md) | Pydantic settings for environment variables. |
| `settings.py` | `load_settings()`: environment, then the configuration layers, then the secret store. Also the chain and the `config` get/set/list API. |
| `configfiles.py` | Where the configuration files live (`config_dir()`, `config_path()`) and the layered discovery (`pdf-remote-converter.toml`, `*.local.toml`, `conf.d`, user and system files) through [config-hierarchy](https://github.com/jr2804/config-hierarchy). |
| `userconfig.py` | The parsed configuration (`load_config()` over the layers) and the SecretSpec store (`secretspec.toml`). |
| HTTP Client | Hishel-cached `httpx` client for API requests. |

### Provider Architecture

All providers implement the [`ProviderBackend`](../reference/providers.md) protocol:

```python
class ProviderBackend(Protocol):
    name: str
    supported_formats: set[str]
    monthly_quota: int
    quota_remaining: int
    
    def convert(self, input_path: Path, output_path: Path) -> ConversionResult:
        ...
    
    def is_healthy(self) -> bool:
        ...
    
    def get_quota(self) -> QuotaInfo:
        ...
```

### Failover Logic

The `Router` selects providers based on:

1. **Health**: `is_healthy()` returns `True`.
1. **Quota**: `quota_remaining > 0`.
1. **Preference Order**: the `provider_preference` chain of the configuration file (default:
   CloudConvert → Adobe → ApyHub → Google Drive → Zamzar → LibreOffice). An explicitly set
   `PDF_REMOTE_CONVERTER_DEFAULT_PROVIDER` is moved to the front.

Failover occurs on:

- `QuotaExceededError`
- `RateLimitError`
- `ProviderUnavailableError`

### Related

- [Adding a New Provider](providers.md) - Extend the provider architecture.
- [Documentation Site](documentation-site.md) - How the site is built and published.
- [High-Level API](../reference/api.md) - API reference for `Converter` and `ProviderSettings`.
- [Provider Protocols](../reference/providers.md) - Detailed protocol definitions.
