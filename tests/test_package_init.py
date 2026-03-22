"""Tests for package __init__ and module initialization."""

from __future__ import annotations


def test_package_exports() -> None:
    """Test that main classes are exported from package root."""
    from pdf_remote_converter import (
        AdobeProvider,
        CloudConvertProvider,
        ConversionResult,
        Converter,
        ZamzarProvider,
        __version__,
        get_provider,
    )

    assert AdobeProvider is not None
    assert CloudConvertProvider is not None
    assert ZamzarProvider is not None
    assert Converter is not None
    assert ConversionResult is not None
    assert get_provider is not None
    assert isinstance(__version__, str)


def test_version_works() -> None:
    """Test __version__ is accessible and is a string."""
    import pdf_remote_converter

    # Should either be actual version or 0.0.0 (dev fallback)
    assert isinstance(pdf_remote_converter.__version__, str)
    # Version should look reasonable
    assert len(pdf_remote_converter.__version__) > 0
