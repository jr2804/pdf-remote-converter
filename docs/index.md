---
title: Overview
hide:
- feedback
---

## PDF Remote Converter

PDF Remote Converter is a Python CLI tool and library for converting MS Office
documents (Word, Excel, PowerPoint) to PDF using cloud API providers with
automatic failover and HTTP caching.

### Quickstart

```bash
uv tool install pdf-remote-converter
pdf-remote-converter convert input.docx output.pdf
```

### User Guide

- [Installation](user-guide/installation.md)
- [Quickstart](user-guide/quickstart.md)
- [CLI Reference](user-guide/cli.md)
- [Configuration](user-guide/configuration.md)
- [Supported Providers](user-guide/providers.md)
- [Google Drive Setup](user-guide/google-drive-setup.md)
- [Troubleshooting](user-guide/troubleshooting.md)

### Developer Guide

- [Architecture](developer-guide/architecture.md)
- [Adding a New Provider](developer-guide/providers.md)
- [Testing](developer-guide/testing.md)
- [Contributing](contributing.md)
- [Code Style](developer-guide/code-style.md)

### API Reference

- [High-Level API](reference/api.md)
- [Provider Protocols](reference/providers.md)

### Documentation

- [Changelog](changelog.md)
- [Credits](credits.md)
- [License](license.md)
- [Contributing](contributing.md)
- [Code of Conduct](code_of_conduct.md)
