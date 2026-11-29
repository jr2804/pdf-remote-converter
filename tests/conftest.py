"""Pytest configuration and fixtures for PDF Remote Converter."""

from __future__ import annotations

import zipfile
from collections.abc import Callable
from contextlib import redirect_stderr, redirect_stdout
from dataclasses import dataclass, field
from io import StringIO
from pathlib import Path

import httpx
import pytest
from pydantic_settings import BaseSettings, SettingsConfigDict

from pdf_remote_converter.cli.app import app
from pdf_remote_converter.config import ProviderSettings
from pdf_remote_converter.providers.models import ConversionResult, QuotaInfo

_test_dir = Path(__file__).parent


@dataclass
class CliResult:
    """Captured outcome of a CLI invocation.

    Mirrors the parts of Typer's ``CliRunner`` result that this project uses:
    the process exit code and the captured output streams.
    """

    exit_code: int
    stdout: str
    stderr: str


@dataclass
class MockProvider:
    """Simple mock provider for test usage."""

    name: str = "mock"
    supported_formats: set[str] = field(default_factory=lambda: {"docx", "xlsx", "pptx"})
    monthly_quota: int = 100
    quota_remaining: int = 100
    poll_timeout: int = 120
    http_client: httpx.Client = field(default_factory=httpx.Client)

    def convert(self, input_path: Path, output_path: Path) -> ConversionResult:
        """Simulate a conversion by creating an output file."""
        output_path.write_bytes(input_path.read_bytes())
        return ConversionResult(
            output_path=output_path,
            provider=self.name,
            from_cache=False,
            credits_used=1,
        )

    @property
    def max_file_size(self) -> int | None:
        """Return the maximum file size in bytes (no limit for the mock)."""
        return None

    def get_quota(self) -> QuotaInfo:
        """Return the quota the stub was given."""
        return QuotaInfo(provider=self.name, limit=self.monthly_quota, remaining=self.quota_remaining)

    def is_healthy(self) -> bool:
        """Return True when quota remains."""
        return self.quota_remaining > 0


class EnvSettings(BaseSettings):
    """Settings loaded from .env file."""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    cloudconvert_api_key: str | None = None
    adobe_client_id: str | None = None
    adobe_client_secret: str | None = None
    apyhub_api_key: str | None = None
    zamzar_api_key: str | None = None


