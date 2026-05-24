"""Integration tests for actual API calls to providers.

These tests are skipped if .env file is not present or required API keys are missing.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from pdf_remote_converter.providers.adobe import AdobeProvider
from pdf_remote_converter.providers.apyhub import ApyHubProvider
from pdf_remote_converter.providers.cloudconvert import CloudConvertProvider
from pdf_remote_converter.providers.zamzar import ZamzarProvider
from tests.conftest import EnvSettings


@pytest.mark.integration
def test_cloudconvert_live_conversion(
    require_env_settings: EnvSettings,
    example_docs: list[Path],
    converted_dir: Path,
) -> None:
    """Test actual CloudConvert API conversion."""
    if not require_env_settings.cloudconvert_api_key:
        pytest.skip("CLOUDCONVERT_API_KEY not set")

    if not example_docs:
        pytest.skip("No example documents available")

    provider_dir = converted_dir / "cloudconvert"
    provider_dir.mkdir(parents=True, exist_ok=True)

    # Check if all outputs already exist
    all_exist = all((provider_dir / f"{doc.stem}.pdf").exists() for doc in example_docs)
    if all_exist:
        pytest.skip("All CloudConvert outputs already exist, skipping API calls")

    provider = CloudConvertProvider(api_key=require_env_settings.cloudconvert_api_key)

    for input_path in example_docs:
        output_path = provider_dir / f"{input_path.stem}.pdf"
        if output_path.exists():
            continue

        result = provider.convert(input_path, output_path)

        assert output_path.exists()
        assert output_path.stat().st_size > 0
        assert result.provider == "cloudconvert"
        assert result.credits_used >= 1


@pytest.mark.integration
def test_adobe_live_conversion(
    require_env_settings: EnvSettings,
    example_docs: list[Path],
    converted_dir: Path,
) -> None:
    """Test actual Adobe PDF Services API conversion."""
    if not require_env_settings.adobe_client_id or not require_env_settings.adobe_client_secret:
        pytest.skip("Adobe credentials not set (ADOBE_CLIENT_ID, ADOBE_CLIENT_SECRET)")

    if not example_docs:
        pytest.skip("No example documents available")

    provider_dir = converted_dir / "adobe"
    provider_dir.mkdir(parents=True, exist_ok=True)

    # Check if all outputs already exist
    all_exist = all((provider_dir / f"{doc.stem}.pdf").exists() for doc in example_docs)
    if all_exist:
        pytest.skip("All Adobe outputs already exist, skipping API calls")

    provider = AdobeProvider(
        client_id=require_env_settings.adobe_client_id,
        client_secret=require_env_settings.adobe_client_secret,
    )

    for input_path in example_docs:
        output_path = provider_dir / f"{input_path.stem}.pdf"
        if output_path.exists():
            continue

        result = provider.convert(input_path, output_path)

        assert output_path.exists()
        assert output_path.stat().st_size > 0
        assert result.provider == "adobe"
        assert result.credits_used >= 1


@pytest.mark.integration
def test_zamzar_live_conversion(
    require_env_settings: EnvSettings,
    example_docs: list[Path],
    converted_dir: Path,
) -> None:
    """Test actual Zamzar API conversion."""
    if not require_env_settings.zamzar_api_key:
        pytest.skip("ZAMZAR_API_KEY not set")

    if not example_docs:
        pytest.skip("No example documents available")

    provider_dir = converted_dir / "zamzar"
    provider_dir.mkdir(parents=True, exist_ok=True)

    # Filter out files larger than Zamzar's 1MB limit
    small_docs = [doc for doc in example_docs if doc.stat().st_size <= 1024 * 1024]
    if not small_docs:
        pytest.skip("All example documents exceed Zamzar's 1MB file size limit")

    # Check if all outputs already exist
    all_exist = all((provider_dir / f"{doc.stem}.pdf").exists() for doc in small_docs)
    if all_exist:
        pytest.skip("All Zamzar outputs already exist, skipping API calls")

    provider = ZamzarProvider(api_key=require_env_settings.zamzar_api_key)

    for input_path in small_docs:
        output_path = provider_dir / f"{input_path.stem}.pdf"
        if output_path.exists():
            continue

        result = provider.convert(input_path, output_path)

        assert output_path.exists()
        assert output_path.stat().st_size > 0
        assert result.provider == "zamzar"
        assert result.credits_used >= 1


@pytest.mark.integration
def test_apyhub_live_conversion(
    require_env_settings: EnvSettings,
    example_docs: list[Path],
    converted_dir: Path,
) -> None:
    """Test actual ApyHub API conversion."""
    if not require_env_settings.apyhub_api_key:
        pytest.skip("APYHUB_API_KEY not set")

    if not example_docs:
        pytest.skip("No example documents available")

    provider_dir = converted_dir / "apyhub"
    provider_dir.mkdir(parents=True, exist_ok=True)

    # Check if all outputs already exist
    all_exist = all((provider_dir / f"{doc.stem}.pdf").exists() for doc in example_docs)
    if all_exist:
        pytest.skip("All ApyHub outputs already exist, skipping API calls")

    provider = ApyHubProvider(api_key=require_env_settings.apyhub_api_key)

    for input_path in example_docs:
        output_path = provider_dir / f"{input_path.stem}.pdf"
        if output_path.exists():
            continue

        result = provider.convert(input_path, output_path)

        assert output_path.exists()
        assert output_path.stat().st_size > 0
        assert result.provider == "apyhub"
        assert result.credits_used >= 1
