"""Tests for __main__ module entry point."""

from __future__ import annotations

import subprocess
import sys


def test_main_entry_point() -> None:
    """Test __main__ module can be executed via python -m."""
    result = subprocess.run(
        [sys.executable, "-m", "pdf_remote_converter", "--help"],
        capture_output=True,
        text=True,
        check=False,
        timeout=30,
        # The help output contains box-drawing characters. Decode as UTF-8
        # explicitly: the default (locale) codec is cp1252 on Windows runners
        # and raises UnicodeDecodeError on those bytes.
        encoding="utf-8",
        errors="replace",
    )

    assert result.returncode == 0
    assert "convert" in result.stdout.lower() or "help" in result.stdout.lower()
