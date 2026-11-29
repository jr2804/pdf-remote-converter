---
title: Supported Providers
---

## Supported Providers

PDF Remote Converter supports multiple cloud API providers for document conversion. The tool automatically falls back to the next provider if one fails.

### Provider Preference Order

| Provider | Free Tier | Notes |
|----------|-----------|-------|
| CloudConvert | 10/day | Default provider. |
| Adobe PDF Services | 500/month | Requires `ADOBE_CLIENT_ID` and `ADOBE_CLIENT_SECRET`. |
| ApyHub | 5/day | Synchronous API. |
| Google Drive | Unlimited | Requires service account JSON. See [Google Drive Setup](google-drive-setup.md). |
| Zamzar | 100/month | 1MB file size limit. |
| Gotenberg (self-hosted LibreOffice) | Unlimited | No API key; needs a running service. See [Self-Hosted LibreOffice](#self-hosted-libreoffice-gotenberg). |

### Self-Hosted LibreOffice (Gotenberg)

[Gotenberg](https://gotenberg.dev/) exposes LibreOffice over HTTP, so the
conversion can run on your own machine. It needs no API key, only the base URL
of the service.

```bash
# Run the service
docker run --rm -p 3000:3000 gotenberg/gotenberg:8

# Point the converter at it
export PDF_REMOTE_CONVERTER_LIBREOFFICE_URL=http://localhost:3000

# Convert with it
pdf-remote-converter convert --provider libreoffice input.docx output.pdf
```

The same service with Docker Compose:

```yaml
services:
  gotenberg:
    image: gotenberg/gotenberg:8
    ports:
      - "3000:3000"
    restart: unless-stopped
```

What you get, and what you give up:

- **Free and self-hosted** — no API key, no quota, and the document never
  leaves your machine.
- **Fidelity depends on the installed fonts** — a document that uses a font the
  container does not ship is rendered with a substitute, so the layout can
  differ from the original.
- **No OCR and no LLM** — a scanned document stays a scanned document; only
  LibreOffice's own layout engine is involved.
- **The service must be running** — an unreachable endpoint is reported as an
  unavailable provider, and the failover continues with the next one.

The endpoint defaults to `http://localhost:3000`. The backend joins the
automatic failover chain only once `PDF_REMOTE_CONVERTER_LIBREOFFICE_URL` is
set; selecting it explicitly always works, and then the default endpoint is
used. The endpoint can also be stored in the
[configuration file](configuration.md) as `libreoffice_url` in the `[settings]`
table.

### Failover Behavior

Automatic failover occurs on:

- `QuotaExceededError`
- `RateLimitError`
- `ProviderUnavailableError`

No failover occurs on:

- Authentication errors.
- Invalid file format.
- File too large.

### Quota and Usage

`pdf-remote-converter quota` reports what each provider knows about your
remaining allowance. CloudConvert, Zamzar and Google Drive report live figures;
Adobe and ApyHub expose no usage endpoint, so their free-tier limit is shown
instead. See [Quota and Usage](quota.md) for the details.

### Related

- [Configuration](configuration.md) - Setting up provider API keys.
- [Quota and Usage](quota.md) - Checking the remaining allowance.
- [Troubleshooting](troubleshooting.md) - Common provider issues.
- [Adding a New Provider](../developer-guide/providers.md) - Extend with custom providers.
