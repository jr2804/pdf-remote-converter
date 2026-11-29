"""Tests for the HTTP client factory helpers."""

from __future__ import annotations

import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import override

import httpx

from pdf_remote_converter.http import create_cached_client, create_uncached_client, is_from_cache


class _CountingHandler(BaseHTTPRequestHandler):
    """Minimal JSON endpoint that counts how many requests reached it."""

    request_count = 0
    post_count = 0

    def do_GET(self) -> None:
        """Answer a GET with a cacheable JSON body."""
        type(self).request_count += 1
        self._respond(b'{"ok": true}')

    def do_POST(self) -> None:
        """Answer a POST with a cacheable JSON body."""
        type(self).post_count += 1
        self._respond(b'{"ok": true}')

    @override
    def log_message(self, format: str, *args: object) -> None:
        """Silence the default request log on stderr."""
        return

    def _respond(self, body: bytes) -> None:
        """Send a cacheable JSON response."""
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "max-age=600")
        self.end_headers()
        self.wfile.write(body)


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


def test_cached_client_serves_repeated_get_from_cache(tmp_path: Path) -> None:
    """Ensure a repeated GET is served from the cache instead of the server."""
    server = ThreadingHTTPServer(("127.0.0.1", 0), _CountingHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    url = f"http://127.0.0.1:{server.server_address[1]}/convert"

    try:
        client = create_cached_client(cache_dir=tmp_path / "cache")
        try:
            first = client.get(url)
            second = client.get(url)
        finally:
            client.close()
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)

    assert first.status_code == 200
    assert second.status_code == 200
    assert is_from_cache(first) is False
    assert is_from_cache(second) is True
    assert _CountingHandler.request_count == 1


def test_cached_client_writes_post_through_to_origin(tmp_path: Path) -> None:
    """Ensure a POST is always sent to the origin, per RFC 9111 unsafe-method rules."""
    server = ThreadingHTTPServer(("127.0.0.1", 0), _CountingHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    url = f"http://127.0.0.1:{server.server_address[1]}/convert"

    try:
        client = create_cached_client(cache_dir=tmp_path / "cache")
        try:
            first = client.post(url, json={"input": "document.docx"})
            second = client.post(url, json={"input": "document.docx"})
        finally:
            client.close()
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)

    assert first.status_code == 200
    assert second.status_code == 200
    assert is_from_cache(first) is False
    assert is_from_cache(second) is False
    assert _CountingHandler.post_count == 2


def test_is_from_cache_is_false_without_caching_extension() -> None:
    """Ensure responses without a caching extension are reported as not cached."""
    response = httpx.Response(200, request=httpx.Request("GET", "https://example.com"))

    assert is_from_cache(response) is False
