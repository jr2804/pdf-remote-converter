---
title: Installation
---

## Installation

### Prerequisites

- Python 3.13 or later.
- [UV](https://github.com/astral-sh/uv) for dependency management and CLI tool installation.

### Install the CLI Tool

#### Using UV

```bash
uv tool install pdf-remote-converter
```

#### From Source

```bash
# Clone the repository
git clone https://github.com/jr2804/pdf-remote-converter.git
cd pdf-remote-converter

# Install dependencies
uv sync --dev
```

### Verify Installation

```bash
pdf-remote-converter --version
```

### Next Steps

- [Quickstart](quickstart.md) - Learn how to convert your first document.
- [Configuration](configuration.md) - Set up the providers, the configuration
  file and the secret store.
