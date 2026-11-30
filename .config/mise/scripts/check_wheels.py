#!/usr/bin/env python3
"""Check that the dependency set resolves from wheels for every CI target.

The CI matrix installs the newest dependency set on every run, so an upstream
release that ships no wheels for the newest CPython ABI breaks the install
with a cryptic source-build error instead of a clear one. This script resolves
the set with ``--only-binary :all:`` for every target of the matrix and names
the packages that would have to be built from source.

Run it with ``mise check-wheels``.
"""

from __future__ import annotations

import re
import subprocess
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
WORKFLOW = ROOT / ".github" / "workflows" / "ci.yml"
PYPROJECT = ROOT / "pyproject.toml"

# The runner names of the CI matrix and the platform names uv understands.
PLATFORMS = {
    "ubuntu-latest": "linux",
    "macos-latest": "macos",
    "windows-latest": "windows",
}

NO_WHEEL = re.compile(r"Because (\S+) has no usable wheels")


def package_name(requirement: str) -> str:
    """Return the package name of a requirement specifier."""
    return re.split(r"[<>=!~\[; ]", requirement)[0]


def entries(block: str, key: str) -> list[str]:
    """Read the list that follows ``key:`` in a YAML block."""
    lines = block.splitlines()
    start = next(index for index, line in enumerate(lines) if line.strip().startswith(key))
    values = []
    for line in lines[start + 1 :]:
        stripped = line.strip()
        if not stripped:
            continue
        if not stripped.startswith("-"):
            break
        values.append(stripped[1:].strip().strip('"'))
    return values


def matrix_targets(text: str) -> list[tuple[str, str]]:
    """Return the (platform, python version) pairs of the CI matrix."""
    block = text.split("strategy:", 1)[1].split("runs-on:", 1)[0]
    systems = entries(block, "os:")
    versions = entries(block, "python-version:")
    return [
        (PLATFORMS[system], version.removesuffix("-dev"))
        for system in systems
        for version in versions
    ]


def pinned_packages() -> list[str]:
    """Return the packages that ``constraint-dependencies`` holds back."""
    data = tomllib.loads(PYPROJECT.read_text(encoding="utf-8"))
    constraints = data.get("tool", {}).get("uv", {}).get("constraint-dependencies", [])
    names = []
    for constraint in constraints:
        match = re.match(r"([A-Za-z0-9._-]+)", constraint)
        if match:
            names.append(match.group(1))
    return names


def resolve(platform: str, version: str) -> tuple[bool, str, str]:
    """Resolve the dependency set for one target, wheels only."""
    command = [
        "uv",
        "pip",
        "compile",
        str(PYPROJECT),
        "--quiet",
        "--no-header",
        "--no-annotate",
        "--all-extras",
        "--group",
        "dev",
        "--python-platform",
        platform,
        "--python-version",
        version,
        "--only-binary",
        ":all:",
    ]
    done = subprocess.run(command, capture_output=True, text=True, cwd=ROOT, timeout=600, check=False)
    return done.returncode == 0, done.stdout, done.stderr


def main() -> int:
    """Check every CI target and report the packages without a wheel."""
    targets = matrix_targets(WORKFLOW.read_text(encoding="utf-8"))
    pins = pinned_packages()
    print(f"Resolving the dependency set from wheels for {len(targets)} CI targets.\n")

    failures = []
    resolved: dict[str, str] = {}
    for platform, version in targets:
        ok, stdout, stderr = resolve(platform, version)
        label = f"{platform} {version}"
        if ok:
            print(f"  ok    {label}")
            for line in stdout.splitlines():
                name, _, pin_version = line.partition("==")
                if name in pins:
                    resolved[name] = pin_version
        else:
            match = NO_WHEEL.search(stderr)
            reason = (
                f"{package_name(match.group(1))} has no usable wheels"
                if match
                else stderr.strip().splitlines()[-1]
            )
            print(f"  FAIL  {label}: {reason}")
            failures.append(label)

    if resolved:
        print()
        for name, version in resolved.items():
            print(f"  {name} resolves to {version}")

    if failures:
        print(f"\n{len(failures)} of {len(targets)} targets have no wheel for every package.")
        print("Constrain the offending package in [tool.uv] constraint-dependencies")
        print("until an upstream release ships the missing wheels.")
        return 1

    print("\nEvery CI target resolves from wheels.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
