---
title: Contributing
---

## Contributing

Contributions are welcome! Here's how you can help.

### Development Setup

```bash
# Clone the repository
git clone https://github.com/jr2804/pdf-remote-converter.git
cd pdf-remote-converter

# Install the pinned tool versions (ruff, ty, rumdl, pyreorder, ...).
# Node.js and Bun are expected on PATH; add them to mise.local.toml or run
# `mise use -g node` / `mise use -g bun` if you want mise to manage them.
# then sync the dev dependencies declared in pyproject.toml.
# (mise install is the mise command that installs the tool versions in
# .config/mise/config.toml; it is NOT a task — `mise dev` is the task that
# syncs Python dev deps.)
mise install
uv sync --dev
# or: mise dev    # composite task that runs `uv sync -U --dev --all-extras --all-groups`
```

### Running Tests

```bash
mise test          # pytest with coverage
```

### Code Quality

```bash
# The single command a contributor should run before opening a PR:
mise all           # runs test, lint, spell, format, format-md, docs

# Individual steps (use these while iterating):
mise lint          # ruff check --fix
mise spell         # codespell
mise typecheck     # static type check (ty)
mise format        # ruff format + ruff check --select I + pyreorder run
mise format-md     # rumdl over Markdown
mise bump          # uv-bump, then uv sync -U --dev --all-extras --all-groups
mise docs          # build the Zensical documentation
```

### Committing

The project works on `main`: there are no feature branches and no pull requests.

1. Fork the repository and clone your fork.
2. Make your change.
3. Bump the version in `pyproject.toml` (`YYYY.MM.N`, where `N` counts the
   releases within the month) — every push to `main` cuts a release, and an
   unchanged version is skipped.
4. Run the quality gates (`mise all`).
5. Commit (`git commit -m 'Add amazing feature'`) and push to `main`
   (`git push origin main`).

The release workflow tags the version, publishes the package to PyPI and
mirrors the branch to the 3GPP Forge. See [Releases](developer-guide/releases.md)
for the details.

### Code Style and Testing

- [Code Style](developer-guide/code-style.md) - the conventions the code follows.
- [Testing](developer-guide/testing.md) - how the suite is written; coverage is
  enforced at 100%.
