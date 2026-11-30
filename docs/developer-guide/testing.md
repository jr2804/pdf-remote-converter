---
title: Testing
---

## Testing

### Test Guidelines

- **Coverage**: 100% test coverage is required (`fail_under = 100` in `[tool.coverage.report]` in `pyproject.toml`).
- **Framework**: Use `pytest`.
- **Fixtures**: Leverage `tests/conftest.py` for common fixtures.
- **Mocking**: Use `pytest.Monkeypatch` for environment variables and `pytest.LogCaptureFixture` for logs.

### Running Tests

The project runs its tasks through [mise](https://mise.jdx.dev/): `mise test` is
`pytest` with coverage, `mise all` runs the full quality gate.

#### Run All Tests

```bash
mise test
# or: uv run pytest tests/ -v
```

#### Run a Single Test File

```bash
uv run pytest tests/test_config.py -v
```

#### Run a Single Test Function

```bash
uv run pytest tests/test_config.py::test_adobe_requires_both_credentials -v
```

#### Run Tests with Coverage

```bash
uv run pytest tests/ -v --cov=pdf_remote_converter --cov-report=term-missing
```

#### Run the Live Backends

The tests that talk to a real service are marked `integration`. They need the
credentials of the provider they call, which are read from the environment.
Put them in `mise.local.toml`, a local configuration file in the root of the
repository: it is gitignored, so the credentials stay on the machine, and mise
exports its `[env]` variables into every task, so the tests see them.

```toml
# mise.local.toml
[env]
CLOUDCONVERT_API_KEY = "your_api_key"
ZAMZAR_API_KEY = "your_api_key"
```

```bash
mise exec -- uv run pytest -m integration -v
```

Only the variables that are listed are exported, so keep the providers you do
not use out of the file: an empty value counts as "set" and would shadow the
configuration file.

### Dependency Wheels

The CI matrix installs the newest dependency set on every run, so a release
that ships no wheels for the newest CPython ABI breaks the install: uv falls
back to a source build, which needs libxml2 headers the runners do not have.
`mise check-wheels` resolves the dependency set from wheels only for every
target of the matrix and names the packages that would need a source build.

```bash
mise check-wheels
```

Run it after every change to the dependencies. A package that fails the check
is held back in `[tool.uv] constraint-dependencies` in `pyproject.toml` until
an upstream release ships the missing wheels; the ceiling is the last version
with wheels for every target.

### Writing Tests

#### Example Test

```python
import pytest
from pdf_remote_converter.providers.cloudconvert import CloudConvertProvider


def test_cloudconvert_provider_quota():
    provider = CloudConvertProvider(api_key="test_key")
    assert provider.quota_remaining == 10
```

#### Mocking Environment Variables

```python
import os
import pytest


def test_config_loading(monkeypatch):
    monkeypatch.setenv("CLOUDCONVERT_API_KEY", "test_key")
    from pdf_remote_converter.config import Config
    config = Config()
    assert config.cloudconvert_api_key == "test_key"
```

#### Testing Logs

```python
import logging


def test_logging(caplog):
    with caplog.at_level(logging.INFO):
        logging.getLogger().info("Test log")
        assert "Test log" in caplog.text
```

### Related

- [Code Style](code-style.md) - Coding conventions and standards.
- [Contributing](../contributing.md) - How to submit your changes.
