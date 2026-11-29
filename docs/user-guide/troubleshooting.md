---
title: Troubleshooting
---

## Troubleshooting

### Common Issues

#### Authentication Failed

- **Error**: `AuthenticationError`
- **Solution**: Verify API keys and environment variables.

#### No Providers Available

- **Error**: `NoProviderConfiguredError`
- **Solution**: Set at least one API key or `PDF_REMOTE_CONVERTER_API_KEY`. A
  provider that is not configured is skipped, so an empty chain means that no
  provider of the chain has its credentials.

#### All Providers Failed

- **Error**: `AllProvidersFailedError`
- **Solution**: Check quotas, credentials, and network connectivity.

#### Provider Unavailable

- **Error**: `ProviderUnavailableError`
- **Solution**: Retry or use a different provider. For the self-hosted backend
  this means the Gotenberg service is not reachable at the configured endpoint.

#### The Configuration File Is Refused

- **Error**: `ConfigurationError`
- **Solution**: The file must be valid TOML. `provider_preference` holds known
  provider names, each of them at most once, and the `[settings]` table only
  holds the names of the settings — a credential belongs in the secret store.
  `pdf-remote-converter config path` prints where the file is expected.

### HTTP Caching

Responses are cached with [Hishel](https://hishel.com/) in RFC 9111 mode, using a SQLite database under
`~/.cache/pdf-remote-converter` (override with `PDF_REMOTE_CONVERTER_CACHE_DIR`).

- `GET` responses are served from the cache when the provider marked them cacheable.
- `POST` responses — which is what every conversion uses — are written through to the origin and are
  **never** served from the cache, because RFC 9111 requires unsafe methods to reach the origin.
  `ConversionResult.from_cache` is therefore `False` for conversions.
- Use `--force` to bypass the cache entirely for one run.

### Logs

Enable verbose logging to debug issues:

```bash
pdf-remote-converter convert input.docx output.pdf --verbose
```

### Related

- [Configuration](configuration.md) - Verify the environment, the file and the secret store.
- [Supported Providers](providers.md) - Provider-specific limitations.
- [CLI Reference](cli.md) - Command-line options for debugging.
