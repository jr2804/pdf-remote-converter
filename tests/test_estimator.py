"""Tests for the timeout estimator module."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

from docx import Document

from pdf_remote_converter.estimator import (
    _LOW_SCORE_THRESHOLD,
    _score_to_timeout,
    estimate_timeout,
)

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _create_docx(
    path: Path,
    *,
    paragraphs: int = 0,
    tables: int = 0,
) -> Path:
    """Create a minimal .docx file with known structure."""
    doc = Document()
    for _ in range(paragraphs):
        doc.add_paragraph("Hello world")
    for _ in range(tables):
        doc.add_table(rows=2, cols=2)
    doc.save(str(path))
    return path


# ---------------------------------------------------------------------------
# _score_to_timeout
# ---------------------------------------------------------------------------


def test_low_score_returns_min() -> None:
    """Score of 0 returns min_timeout."""
    assert _score_to_timeout(0, min_timeout=60, max_timeout=600) == 60


def test_high_score_returns_max() -> None:
    """Very high score returns max_timeout."""
    assert _score_to_timeout(1000, min_timeout=60, max_timeout=600) == 600


def test_at_low_threshold_returns_min() -> None:
    """Score exactly at low threshold returns min_timeout."""
    assert _score_to_timeout(_LOW_SCORE_THRESHOLD, min_timeout=60, max_timeout=600) == 60


def test_interpolation_mid_range() -> None:
    """Score in the middle interpolates between min and max."""
    score = (_LOW_SCORE_THRESHOLD + 500.0) / 2
    result = _score_to_timeout(score, min_timeout=60, max_timeout=600)
    assert 60 < result < 600


def test_custom_range() -> None:
    """Custom min/max range is respected."""
    assert _score_to_timeout(0, min_timeout=10, max_timeout=30) == 10
    assert _score_to_timeout(1000, min_timeout=10, max_timeout=30) == 30


# ---------------------------------------------------------------------------
# _estimate_file_size_timeout (via estimate_timeout for non-docx)
# ---------------------------------------------------------------------------


def test_small_file_returns_min(tmp_path: Path) -> None:
    """Tiny file gets the minimum timeout."""
    small = tmp_path / "small.xlsx"
    small.write_bytes(b"x" * 100)
    result = estimate_timeout(small, min_timeout=60, max_timeout=600)
    assert result == 60


def test_large_file_returns_higher_timeout(tmp_path: Path) -> None:
    """Large file gets a higher timeout than the minimum."""
    large = tmp_path / "large.xlsx"
    large.write_bytes(b"x" * (60 * 1024 * 1024))  # 60 MB
    result = estimate_timeout(large, min_timeout=60, max_timeout=600)
    assert result > 60


def test_huge_file_clamps_to_max(tmp_path: Path) -> None:
    """Very large file is clamped to max timeout."""
    huge = tmp_path / "huge.pptx"
    huge.write_bytes(b"x" * (100 * 1024 * 1024))  # 100 MB
    result = estimate_timeout(huge, min_timeout=60, max_timeout=600)
    assert result == 600


# ---------------------------------------------------------------------------
# _estimate_docx_timeout (via estimate_timeout for .docx)
# ---------------------------------------------------------------------------


def test_minimal_docx_returns_min(tmp_path: Path) -> None:
    """Minimal docx with few paragraphs gets min timeout."""
    docx_path = _create_docx(tmp_path / "minimal.docx", paragraphs=1)
    result = estimate_timeout(docx_path, min_timeout=60, max_timeout=600)
    assert result == 60


def test_many_paragraphs_increases_timeout(tmp_path: Path) -> None:
    """Docx with many paragraphs gets a higher timeout."""
    docx_path = _create_docx(tmp_path / "many_para.docx", paragraphs=5000)
    result = estimate_timeout(docx_path, min_timeout=60, max_timeout=600)
    assert result > 60


def test_many_tables_increases_timeout(tmp_path: Path) -> None:
    """Docx with many tables gets a higher timeout."""
    docx_path = _create_docx(tmp_path / "many_tables.docx", tables=50)
    result = estimate_timeout(docx_path, min_timeout=60, max_timeout=600)
    assert result > 60


def test_mixed_content_increases_timeout(tmp_path: Path) -> None:
    """Docx with paragraphs and tables gets a higher timeout."""
    docx_path = _create_docx(tmp_path / "mixed.docx", paragraphs=2000, tables=20)
    result = estimate_timeout(docx_path, min_timeout=60, max_timeout=600)
    assert result > 60


def test_large_docx_clamps_to_max(tmp_path: Path) -> None:
    """Complex docx is clamped to max timeout."""
    docx_path = _create_docx(tmp_path / "large.docx", paragraphs=10000, tables=100)
    result = estimate_timeout(docx_path, min_timeout=60, max_timeout=600)
    assert result == 600


# ---------------------------------------------------------------------------
# Fallback behavior
# ---------------------------------------------------------------------------


def test_corrupt_docx_falls_back_to_file_size(tmp_path: Path) -> None:
    """Corrupt docx falls back to file-size heuristic without raising."""
    corrupt = tmp_path / "corrupt.docx"
    corrupt.write_bytes(b"not a real docx file at all")
    result = estimate_timeout(corrupt, min_timeout=60, max_timeout=600)
    assert 60 <= result <= 600


def test_docx_import_error_falls_back(tmp_path: Path) -> None:
    """When docx inspection raises, falls back to file-size heuristic."""
    docx_path = _create_docx(tmp_path / "normal.docx", paragraphs=10)
    with patch("pdf_remote_converter.estimator._estimate_docx_timeout", side_effect=ImportError("no docx")):
        result = estimate_timeout(docx_path, min_timeout=60, max_timeout=600)
        assert 60 <= result <= 600


# ---------------------------------------------------------------------------
# Dispatch based on extension
# ---------------------------------------------------------------------------


def test_xlsx_uses_file_size(tmp_path: Path) -> None:
    """Non-docx formats use file-size heuristic."""
    xlsx = tmp_path / "test.xlsx"
    xlsx.write_bytes(b"x" * 100)
    result = estimate_timeout(xlsx, min_timeout=30, max_timeout=300)
    assert result == 30


def test_pptx_uses_file_size(tmp_path: Path) -> None:
    """PPTX files use file-size heuristic."""
    pptx = tmp_path / "test.pptx"
    pptx.write_bytes(b"x" * 100)
    result = estimate_timeout(pptx, min_timeout=30, max_timeout=300)
    assert result == 30


def test_docx_uses_docx_inspection(tmp_path: Path) -> None:
    """DOCX files use python-docx inspection."""
    docx_path = _create_docx(tmp_path / "test.docx", paragraphs=1)
    result = estimate_timeout(docx_path, min_timeout=30, max_timeout=300)
    assert result == 30


def test_doc_extension_uses_file_size(tmp_path: Path) -> None:
    """Legacy .doc extension uses file-size heuristic (not python-docx)."""
    doc = tmp_path / "test.doc"
    doc.write_bytes(b"x" * 100)
    result = estimate_timeout(doc, min_timeout=30, max_timeout=300)
    assert result == 30


def test_case_insensitive_extension(tmp_path: Path) -> None:
    """Uppercase .DOCX extension is still treated as docx."""
    docx_path = _create_docx(tmp_path / "test.DOCX", paragraphs=1)
    result = estimate_timeout(docx_path, min_timeout=30, max_timeout=300)
    assert result == 30
