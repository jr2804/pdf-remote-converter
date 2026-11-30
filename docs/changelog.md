---
title: Changelog
---

## Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).
This project uses **Calendar Versioning** (`YYYY.MM.N`), where `N` is the release counter
within the month: releases are cut automatically from `main`, and the Git tag is `v<YYYY.MM.N>`.

### [Unreleased]

#### Added

- Documentation site published at [jr2804.github.io/pdf-remote-converter](https://jr2804.github.io/pdf-remote-converter/): the pages are built from `docs/` and deployed as the GitHub Pages site of this repository
- Per-user configuration file `~/.config/pdf-remote-converter/config.toml`, holding the provider fallback chain, the non-secret settings and the pointer to the secret store
- `pdf-remote-converter config get|set|list|path` commands for reading and writing the configuration
- Credentials stored through [SecretSpec](https://secretspec.dev/), so they stay out of the configuration file and can come from any provider that backend supports
- Configuration precedence: environment > configuration file > secret store
- Self-hosted LibreOffice backend (Gotenberg): Word, Excel, PowerPoint and OpenDocument files converted to PDF by a local service, free and without an API key
- `PDF_REMOTE_CONVERTER_LIBREOFFICE_URL` environment variable pointing the LibreOffice backend at a Gotenberg instance
- `pdf-remote-converter quota` command reporting the remaining allowance of every provider, with `--provider` and `--json` options
- `query_quota()` API returning a `QuotaInfo` per provider, with live figures from CloudConvert, Zamzar and Google Drive
- Banner artwork (`assets/banner.jpg`) at the top of the README, showing the five supported providers
- ApyHub provider: synchronous Word/Spreadsheet/Presentation to PDF conversion via three dedicated endpoints
- Adaptive timeout estimation based on document complexity (paragraphs, tables, images) for .docx files
- `PDF_REMOTE_CONVERTER_POLL_TIMEOUT_MIN` and `PDF_REMOTE_CONVERTER_POLL_TIMEOUT_MAX` environment variables for configurable timeout range
- `APYHUB_API_KEY` environment variable for ApyHub authentication
- Initial project structure from [copier-uv-plus](https://codeberg.org/jr2804/copier-uv-plus)
- `mise check-wheels` task that resolves the dependency set from wheels for every target of the CI matrix and names the packages that would need a source build

#### Changed

- Provider preference order is now: CloudConvert → Adobe → ApyHub → Google Drive → Zamzar → LibreOffice (self-hosted, opt-in)
- An explicitly requested provider is now selected even when no other provider is configured, so the self-hosted backend can be used on its own
- Generic fallback API key (`PDF_REMOTE_CONVERTER_API_KEY`) now applies to CloudConvert, ApyHub, and Zamzar
- The CLI framework was migrated from Typer to [Cyclopts](https://cyclopts.readthedocs.io/); the observable command-line contract is unchanged
- The project was adopted onto the `copier-uv-plus` template (mise tasks, Ruff, ty, Zensical, rumdl, pyreorder, Copier)
- The GitHub repository is now the primary remote; the 3GPP Forge repository is a read-only mirror
- Releases are published to PyPI via trusted publishing and mirrored to the 3GPP Forge
- Versioning switched from Git-tag-derived to static CalVer (`YYYY.MM.N`)
- The `lxml` constraint moved to `<6.2.2`: version 6.2.1 was published without wheels for CPython 3.15 and for Windows on CPython 3.14, and upstream added them a day later

#### Fixed

- CI installs no longer fall back to a source build of `lxml`: the version is constrained in `[tool.uv] constraint-dependencies`, because a release without wheels for the newest CPython ABI makes uv build from source, which needs libxml2 headers the runners do not have

#### Removed

- Legacy `PDF_REMOTE_CONVERTER_POLL_TIMEOUT` environment variable (replaced by `POLL_TIMEOUT_MIN`/`POLL_TIMEOUT_MAX`)
- The `typer` dependency (replaced by `cyclopts`)
