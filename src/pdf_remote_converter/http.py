"""HTTP client utilities with caching support."""

from __future__ import annotations

from pathlib import Path

import httpx
from hishel import CacheOptions, SqliteStorage
from hishel.httpx import CacheClient


def create_cached_client(cache_dir: Path | None = None) -> CacheClient:
    """Create a cached HTTP client using hishel and SQLite storage.

    The client follows RFC 9111 with a shared cache and caches POST responses as
    well as GET ones, matching the behaviour the providers rely on.
    """
    resolved_cache_dir = cache_dir or Path("~/.cache/pdf-remote-converter").expanduser()
    resolved_cache_dir.mkdir(parents=True, exist_ok=True)

    storage = SqliteStorage(database_path=resolved_cache_dir / "http_cache.sqlite")
    cache_options = CacheOptions(
        shared=True,
        supported_methods=["GET", "POST"],
    )

    return CacheClient(storage=storage, rfc=cache_options)


def create_uncached_client() -> httpx.Client:
    """Create an HTTP client without caching (for --force flag)."""
    return httpx.Client()


def cache_bypass() -> dict[str, dict[str, float]]:
    """Return request extensions that keep a response out of the cache.

    Hishel stores the response with a zero lifetime, so it is never served from
    the cache and every request goes to the origin. Quota balances must never be
    stale, so quota queries are sent with these extensions.
    """
    return {"caching": {"ttl": 0, "tti": 0}}


def is_from_cache(response: httpx.Response) -> bool:
    """Return whether a response was served from the HTTP cache.

    Hishel records the cache status in the ``caching`` response extension.
    Responses that did not go through a cached client carry no such extension.
    """
    caching = response.extensions.get("caching")
    if not isinstance(caching, dict):
        return False
    return bool(caching.get("from_cache", False))
