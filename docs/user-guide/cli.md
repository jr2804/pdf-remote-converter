---
title: CLI Reference
---

## CLI Reference

```bash
pdf-remote-converter --help
```

### Commands

#### `convert`

Convert a document to PDF.

```bash
pdf-remote-converter convert [OPTIONS] INPUT_FILE OUTPUT_FILE
```

##### Arguments

| Argument | Description |
|----------|-------------|
| `INPUT_FILE` | Path to the input Office file to convert (e.g., `input.docx`). |
| `OUTPUT_FILE` | Path to the output PDF file (e.g., `output.pdf`). |

Both arguments are positional-only: they must be passed as arguments, not as
`--input-file` / `--output-file` options.

##### Options

| Option | Description |
|--------|-------------|
| `--provider`, `-p` | Use a specific provider (`cloudconvert`, `adobe`, `apyhub`, `google_drive`, `zamzar`, `libreoffice`). |
| `--api-key` | API key for the provider. Overrides the environment variable for this run. |
| `--force`, `--no-force` | Force a fresh conversion, bypassing the HTTP cache. Defaults to `--no-force`. |
| `--verbose`, `-v` | Enable verbose (debug) logging. |
| `--help` | Show the command help and exit. |

#### `quota`

Show the quota and usage of the provider backends.

```bash
pdf-remote-converter quota [OPTIONS]
```

##### Options

| Option | Description |
|--------|-------------|
| `--provider`, `-p` | Restrict the report to a single provider. Defaults to all providers. |
| `--json` | Emit the report as JSON. Defaults to `--no-json`. |
| `--verbose`, `-v` | Enable verbose (debug) logging. |
| `--help` | Show the command help and exit. |

See [Quota and usage](quota.md) for what each provider reports.

#### `config`

Read and write the per-user configuration. See [Configuration](configuration.md).

```bash
pdf-remote-converter config COMMAND
```

##### Commands

| Command | Description |
|---------|-------------|
| `path` | Print the path of the user configuration file, followed by every project layer that exists. |
| `list` | Print every configuration value. Secrets are shown as `(set)`, never in plain text. |
| `get NAME` | Print one value. Exits with `1` when it is not set or the name is unknown. |
| `set NAME [VALUE]` | Store a value: the chain and the parameters in the configuration file, the credentials in the secret store. Without `VALUE` it is prompted for without echo. |

### Global Options

| Option | Description |
|--------|-------------|
| `--version`, `-v` | Show the version and exit. |
| `--install-completion` | Install shell completion for the current shell. |
| `--show-completion` | Show the completion script for the current shell, to copy or customize it. |
| `--help`, `-h` | Show the help and exit. |

### Exit Codes

| Code | Meaning |
|------|---------|
| `0` | Success (or help/version output). |
| `1` | Conversion failed: no provider is configured, the requested provider is not configured, or every provider failed. |
| `2` | Usage error: unknown option or missing argument. |

### Examples

```bash
# Use the default configured provider
pdf-remote-converter convert input.docx output.pdf

# Pick a provider explicitly
pdf-remote-converter convert --provider adobe input.pptx output.pdf

# Convert with a self-hosted LibreOffice (Gotenberg) service
pdf-remote-converter convert --provider libreoffice input.docx output.pdf

# Pass the API key for a single run
pdf-remote-converter convert --api-key YOUR_KEY --provider zamzar input.docx output.pdf

# Bypass the HTTP cache and log verbosely
pdf-remote-converter convert --force --verbose input.docx output.pdf
```

### Related

- [Quickstart](quickstart.md) - Basic usage examples.
- [Configuration](configuration.md) - Environment variables, the configuration file and the secret store.
