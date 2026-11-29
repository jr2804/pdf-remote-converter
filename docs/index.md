---
title: Overview
hide:
- feedback
---

## PDF Remote Converter

PDF Remote Converter is a Python CLI tool and library for converting MS Office
documents (Word, Excel, PowerPoint) to PDF. The conversion is done by a
provider — a cloud service or a LibreOffice you host yourself — and the tool
gives one consistent interface over all of them, with automatic failover and
HTTP caching.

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
- [Quota and Usage](user-guide/quota.md)
- [Google Drive Setup](user-guide/google-drive-setup.md)
- [Troubleshooting](user-guide/troubleshooting.md)

### Developer Guide

- [Architecture](developer-guide/architecture.md)
- [Adding a New Provider](developer-guide/providers.md)
- [Testing](developer-guide/testing.md)
- [Code Style](developer-guide/code-style.md)
- [Releases](developer-guide/releases.md)

### API Reference

- [High-Level API](reference/api.md)
- [Provider Protocols](reference/providers.md)

### Project

- [Changelog](changelog.md)
- [Credits](credits.md)
- [License](license.md)
- [Contributing](contributing.md)
- [Code of Conduct](code_of_conduct.md)
