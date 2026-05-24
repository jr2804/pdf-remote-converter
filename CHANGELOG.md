# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/),
and this project adheres to [Semantic Versioning](https://semver.org/).

## [Unreleased]

### Added

- ApyHub provider: synchronous Word/Spreadsheet/Presentation to PDF conversion via three dedicated endpoints
- Adaptive timeout estimation based on document complexity (paragraphs, tables, images) for .docx files
- `PDF_REMOTE_CONVERTER_POLL_TIMEOUT_MIN` and `PDF_REMOTE_CONVERTER_POLL_TIMEOUT_MAX` environment variables for configurable timeout range
- `APYHUB_API_KEY` environment variable for ApyHub authentication

### Changed

- Provider preference order is now: CloudConvert → Adobe → ApyHub → Zamzar
- Generic fallback API key (`PDF_REMOTE_CONVERTER_API_KEY`) now applies to CloudConvert, ApyHub, and Zamzar

### Removed

- Legacy `PDF_REMOTE_CONVERTER_POLL_TIMEOUT` environment variable (replaced by `POLL_TIMEOUT_MIN`/`POLL_TIMEOUT_MAX`)

### Added

- Initial project structure from [copier-uv-plus](https://github.com/Jan.Reimes/copier-uv-plus).
