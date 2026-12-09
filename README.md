# PDF Remote Converter

[![PyPI](https://img.shields.io/pypi/v/pdf-remote-converter.svg)](https://pypi.org/project/pdf-remote-converter/)
[![Python](https://img.shields.io/pypi/pyversions/pdf-remote-converter.svg)](https://pypi.org/project/pdf-remote-converter/)
[![License](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Docs](https://img.shields.io/badge/docs-jr2804.github.io-teal)](https://jr2804.github.io/pdf-remote-converter/)

<p align="center">
  <img src="https://raw.githubusercontent.com/jr2804/pdf-remote-converter/main/assets/banner.jpg" alt="PDF Remote Converter — one interface, many conversion providers: Word, Excel, PowerPoint and .doc files are converted to PDF by CloudConvert, Adobe PDF Services, ApyHub, Google Drive and Zamzar, each with a free quota" width="100%" />
</p>

## Contents

- [Which problem does this tool solve?](#which-problem-does-this-tool-solve)
- [Supported Providers](#supported-providers)
- [Self-Hosted LibreOffice (Gotenberg)](#self-hosted-libreoffice-gotenberg)
- [Features](#features)
- [Documentation](#documentation)
- [Installation](#installation)
- [Usage](#usage)
- [Development](#development)
- [Project Structure](#project-structure)
- [Versioning](#versioning)
- [License](#license)
- [Contributing](#contributing)
- [Support](#support)

## Which problem does this tool solve?

PDF Remote Converter turns documents you already have — mainly MS Office files (Word, Excel,
PowerPoint), in both legacy (`.doc`, `.xls`, `.ppt`) and modern (`.docx`, `.xlsx`, `.pptx`) form —
into PDF. PDF is the primary target format, and the reason for the project's name.

The tool is a thin, consistent front end for other people's conversion services. It does not
install a local Office stack, does not do heavy OCR, and does not run an LLM over your documents:
it uploads the file to a provider that does the work and hands the result back. Installation
stays a single Python package, and the cost moves to the provider's own quota.

Because the output format is decided by the service behind the proxy, other conversions — legacy
`.doc` → `.docx`, or a document to Markdown — become available as soon as a provider exposes them.
PDF stays the format the shipped providers target.

In practice, that means:

- **One interface over several providers** — a single CLI and Python API instead of one
  integration per service.
- **Free tiers that add up** — the bundled providers each ship a generous no-cost quota, and
  failover spends them automatically.
- **Automatic failover** — a rate-limited, quota-exhausted, or unavailable provider does not end
  your run.
- **HTTP caching** — repeated conversions reuse provider responses instead of paying again.
- **No heavyweight local stack** — nothing to install, patch, or keep alive beyond this package.
- **Easy extensibility** — new services can be added at any time, and providers that offer some
  free quota are the preferred candidates. The provider interface is small enough that a locally
  hosted converter can be added the same way.

## Supported Providers

| Provider | Free Tier | Formats | Notes |
|----------|-----------|---------|-------|
| [CloudConvert](https://cloudconvert.com/) | 10 conversions/day (≈300 credits/month) | doc, docx, xls, xlsx, ppt, pptx | Default provider, async polling |
| [Adobe PDF Services](https://developer.adobe.com/) | 500 transactions/month | doc, docx, xls, xlsx, ppt, pptx | Requires client ID + secret |
| [ApyHub](https://apyhub.com/) | 150 conversions/month | doc, docx, xls, xlsx, ppt, pptx | Synchronous API, fast response |
| [Google Drive](https://drive.google.com/) | Unlimited | doc, docx, xls, xlsx, ppt, pptx | Requires service account JSON |
| [Zamzar](https://developers.zamzar.com/) | 100 credits/month | doc, docx, xls, xlsx, ppt, pptx | 1MB file size limit |
| [Gotenberg](https://gotenberg.dev/) (self-hosted LibreOffice) | Unlimited | doc, docx, xls, xlsx, ppt, pptx, odt, ods, odp | Free and local, no API key |

The free-tier figures are what the `quota` command reports for a provider
without credentials; CloudConvert, Zamzar and Google Drive additionally report
live figures. See [Quota and Usage](docs/user-guide/quota.md) for the details.

## Self-Hosted LibreOffice (Gotenberg)

If you would rather not spend a cloud provider's free quota, run
[Gotenberg](https://gotenberg.dev/) yourself. It exposes LibreOffice over HTTP,
so the conversion happens on your own machine and costs nothing:

```bash
# One container, LibreOffice included
docker run --rm -p 3000:3000 gotenberg/gotenberg:8

# Point the converter at it (the default is http://localhost:3000)
export PDF_REMOTE_CONVERTER_LIBREOFFICE_URL=http://localhost:3000

# Use it
pdf-remote-converter convert --provider libreoffice input.docx output.pdf
```

Or with Docker Compose:

```yaml
services:
  gotenberg:
    image: gotenberg/gotenberg:8
    ports:
      - "3000:3000"
    restart: unless-stopped
```

The trade-offs are worth knowing:

- **Free and self-hosted** — no API key, no quota, no document leaves your machine.
- **Fidelity depends on the installed fonts** — a document that uses a font the
  container does not ship is rendered with a substitute, so the PDF can differ
  from the original layout.
- **No OCR and no LLM** — a scanned document stays a scanned document; only
  LibreOffice's own layout engine is involved.

The backend is opt-in: it only joins the automatic failover chain once
`PDF_REMOTE_CONVERTER_LIBREOFFICE_URL` is set. Selecting it explicitly always
works, even without the variable, and then the default endpoint
`http://localhost:3000` is used.

## Features

- **Multiple Cloud Providers**: Support for 6 different conversion backends with automatic failover
- **Self-Hosted Backend**: Optional LibreOffice conversion through a local Gotenberg service, free and without an API key
- **HTTP Caching**: Hishel-backed RFC 9111 caching for provider downloads (`--force` to bypass)
- **CLI and Library**: Use as a command-line tool or Python library
- **Automatic Failover**: Seamless fallback when providers are unavailable or quota exhausted
- **Quota Reporting**: See the remaining allowance of every provider with `pdf-remote-converter quota`
- **Modern Python**: Built with Python 3.13+, strict type checking, and 100% test coverage
- **Easy Configuration**: Environment variables, a `config` command, or a SecretSpec-backed secret store, with fallback API key support

## Documentation

The full documentation is published as a website: **[jr2804.github.io/pdf-remote-converter](https://jr2804.github.io/pdf-remote-converter/)**.

It is built from the `docs/` folder of this repository, so the pages and the
code never drift apart. The most visited pages:

- [Installation Guide](https://jr2804.github.io/pdf-remote-converter/user-guide/installation/)
- [Quickstart](https://jr2804.github.io/pdf-remote-converter/user-guide/quickstart/)
- [CLI Reference](https://jr2804.github.io/pdf-remote-converter/user-guide/cli/)
- [Configuration](https://jr2804.github.io/pdf-remote-converter/user-guide/configuration/)
- [Supported Providers](https://jr2804.github.io/pdf-remote-converter/user-guide/providers/)
- [Quota and Usage](https://jr2804.github.io/pdf-remote-converter/user-guide/quota/)
- [Google Drive Setup](https://jr2804.github.io/pdf-remote-converter/user-guide/google-drive-setup/)
- [Troubleshooting](https://jr2804.github.io/pdf-remote-converter/user-guide/troubleshooting/)
- [Developer Guide](https://jr2804.github.io/pdf-remote-converter/developer-guide/architecture/)
- [API Reference](https://jr2804.github.io/pdf-remote-converter/reference/api/)

## Installation

```bash
# Install from PyPI (recommended)
uv tool install pdf-remote-converter
# or: pip install pdf-remote-converter
```

To work on the project itself:

```bash
# Clone the repository
git clone https://github.com/jr2804/pdf-remote-converter.git
cd pdf-remote-converter

# Install dependencies
uv sync --dev
```

## Usage

### CLI: Convert Office Documents to PDF

```bash
# Basic conversion (uses default configured provider)
pdf-remote-converter convert input.docx output.pdf

# Specify a provider explicitly
pdf-remote-converter convert --provider cloudconvert input.xlsx output.pdf
pdf-remote-converter convert --provider adobe input.pptx output.pdf
pdf-remote-converter convert --provider apyhub input.xlsx output.pdf
pdf-remote-converter convert --provider google_drive input.docx output.pdf

# Convert with a self-hosted LibreOffice (Gotenberg) service
pdf-remote-converter convert --provider libreoffice input.docx output.pdf

# Provide API key via command line
pdf-remote-converter convert --api-key YOUR_KEY --provider zamzar input.docx output.pdf

# Force fresh conversion (bypass HTTP cache)
pdf-remote-converter convert --force input.docx output.pdf

# Enable verbose logging for debugging
pdf-remote-converter convert --verbose input.docx output.pdf

# Show help and available options
pdf-remote-converter convert --help
```

### CLI: Check the Remaining Quota

```bash
# Show the quota and usage of every provider
pdf-remote-converter quota

# Restrict the report to one provider
pdf-remote-converter quota --provider zamzar

# Emit the report as JSON
pdf-remote-converter quota --json
```

CloudConvert, Zamzar and Google Drive report live figures. Adobe and ApyHub
expose no usage endpoint, so their free-tier limit is shown instead. See
[Quota and Usage](docs/user-guide/quota.md) for the details.

### Configuration

Credentials can come from environment variables, from `pdf-remote-converter config set`
(stored through [SecretSpec](https://secretspec.dev/), never in plain text), or
from configuration files that also set the provider fallback chain. Project
files (`pdf-remote-converter.toml` in the working directory and its parents)
override the per-user file, which overrides `/etc/pdf-remote-converter/config.toml`;
environment variables win over every file:

```bash
pdf-remote-converter config set CLOUDCONVERT_API_KEY            # prompted, without echo
pdf-remote-converter config set provider_preference "cloudconvert, zamzar"
pdf-remote-converter config list
```

Environment variables win over the file. Set up your credentials:

```bash
# CloudConvert (10 conversions/day free tier)
export CLOUDCONVERT_API_KEY=your_api_key

# Adobe PDF Services (500 transactions/month free tier)
export ADOBE_CLIENT_ID=your_client_id
export ADOBE_CLIENT_SECRET=your_client_secret

# ApyHub (5 conversions/day free tier, synchronous API)
export APYHUB_API_KEY=your_api_token

# Google Drive (unlimited, requires service account)
export GOOGLE_DRIVE_CREDENTIALS=path/to/service_account.json

# Zamzar (100 credits/month free tier, 1MB max)
export ZAMZAR_API_KEY=your_api_key

# Optional: Self-hosted LibreOffice service (Gotenberg), default is http://localhost:3000
export PDF_REMOTE_CONVERTER_LIBREOFFICE_URL=http://localhost:3000

# Optional: Generic fallback API key (used if provider-specific key not set)
export PDF_REMOTE_CONVERTER_API_KEY=your_fallback_key

# Optional: Default provider (default is cloudconvert)
export PDF_REMOTE_CONVERTER_DEFAULT_PROVIDER=cloudconvert

# Optional: Adaptive timeout range (seconds)
export PDF_REMOTE_CONVERTER_POLL_TIMEOUT_MIN=60
export PDF_REMOTE_CONVERTER_POLL_TIMEOUT_MAX=600

# Optional: Cache directory (default is ~/.cache/pdf-remote-converter)
export PDF_REMOTE_CONVERTER_CACHE_DIR=~/.cache/pdf-remote-converter
```

Copy `.env.example` to `.env` and fill in your credentials:

```bash
cp .env.example .env
# Edit .env with your API keys
```

### Running Tests

```bash
# Run all tests with coverage (100% coverage is enforced)
uv run pytest tests/ -v --cov=pdf_remote_converter --cov-report=term-missing
```

### Code Quality

The project uses [mise](https://mise.jdx.dev/) for task orchestration:

```bash
mise install         # install the pinned tool versions
mise dev            # uv sync -U --dev --all-extras --all-groups

mise lint           # ruff check --fix
mise spell          # codespell
mise typecheck      # ty (static type check)
mise format         # ruff format + ruff isort + pyreorder
mise format-md      # rumdl over Markdown
mise test           # pytest with coverage
mise all            # everything: test, lint, spell, format, format-md, docs
```

### Programmatic Usage (Python Library)

```python
from pdf_remote_converter import Converter

# Create converter with default settings
converter = Converter()

# Convert document
result = converter.convert("input.docx", "output.pdf")

# Check result
print(f"Converted by: {result.provider}")
print(f"From cache: {result.from_cache}")
print(f"Credits used: {result.credits_used}")

# Use specific provider
converter = Converter(provider="adobe")
result = converter.convert("input.xlsx", "output.pdf")

# Provide API key programmatically
converter = Converter(provider="cloudconvert", api_key="your_key")
result = converter.convert("input.pptx", "output.pdf")
```

### Checking the Quota

```python
from pdf_remote_converter import query_quota

for report in query_quota():
    print(f"{report.provider}: {report.remaining} {report.unit} ({report.source})")
```

## Development

### Setting Up Development Environment

```bash
# Install all dependencies including dev tools
uv sync --dev
```

### Pre-commit Hooks

Install pre-commit hooks to run quality checks before commits:

```bash
pre-commit install
pre-commit run --all-files
```

### Releasing

Push to `main` and the release workflow computes the CalVer tag, builds the
package, creates a GitHub release, publishes to PyPI, and mirrors the branch
and tags to the 3GPP Forge. Append `[skip release]` to the commit message to
skip a release.

### Building Documentation

```bash
uv run zensical build
```

## Project Structure

```text
pdf-remote-converter/
├── docs/                                   # Zensical documentation (user guide, developer guide, API reference)
├── src/pdf_remote_converter/               # Package source
│   ├── cli/                                # Cyclopts CLI (app, commands, args)
│   ├── providers/                          # One backend per service: CloudConvert, Adobe, ApyHub,
│   │                                       # Google Drive, Zamzar and the self-hosted LibreOffice
│   ├── configfiles.py                      # Layered config-file discovery (config-hierarchy)
│   ├── userconfig.py                       # Configuration parsing and the SecretSpec integration
│   ├── settings.py                         # Settings resolution: environment > config layers > secret store
│   ├── router.py                           # Provider selection and failover
│   ├── converter.py                        # High-level Converter facade
│   ├── quota.py                            # Quota reporting
│   ├── http.py                             # Hishel-cached httpx client
│   └── secretspec.toml                     # Bundled declaration of the provider credentials
├── scripts/                                # Release notes and credits tooling
├── tests/                                  # Pytest suite (100% coverage enforced)
├── .pre-commit-config.yaml                 # Pre-commit hooks configuration
├── ruff.toml                               # Ruff linter configuration
├── ty.toml                                 # ty type checker configuration
└── pyproject.toml                          # Project configuration
```

## Versioning

This project uses **Calendar Versioning** (`YYYY.MM.N`), where `N` is the release counter
within the month. The version lives in `pyproject.toml` and the release tag is
`v<YYYY.MM.N>`.

- Releases are cut automatically from `main` by the GitHub Actions release workflow
- Publishing to PyPI uses trusted publishing (OIDC), so no API token is stored
- The 3GPP Forge repository is kept as a read-only mirror of the GitHub repository

## License

This project is licensed under the **MIT** license.

See the [LICENSE](LICENSE) file for details.

## Contributing

We welcome contributions! Please see our [Contributing Guide](docs/contributing.md) for details.

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Run quality checks: `uv run ruff check src/ tests/ && uv run ruff format src/ tests/ && uv run pytest tests/ -v --cov=pdf_remote_converter --cov-report=term-missing`
5. Submit a pull request

## Support

For issues and feature requests, please use the GitHub issue tracker.
