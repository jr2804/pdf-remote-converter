"""HTTP client utilities with caching support."""

from __future__ import annotations

from pathlib import Path

from hishel import CacheOptions, Controller, SpecificationPolicy
from hishel.httpx import SyncCacheClient
from hishel.storages import SyncSqliteStorage


def create_cached_client(cache_dir: Path | None = None) -> SyncCacheClient:
    """Create a cached HTTP client using hishel and SQLite storage."""
    resolved_cache_dir = cache_dir or Path("~/.cache/pdf-remote-converter").expanduser()
    resolved_cache_dir.mkdir(parents=True, exist_ok=True)

    controller = Controller(
        cacheable_methods=["GET", "POST"],
        cacheable_status_codes=[200, 201],
    )
    policy = SpecificationPolicy(cache_options=CacheOptions(always_cache=True))
    storage = SyncSqliteStorage(resolved_cache_dir / "http_cache.sqlite")

    return SyncCacheClient(storage=storage, controller=controller, policy=policy)
