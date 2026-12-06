---
title: Configuration
---

## Configuration

PDF Remote Converter reads its configuration from several places. A value from
a higher place wins over the same value from a lower one:

1. **Environment variables** — set in your shell or a `.env` file.
2. **Project configuration files** — `pdf-remote-converter.toml` and
   `.config/pdf-remote-converter/config.toml` in the working directory and every parent directory
   (the closest match wins; `*.local.toml` variants over the shared files; `conf.d/*.toml` drop-ins).
3. **The user configuration file** — `~/.config/pdf-remote-converter/config.toml` (or
   `$XDG_CONFIG_HOME/pdf-remote-converter/config.toml`), holding the provider fallback chain and the non-secret parameters.
4. **The system configuration file** — `/etc/pdf-remote-converter/config.toml`.
5. **The secret store** — the credentials, managed through [SecretSpec](https://github.com/ahmetkidav/secretspec) and stored outside the configuration file.

The layering is discovered with
[config-hierarchy](https://github.com/jr2804/config-hierarchy). The `[settings]`
tables of all layers are merged key by key: a project layer overrides only the
keys it sets, everything else is inherited from the layers below it. The
`[secrets]` table is the exception: it is read from the user file only, so the
secret-store wiring cannot change with the directory you run from. A relative
`[secrets] spec` path resolves against the directory of the configuration file
that declares it.

### User Configuration File

The file is created on the first `pdf-remote-converter config set`. Its path is printed by `pdf-remote-converter config path`.

```toml
# The order the providers are tried in. The first one with credentials is used;
# the others are the fallbacks.
provider_preference = ["cloudconvert", "adobe", "apyhub", "google_drive", "zamzar", "libreoffice"]

# Non-secret parameters; the same names as the environment variables, in lower case.
[settings]
poll_timeout_min = 60
cache_dir = "~/.cache/pdf-remote-converter"
libreoffice_url = "http://localhost:3000" # endpoint of a self-hosted Gotenberg service

# Where the credentials come from.
[secrets]
provider = "file:~/.config/pdf-remote-converter/secrets" # the default
profile = "default"
```

| Key | Description | Default |
|-----|-------------|---------|
| `provider_preference` | The fallback chain. Every provider may appear at most once; a subset is allowed. A provider that is not configured is skipped. | `["cloudconvert", "adobe", "apyhub", "google_drive", "zamzar", "libreoffice"]` |
| `[settings]` | Any setting from the table below, by its lower-case name. Credentials are rejected here. | |
| `[secrets] provider` | A single SecretSpec provider URI. | `file:<config dir>/secrets` |
| `[secrets] providers` | A chain of SecretSpec provider URIs, tried in order. Mutually exclusive with `provider`. | |
| `[secrets] profile` | The SecretSpec profile to read. | `default` |
| `[secrets] spec` | Path to a SecretSpec specification. | the bundled `secretspec.toml` |
| `[secrets] reason` | The reason handed to SecretSpec, which prompts may show. | `pdf-remote-converter provider credentials` |

Every environment variable that is not a credential has a name in the
`[settings]` table, the field name of the same setting:

| Environment variable | Name in `[settings]` |
|----------------------|----------------------|
| `PDF_REMOTE_CONVERTER_CACHE_DIR` | `cache_dir` |
| `PDF_REMOTE_CONVERTER_DEFAULT_PROVIDER` | `default_provider` |
| `PDF_REMOTE_CONVERTER_POLL_TIMEOUT_MIN` | `poll_timeout_min` |
| `PDF_REMOTE_CONVERTER_POLL_TIMEOUT_MAX` | `poll_timeout_max` |
| `PDF_REMOTE_CONVERTER_LIBREOFFICE_URL` | `libreoffice_url` |

The credentials are the declared secrets `CLOUDCONVERT_API_KEY`,
`ADOBE_CLIENT_ID`, `ADOBE_CLIENT_SECRET`, `APYHUB_API_KEY`, `ZAMZAR_API_KEY`,
`GOOGLE_DRIVE_CREDENTIALS` and `PDF_REMOTE_CONVERTER_API_KEY`. They are read
from the environment or from the secret store, and the configuration file only
says where the store is.

### The `config` Command

```bash
pdf-remote-converter config path                          # print the user file path, then every project layer
pdf-remote-converter config list                          # show every value; secrets show as (set)
pdf-remote-converter config get provider_preference       # print one value
pdf-remote-converter config set provider_preference "zamzar, cloudconvert"   # reorder the fallback chain
pdf-remote-converter config set poll_timeout_min 45       # store a parameter
pdf-remote-converter config set CLOUDCONVERT_API_KEY      # no value: read it from a hidden prompt
pdf-remote-converter config set ADOBE_CLIENT_ID           # one name per credential
```

Leave the value out to be prompted for it without echo; prefer that for
credentials, since a value on the command line lands in the shell history.
`config set` accepts the credential names and the lower-case setting names. A
credential is written to the secret store, never to the configuration file; the
file store is the only provider the command can write to. Values written by
`config set` always land in the user configuration file, never in a project
layer. An environment variable with the same name still wins over a stored
credential.

### Python API

```python
from pdf_remote_converter.settings import get_config_value, list_config_values, set_config_value

set_config_value("provider_preference", "zamzar, cloudconvert")
get_config_value("poll_timeout_min")   # "60"
list_config_values()                   # every value, by name
```

`Converter()` and `query_quota()` pick the stored configuration up on their own; `ProviderSettings()` reads the environment only.

### Environment Variable Reference

| Variable | Description | Default |
|----------|-------------|---------|
| `CLOUDCONVERT_API_KEY` | CloudConvert API key. | |
| `ADOBE_CLIENT_ID` | Adobe client ID. | |
| `ADOBE_CLIENT_SECRET` | Adobe client secret. | |
| `APYHUB_API_KEY` | ApyHub API token. | |
| `GOOGLE_DRIVE_CREDENTIALS` | Path to Google Drive service account JSON. | |
| `ZAMZAR_API_KEY` | Zamzar API key. | |
| `PDF_REMOTE_CONVERTER_LIBREOFFICE_URL` | Base URL of a self-hosted Gotenberg (LibreOffice) service. | `http://localhost:3000` |
| `PDF_REMOTE_CONVERTER_API_KEY` | Fallback API key for providers. | |
| `PDF_REMOTE_CONVERTER_DEFAULT_PROVIDER` | Default provider (e.g., `cloudconvert`). | `cloudconvert` |
| `PDF_REMOTE_CONVERTER_CACHE_DIR` | Cache directory. | `~/.cache/pdf-remote-converter` |
| `PDF_REMOTE_CONVERTER_POLL_TIMEOUT_MIN` | Minimum poll timeout (seconds). | `60` |
| `PDF_REMOTE_CONVERTER_POLL_TIMEOUT_MAX` | Maximum poll timeout (seconds). | `600` |

### Example `.env` File

```bash
CLOUDCONVERT_API_KEY=your_cloudconvert_api_key
ADOBE_CLIENT_ID=your_adobe_client_id
ADOBE_CLIENT_SECRET=your_adobe_client_secret
APYHUB_API_KEY=your_apyhub_api_key
GOOGLE_DRIVE_CREDENTIALS=path/to/google_drive_credentials.json
ZAMZAR_API_KEY=your_zamzar_api_key
PDF_REMOTE_CONVERTER_LIBREOFFICE_URL=http://localhost:3000
PDF_REMOTE_CONVERTER_API_KEY=fallback_api_key
```

### Related

- [CLI Reference](cli.md) - The `config` command.
- [Quickstart](quickstart.md) - Basic usage examples.
- [Supported Providers](providers.md) - Provider-specific configuration details.
- [Google Drive Setup](google-drive-setup.md) - How to obtain service account credentials.
- [Troubleshooting](troubleshooting.md) - Common configuration issues.
