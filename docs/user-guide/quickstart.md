---
title: Quickstart
---

## Quickstart

### Convert a Document to PDF

#### Basic Usage

```bash
uv run pdf-remote-converter convert input.docx output.pdf
```

#### Supported Input Formats

| Format | Extension |
|--------|-----------|
| Word | `.docx` |
| Excel | `.xlsx` |
| PowerPoint | `.pptx` |

### Use a Specific Provider

```bash
uv run pdf-remote-converter convert input.docx output.pdf --provider adobe
```

### Enable Verbose Logging

```bash
uv run pdf-remote-converter convert input.docx output.pdf --verbose
```

### View Help

```bash
uv run pdf-remote-converter --help
```

### Next Steps

- [CLI Reference](cli.md) - Explore all available commands and options.
- [Configuration](configuration.md) - Set up API keys for providers.
- [Supported Providers](providers.md) - Learn about provider quotas and limitations.
