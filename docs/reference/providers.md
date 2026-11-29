---
title: Provider Protocols
---

## Provider Protocols

### `ProviderBackend`

All providers must implement the `ProviderBackend` protocol.

```python
from pathlib import Path
from typing import Protocol
from pdf_remote_converter.providers.models import ConversionResult, QuotaInfo


class ProviderBackend(Protocol):
    name: str
    supported_formats: set[str]
    monthly_quota: int
    quota_remaining: int

    def convert(self, input_path: Path, output_path: Path) -> ConversionResult:
        """
        Convert a document to PDF.

        Args:
            input_path: Path to the input file.
            output_path: Path to the output PDF file.

        Returns:
            ConversionResult: Result of the conversion.

        Raises:
            QuotaExceededError: If quota is exceeded.
            RateLimitError: If rate limited.
            ProviderUnavailableError: If provider is unavailable.
            AuthenticationError: If authentication fails.
        """
        ...

    def is_healthy(self) -> bool:
        """
        Check if the provider is healthy.

        Returns:
            bool: True if healthy, False otherwise.
        """
        ...

    def get_quota(self) -> QuotaInfo:
        """
        Return the provider's quota and usage information.

        Returns:
            QuotaInfo: The quota figures, or the documented free-tier limit
            when the provider exposes no usage endpoint.
        """
        ...
```

### `ConversionResult`

```python
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class ConversionResult:
    output_path: Path
    provider: str
    from_cache: bool
    credits_used: int
```

### `QuotaInfo`

```python
from dataclasses import dataclass
from enum import StrEnum


class QuotaSource(StrEnum):
    REMOTE = "remote"
    STATIC = "static"
    UNAVAILABLE = "unavailable"


@dataclass(frozen=True, slots=True)
class QuotaInfo:
    provider: str
    limit: int | None = None
    remaining: int | None = None
    unit: str = "conversions"
    source: QuotaSource = QuotaSource.STATIC
    detail: str | None = None
    extras: tuple[tuple[str, str], ...] = ()
```

### Provider Implementations

| Provider | File | Class |
|----------|------|-------|
| CloudConvert | `providers/cloudconvert.py` | `CloudConvertProvider` |
| Adobe | `providers/adobe.py` | `AdobeProvider` |
| ApyHub | `providers/apyhub.py` | `ApyHubProvider` |
| Google Drive | `providers/google_drive.py` | `GoogleDriveProvider` |
| Zamzar | `providers/zamzar.py` | `ZamzarProvider` |
| LibreOffice (Gotenberg) | `providers/libreoffice.py` | `LibreOfficeProvider` |

### Related

- [High-Level API](api.md) - Main `Converter` class.
- [Adding a New Provider](../developer-guide/providers.md) - How to implement the protocol.
- [Architecture](../developer-guide/architecture.md) - Provider architecture overview.
