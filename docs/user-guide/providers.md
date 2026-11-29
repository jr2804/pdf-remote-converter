---
title: Supported Providers
---

## Supported Providers

PDF Remote Converter supports multiple cloud API providers for document conversion. The tool automatically falls back to the next provider if one fails.

### Provider Preference Order

| Provider | Free Tier | Notes |
|----------|-----------|-------|
| CloudConvert | 10/day | Default provider. |
| Adobe PDF Services | 500/month | Requires `ADOBE_CLIENT_ID` and `ADOBE_CLIENT_SECRET`. |
| ApyHub | 5/day | Synchronous API. |
| Google Drive | Unlimited | Requires service account JSON. See [Google Drive Setup](google-drive-setup.md). |
| Zamzar | 100/month | 1MB file size limit. |

### Failover Behavior

Automatic failover occurs on:

- `QuotaExceededError`
- `RateLimitError`
- `ProviderUnavailableError`

No failover occurs on:

- Authentication errors.
- Invalid file format.
- File too large.

### Quota and Usage

`pdf-remote-converter quota` reports what each provider knows about your
remaining allowance. CloudConvert, Zamzar and Google Drive report live figures;
Adobe and ApyHub expose no usage endpoint, so their free-tier limit is shown
instead. See [Quota and Usage](quota.md) for the details.

### Related

- [Configuration](configuration.md) - Setting up provider API keys.
- [Quota and Usage](quota.md) - Checking the remaining allowance.
- [Troubleshooting](troubleshooting.md) - Common provider issues.
- [Adding a New Provider](../developer-guide/providers.md) - Extend with custom providers.
