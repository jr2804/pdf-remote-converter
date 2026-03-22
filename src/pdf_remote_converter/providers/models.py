"""Provider data models."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True, slots=True)
class ConversionResult:
    """Represents the result of a conversion operation."""

    output_path: Path
    provider: str
    from_cache: bool
    credits_used: int