@pytest.fixture(autouse=True)
def isolated_user_config(tmp_path_factory: pytest.TempPathFactory, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Point the user configuration at a temporary directory.

    Without this the tests would read the configuration file of whoever runs
    them, which makes the results depend on the machine.
    """
    config_home = tmp_path_factory.mktemp("xdg-config")
    monkeypatch.setenv("XDG_CONFIG_HOME", str(config_home))
    return config_home


PROVIDER_ENV_VARS = (
    "CLOUDCONVERT_API_KEY",
    "ADOBE_CLIENT_ID",
    "ADOBE_CLIENT_SECRET",
    "APYHUB_API_KEY",
    "ZAMZAR_API_KEY",
    "GOOGLE_DRIVE_CREDENTIALS",
    "PDF_REMOTE_CONVERTER_API_KEY",
    "PDF_REMOTE_CONVERTER_LIBREOFFICE_URL",
    "PDF_REMOTE_CONVERTER_CACHE_DIR",
    "PDF_REMOTE_CONVERTER_DEFAULT_PROVIDER",
    "PDF_REMOTE_CONVERTER_POLL_TIMEOUT_MIN",
    "PDF_REMOTE_CONVERTER_POLL_TIMEOUT_MAX",
)


@pytest.fixture(autouse=True)
def clean_provider_env(monkeypatch: pytest.MonkeyPatch) -> None:
    """Remove the provider configuration of the machine from the environment.

    The suite must not depend on what the developer has configured: the
    credentials of a live backend live in the environment of the machine (see
    `mise.local.toml`), and a unit test must not see them. Tests that need a
    value set it themselves with `monkeypatch.setenv`.
    """
    for name in PROVIDER_ENV_VARS:
        monkeypatch.delenv(name, raising=False)


@pytest.fixture(scope="session")
def data_dir() -> Path:
    """Return the path to the test data directory."""
    return _test_dir / "data"


@pytest.fixture(scope="session")
def cache_subdir(request: pytest.FixtureRequest, subdir: str) -> Path:
    """Return a subdirectory in the pytest cache directory.

    Can be used by other fixtures to easily get a cache directory.
    """
    return Path(request.config.cache.mkdir(subdir))


@pytest.fixture
def cli() -> Callable[..., CliResult]:
    """Return a helper that runs the CLI and captures its output."""
    return run_cli


def run_cli(*argv: str) -> CliResult:
    """Run the CLI the way a shell would and capture its output.

    Cyclopts has no ``CliRunner`` equivalent, so the app is called directly.
    ``SystemExit`` is caught to recover the exit code the shell would see.
    """
    stdout = StringIO()
    stderr = StringIO()
    exit_code = 0
    with redirect_stdout(stdout), redirect_stderr(stderr):
        try:
            app(list(argv))
        except SystemExit as exc:
            exit_code = exc.code if isinstance(exc.code, int) else 0
    return CliResult(exit_code=exit_code, stdout=stdout.getvalue(), stderr=stderr.getvalue())


@pytest.fixture
def mock_provider() -> MockProvider:
    """Return a mock provider instance."""
    return MockProvider()


@pytest.fixture
def temp_input_file(tmp_path: Path) -> Path:
    """Create a temporary Office file for conversion tests."""
    input_path = tmp_path / "sample.docx"
    input_path.write_text("sample", encoding="utf-8")
    return input_path


@pytest.fixture
def temp_output_dir(tmp_path: Path) -> Path:
    """Return a temporary output directory."""
    output_dir = tmp_path / "output"
    output_dir.mkdir(parents=True, exist_ok=True)
    return output_dir


@pytest.fixture
def provider_settings(cache: pytest.Cache) -> ProviderSettings:
    """Return mocked provider settings for tests."""
    cache_dir = Path(str(cache.mkdir("provider-settings")))
    return ProviderSettings(
        cloudconvert_api_key="cloud-key",
        adobe_client_id=None,
        zamzar_api_key="zamzar-key",
        api_key="generic-key",
        cache_dir=cache_dir,
        default_provider="cloudconvert",
    )


@pytest.fixture
def example_docs(cache: pytest.Cache) -> list[Path]:
    """Download and extract example DOCX files for tests.

    Downloads from 3GPP specs archive if not already cached.
    Returns list of paths to extracted .docx files.
    """
    zip_urls = [
        "https://www.3gpp.org/ftp/Specs/archive/26_series/26.253/26253-j20.zip",  # too large for any provider?
        "https://www.3gpp.org/ftp/Specs/archive/26_series/26.130/26130-j00.zip",
        "https://www.3gpp.org/ftp/Specs/archive/26_series/26.131/26131-j00.zip",
    ]

    examples_dir = Path(str(cache.mkdir("examples")))
    downloads_dir = Path(str(cache.mkdir("downloads")))
    doc_paths: list[Path] = []

    for zip_url in zip_urls:
        # Derive names from URL
        zip_name = Path(zip_url).name
        doc_name = zip_name.replace(".zip", ".docx")
        zip_path = downloads_dir / zip_name
        doc_path = examples_dir / doc_name

        # Skip if already extracted
        if doc_path.exists():
            doc_paths.append(doc_path)
            continue

        # Extract zip if it exists but docx is missing
        if zip_path.exists():
            with zipfile.ZipFile(zip_path, "r") as zf:
                zf.extractall(examples_dir)
            doc_paths.append(doc_path)
            continue

        # Download zip if not present
        with httpx.stream("GET", zip_url, timeout=60.0) as response:
            response.raise_for_status()
            zip_path.write_bytes(response.read())

        with zipfile.ZipFile(zip_path, "r") as zf:
            zf.extractall(examples_dir)

        doc_paths.append(doc_path)

    return doc_paths


@pytest.fixture
def require_env_settings(env_settings: EnvSettings | None) -> EnvSettings:
    """Require env settings to be present, skip test otherwise."""
    if env_settings is None:
        pytest.skip(".env file not found")
    return env_settings


@pytest.fixture
def env_settings() -> EnvSettings | None:
    """Load settings from .env file if it exists, otherwise return None."""
    env_path = Path(".env")
    if not env_path.exists():
        return None
    return EnvSettings()


@pytest.fixture
def converted_dir(cache: pytest.Cache) -> Path:
    """Return cached converted PDFs directory."""
    return Path(str(cache.mkdir("converted")))
