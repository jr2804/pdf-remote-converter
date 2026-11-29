"""Tests for the HTTP client factory helpers."""

from __future__ import annotations

from pathlib import Path

import httpx

from pdf_remote_converter.http import create_cached_client, create_uncached_client


def test_create_uncached_client_returns_plain_client() -> None:
    """Ensure the uncached client is a plain httpx client without caching."""
    client = create_uncached_client()

    try:
        assert isinstance(client, httpx.Client)
        assert not hasattr(client, "storage")
    finally:
        client.close()


def test_create_cached_client_creates_cache_directory(tmp_path: Path) -> None:
    """Ensure the cached client creates the requested cache directory."""
    cache_dir = tmp_path / "cache"

    client = create_cached_client(cache_dir=cache_dir)

    assert cache_dir.is_dir()
    assert isinstance(client, httpx.Client)
    client.close()
