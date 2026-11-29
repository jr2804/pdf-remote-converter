---
title: Quickstart
---

## Quickstart

### Convert a Document to PDF

```bash
pdf-remote-converter convert input.docx output.pdf
```

The first provider of the fallback chain that is ready to use takes the job;
see [Configuration](configuration.md) for how a provider is set up.

#### Supported Input Formats

| Format | Extensions |
|--------|------------|
| Word | `.doc`, `.docx` |
| Excel | `.xls`, `.xlsx` |
| PowerPoint | `.ppt`, `.pptx` |
| OpenDocument (self-hosted backend only) | `.odt`, `.ods`, `.odp` |

### Use a Specific Provider

```bash
pdf-remote-converter convert input.docx output.pdf --provider adobe
```

### Configure the Tool

Credentials come from the environment, from a configuration file, or from the
secret store — whichever is set first. The `config` commands read and write the
file and the store:

```bash
pdf-remote-converter config path                    # where the configuration file lives
pdf-remote-converter config list                    # every value; secrets show as (set)
pdf-remote-converter config set CLOUDCONVERT_API_KEY # prompted, without echo
```

### Check the Remaining Quota

```bash
pdf-remote-converter quota
```

### Enable Verbose Logging

```bash
pdf-remote-converter convert input.docx output.pdf --verbose
```

### View Help

```bash
pdf-remote-converter --help
```

### Next Steps

- [CLI Reference](cli.md) - Explore all available commands and options.
- [Configuration](configuration.md) - Set up the providers and the secret store.
- [Supported Providers](providers.md) - Learn about provider quotas and limitations.
