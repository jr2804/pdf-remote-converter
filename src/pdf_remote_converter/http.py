"""HTTP client utilities with caching support."""

from __future__ import annotations

from pathlib import Path

import httpx
from hishel import CacheOptions, SpecificationPolicy, SyncSqliteStorage
from hishel.httpx import SyncCacheClient


def create_cached_client(cache_dir: Path | None = None) -> SyncCacheClient:
    """Create a cached HTTP client using hishel and SQLite storage."""
    resolved_cache_dir = cache_dir or Path("~/.cache/pdf-remote-converter").expanduser()
    resolved_cache_dir.mkdir(parents=True, exist_ok=True)

    policy = SpecificationPolicy(
        cache_options=CacheOptions(
            shared=True,
            supported_methods=["GET", "POST"],
        )
    )
    storage = SyncSqliteStorage(database_path=resolved_cache_dir / "http_cache.sqlite")

    return SyncCacheClient(storage=storage, policy=policy)


def create_uncached_client() -> httpx.Client:
    """Create an HTTP client without caching (for --force flag)."""
    return httpx.Client()
