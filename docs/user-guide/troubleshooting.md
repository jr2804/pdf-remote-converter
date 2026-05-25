---
title: Troubleshooting
---

# Troubleshooting

## Common Issues

### Authentication Failed

- **Error**: `AuthenticationError`
- **Solution**: Verify API keys and environment variables.

### No Providers Available

- **Error**: `NoProviderConfiguredError`
- **Solution**: Set at least one API key or `PDF_REMOTE_CONVERTER_API_KEY`.

### All Providers Failed

- **Error**: `AllProvidersFailedError`
- **Solution**: Check quotas, credentials, and network connectivity.

### Provider Unavailable

- **Error**: `ProviderUnavailableError`
- **Solution**: Retry or use a different provider.

## Logs

Enable verbose logging to debug issues:

```bash
uv run pdf-remote-converter convert input.docx output.pdf --verbose
```

## Related

- [Configuration](configuration.md) - Verify environment variables.
- [Supported Providers](providers.md) - Provider-specific limitations.
- [CLI Reference](cli.md) - Command-line options for debugging.
