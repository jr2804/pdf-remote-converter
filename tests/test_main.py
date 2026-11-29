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
    )

    assert result.returncode == 0
    assert "convert" in result.stdout.lower() or "help" in result.stdout.lower()
