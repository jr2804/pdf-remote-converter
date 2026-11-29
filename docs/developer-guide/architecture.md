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
| [`Config`](../reference/api.md) | Pydantic settings for environment variables. |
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
1. **Preference Order**: CloudConvert → Adobe → ApyHub → Google Drive → Zamzar.

Failover occurs on:

- `QuotaExceededError`
- `RateLimitError`
- `ProviderUnavailableError`

### Related

- [Adding a New Provider](providers.md) - Extend the provider architecture.
- [High-Level API](../reference/api.md) - API reference for `Converter` and `Config`.
- [Provider Protocols](../reference/providers.md) - Detailed protocol definitions.
