---
title: Configuration
---

## Configuration

PDF Remote Converter uses environment variables for configuration. Set these in your shell or a `.env` file.

### Environment Variables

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

- [Quickstart](quickstart.md) - Basic usage examples.
- [Supported Providers](providers.md) - Provider-specific configuration details.
- [Google Drive Setup](google-drive-setup.md) - How to obtain service account credentials.
- [Troubleshooting](troubleshooting.md) - Common configuration issues.
