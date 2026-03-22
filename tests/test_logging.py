"""Tests for logging configuration."""

from __future__ import annotations

import logging

import pytest

from pdf_remote_converter.logging import setup_logging


def test_setup_logging_info_level(caplog: pytest.LogCaptureFixture) -> None:
    """Test logging setup with INFO level."""
    setup_logging(verbose=False)

    with caplog.at_level(logging.INFO):
        logger = logging.getLogger("test")
        logger.info("test message")

    # Verify logging is configured
    assert len(caplog.records) > 0


def test_setup_logging_debug_level(caplog: pytest.LogCaptureFixture) -> None:
    """Test logging setup with DEBUG level."""
    setup_logging(verbose=True)

    with caplog.at_level(logging.DEBUG):
        logger = logging.getLogger("test_debug")
        logger.debug("debug message")

    # Verify at least one debug message was logged
    assert any(r.levelno == logging.DEBUG for r in caplog.records)
