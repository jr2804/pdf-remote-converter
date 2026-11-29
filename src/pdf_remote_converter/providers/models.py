"""Provider data models."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path


class QuotaSource(StrEnum):
    """Where a quota figure came from.

    Attributes:
        REMOTE: The provider API reported live figures.
        STATIC: The provider exposes no usage endpoint; the documented
            free-tier limit is reported instead.
        UNAVAILABLE: The provider has no quota concept at all.
    """

    REMOTE = "remote"
    STATIC = "static"
    UNAVAILABLE = "unavailable"


@dataclass(frozen=True, slots=True)
class ConversionResult:
    """Represents the result of a conversion operation."""

    output_path: Path
    provider: str
    from_cache: bool
    credits_used: int


@dataclass(frozen=True, slots=True)
class QuotaInfo:
    """Quota and usage information for a single provider.

    Attributes:
        provider: Provider name.
        limit: Total allowance, or None when unknown.
        remaining: Remaining allowance, or None when unknown.
        unit: Unit the figures are counted in ("conversions", "credits", "bytes").
        source: Whether the figures are live, static, or unavailable.
        detail: Human-readable note, e.g. the plan name or the reason the
            figures could not be retrieved.
        extras: Additional provider-specific figures, e.g. a rate-limit window.
    """

    provider: str
    limit: int | None = None
    remaining: int | None = None
    unit: str = "conversions"
    source: QuotaSource = QuotaSource.STATIC
    detail: str | None = None
    extras: tuple[tuple[str, str], ...] = ()

    @property
    def used(self) -> int | None:
        """Return the consumed allowance, or None when it cannot be derived."""
        if self.limit is None or self.remaining is None:
            return None
        return max(self.limit - self.remaining, 0)
