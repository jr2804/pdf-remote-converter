---
title: CLI Reference
---

# CLI Reference

## Commands

### `convert`

Convert a document to PDF.

```bash
uv run pdf-remote-converter convert [OPTIONS] INPUT_PATH OUTPUT_PATH
```

#### Arguments

| Argument | Description |
|----------|-------------|
| `INPUT_PATH` | Path to the input file (e.g., `input.docx`). |
| `OUTPUT_PATH` | Path to the output PDF file (e.g., `output.pdf`). |

#### Options

| Option | Description |
|--------|-------------|
| `--provider TEXT` | Use a specific provider (e.g., `cloudconvert`, `adobe`). |
| `--verbose` | Enable verbose logging. |
| `--no-cache` | Disable HTTP caching. |
| `--help` | Show help message and exit. |

## Global Options

| Option | Description |
|--------|-------------|
| `--version` | Show the version and exit. |
| `--help` | Show help message and exit. |

## Related

- [Quickstart](quickstart.md) - Basic usage examples.
- [Configuration](configuration.md) - Environment variables and settings.
