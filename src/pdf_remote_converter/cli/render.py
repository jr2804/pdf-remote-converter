"""Rendering helpers for CLI output."""

from __future__ import annotations

from pdf_remote_converter.providers.models import QuotaInfo

QUOTA_COLUMNS = ("PROVIDER", "LIMIT", "REMAINING", "USED", "UNIT", "SOURCE")


def format_quota_table(reports: list[QuotaInfo]) -> str:
    """Render quota reports as an aligned table with a detail line per provider.

    Args:
        reports: Quota reports to render.

    Returns:
        The formatted table.
    """
    headers = QUOTA_COLUMNS
    rows = [
        (
            report.provider,
            _format_number(report.limit),
            _format_number(report.remaining),
            _format_number(report.used),
            report.unit,
            report.source.value,
        )
        for report in reports
    ]

    widths = [max(len(str(cell)) for cell in column) for column in zip(headers, *rows, strict=False)]

    lines = ["  ".join(header.ljust(width) for header, width in zip(headers, widths, strict=False)).rstrip()]
    for row, report in zip(rows, reports, strict=False):
        lines.append("  ".join(str(cell).ljust(width) for cell, width in zip(row, widths, strict=False)).rstrip())
        if report.detail:
            lines.append(f"  {report.detail}")
        for key, value in report.extras:
            lines.append(f"  {key}: {value}")
    return "\n".join(lines)


def _format_number(value: int | None) -> str:
    """Return a display string for an optional number."""
    return "unknown" if value is None else str(value)


def quota_to_dict(report: QuotaInfo) -> dict[str, object]:
    """Convert a quota report into a JSON-serializable dictionary."""
    return {
        "provider": report.provider,
        "limit": report.limit,
        "remaining": report.remaining,
        "used": report.used,
        "unit": report.unit,
        "source": report.source.value,
        "detail": report.detail,
        "extras": dict(report.extras),
    }
