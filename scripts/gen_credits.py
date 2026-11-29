#!/usr/bin/env python3
"""Script to generate credits from pyproject.toml dependencies."""

from __future__ import annotations

import re
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent if "__file__" in globals() else Path.cwd()


def load_credits() -> str:
    """Load credits from pyproject.toml."""
    pyproject = ROOT / "pyproject.toml"
    with pyproject.open("rb") as f:
        data = tomllib.load(f)

    project = data.get("project", {})
    dev_group = data.get("dependency-groups", {}).get("dev", [])

    lines = [
        "# Credits",
        "",
        "This project relies on the contributions of many open-source packages.",
        "",
        *_format_group("Runtime dependencies", project.get("dependencies", [])),
        *_format_group("Development dependencies", dev_group),
    ]
    return "\n".join(lines).rstrip()


def _format_group(title: str, deps: list[object]) -> list[str]:
    """Render one dependency group as a Markdown list."""
    lines = [f"## {title}", ""]
    for dep in deps:
        if isinstance(dep, str) and not dep.startswith(("-", "#")):
            pkg = _package_name(dep)
            lines.append(f"- [{pkg}](https://pypi.org/project/{pkg}/)")
    lines.append("")
    return lines


def _package_name(dep: str) -> str:
    """Extract the bare PyPI package name from a dependency specifier."""
    match = re.match(r"^[A-Za-z0-9._-]+", dep.strip())
    return match.group(0) if match else dep.strip()


if __name__ == "__main__" or "__file__" not in globals():
    print(load_credits())
