"""Estimate conversion timeout based on document complexity.

For .docx files, uses python-docx to inspect paragraph, table, and image counts.
For other formats, falls back to a file-size heuristic.
"""

from __future__ import annotations

import logging
from pathlib import Path

from docx import Document

logger = logging.getLogger(__name__)

# Complexity score thresholds for linear interpolation.
# A score at or below LOW_THRESHOLD maps to min_timeout.
# A score at or above HIGH_THRESHOLD maps to max_timeout.
_LOW_SCORE_THRESHOLD = 10.0
_HIGH_SCORE_THRESHOLD = 500.0


def estimate_timeout(
    input_path: Path,
    *,
    min_timeout: int = 60,
    max_timeout: int = 600,
) -> int:
    """Estimate a conversion timeout based on the input document.

    For .docx files, inspects document structure via python-docx.
    For all other formats, uses a file-size heuristic.

    Args:
        input_path: Path to the input Office document.
        min_timeout: Minimum timeout in seconds.
        max_timeout: Maximum timeout in seconds.

    Returns:
        Estimated timeout in seconds, clamped to [min_timeout, max_timeout].
    """
    if input_path.suffix.lower() == ".docx":
        try:
            return _estimate_docx_timeout(input_path, min_timeout=min_timeout, max_timeout=max_timeout)
        except Exception:
            logger.debug("python-docx inspection failed for %s, falling back to file-size heuristic", input_path)
    return _estimate_file_size_timeout(input_path, min_timeout=min_timeout, max_timeout=max_timeout)


def _estimate_docx_timeout(input_path: Path, *, min_timeout: int, max_timeout: int) -> int:
    """Estimate timeout by inspecting docx structure with python-docx."""
    document = Document(str(input_path))
    paragraph_count = len(document.paragraphs)
    table_count = len(document.tables)
    inline_shape_count = len(document.inline_shapes)
    file_size_mb = input_path.stat().st_size / (1024 * 1024)

    score = file_size_mb * 10 + paragraph_count * 0.1 + table_count * 20 + inline_shape_count * 5
    logger.debug(
        "DOCX complexity: %.1f MB, %d paragraphs, %d tables, %d shapes → score %.1f",
        file_size_mb,
        paragraph_count,
        table_count,
        inline_shape_count,
        score,
    )
    return _score_to_timeout(score, min_timeout=min_timeout, max_timeout=max_timeout)


def _estimate_file_size_timeout(input_path: Path, *, min_timeout: int, max_timeout: int) -> int:
    """Estimate timeout based solely on file size."""
    file_size_mb = input_path.stat().st_size / (1024 * 1024)
    # Treat file size directly as the complexity score.
    # 1 MB ≈ score 1, which maps near min_timeout.
    # Heavier files scale up linearly.
    score = file_size_mb * 10
    logger.debug("File-size heuristic: %.1f MB → score %.1f", file_size_mb, score)
    return _score_to_timeout(score, min_timeout=min_timeout, max_timeout=max_timeout)


def _score_to_timeout(score: float, *, min_timeout: int, max_timeout: int) -> int:
    """Map a complexity score to a timeout via linear interpolation.

    Scores below _LOW_SCORE_THRESHOLD return min_timeout.
    Scores above _HIGH_SCORE_THRESHOLD return max_timeout.
    Between, linearly interpolate.
    """
    if score <= _LOW_SCORE_THRESHOLD:
        return min_timeout
    if score >= _HIGH_SCORE_THRESHOLD:
        return max_timeout
    fraction = (score - _LOW_SCORE_THRESHOLD) / (_HIGH_SCORE_THRESHOLD - _LOW_SCORE_THRESHOLD)
    return int(min_timeout + fraction * (max_timeout - min_timeout))
