# AGENTS.md — HISTORY

Recorded decisions with git references. Read when relevant to current task.
Acts as simple long-term memory for the project.

## Format

| Date       | Decision   | Rationale   | Git ref          |
| ---------- | ---------- | ----------- | ---------------- |
| 2026-11-29 | CalVer counter is `YYYY.MM.N`, where `N` counts releases within the month | `v2026.11.1` was cut on Nov 29, so `N` is not the day of month. README and `docs/changelog.md` still said `YYYY.MM.DD`; corrected. | 68f75b8, this PR |
| 2026-11-29 | README banner uses a relative `assets/banner.jpg` path | Relative paths render on GitHub. On PyPI the long description is Camo-proxied, which 404s relative image paths — the banner shows broken there. | this PR |

## Guidance

- Record decisions that would be costly to rediscover.
- Note false turns and why they were rejected.
- Link to relevant commits.
- Keep entries brief — enough to reconstruct reasoning.
- When this file grows too large, archive older entries to
  `.agents/history/` and leave a pointer here.
