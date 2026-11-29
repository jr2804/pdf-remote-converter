# AGENTS.md — HISTORY

Recorded decisions with git references. Read when relevant to current task.
Acts as simple long-term memory for the project.

## Format

| Date       | Decision   | Rationale   | Git ref          |
| ---------- | ---------- | ----------- | ---------------- |
| 2026-11-29 | CalVer counter is `YYYY.MM.N`, where `N` counts releases within the month | `v2026.11.1` was cut on Nov 29, so `N` is not the day of month. README and `docs/changelog.md` still said `YYYY.MM.DD`; corrected. | 68f75b8, this PR |
| 2026-11-29 | README banner is referenced by an absolute `raw.githubusercontent.com` URL, not a relative path | PyPI proxies long-description images through Camo, which 404s relative paths but resolves absolute `raw.githubusercontent.com` URLs. The asset still lives at `assets/banner.jpg` in the repo. | this PR |
| 2026-11-29 | Banner artwork names exactly the five wired providers | The first artwork showed Aspose and AnyConv, which are not implemented; the corrected artwork shows CloudConvert, Adobe PDF Services, ApyHub, Google Drive and Zamzar. | this PR |

## Guidance

- Record decisions that would be costly to rediscover.
- Note false turns and why they were rejected.
- Link to relevant commits.
- Keep entries brief — enough to reconstruct reasoning.
- When this file grows too large, archive older entries to
  `.agents/history/` and leave a pointer here.
