# AGENTS.md — ONBOARDING

Read this when starting a new session. After first read, only revisit when
project structure or tooling changes significantly.

## Project

Converts MS Office documents (Word, Excel, Powerpoint) to PDF via API providers/remote access. Supported providers offer a generous free tier. Full docs at `README.md` or `docs/`.

## Quick start

```bash
mise dev        # install dependencies (uv sync -U --dev --all-extras --all-groups)
mise test       # run pytest with coverage (100% gate)
mise lint       # ruff check --fix
mise typecheck  # ty (static type check)
mise spell      # codespell
mise format     # ruff format + ruff isort + pyreorder
mise format-md  # rumdl over Markdown
mise docs       # build the Zensical documentation
mise all        # test + lint + spell + format + format-md + docs
```

## Entry points (read these first)

| File / Section | Why |
| -------------- | --- |
| `AGENTS.md` | Root rail — rules + `.agents/` index |
| `.agents/POLICIES.md` | Boundaries, priorities, verification |
| `.agents/FILES.md` | Source-of-truth locations for this package |
| `pyproject.toml` | Dependencies, pytest config, build backend |
| `.copier-answers.yml` | Template answers (regenerated on `copier update`) |

## Layout

- **`src/pdf_remote_converter/`** — primary package source (src layout)
- **`tests/`** — pytest suite (100% coverage gate)
- **`src/pdf_remote_converter/cli/`** — Cyclopts CLI
- **`docs/`** — Zensical / MkDocs Material documentation
- **`.config/mise/`** — task runner config (`config.toml` + `conf.d/` fragments)

## Where to dig deeper

- `docs/` — user-facing documentation
- `.agents/HISTORY.md` — past decisions and rationale
- Source-tree AGENTS.md files — local contracts for each area

## Available tools

If MCP dev-features are enabled (`include_mcp_tasks`), the following may be
available after running `mise run add-mcp-servers <agent>` and `mise run
add-skills`:

- **repowise** — architecture overview, risk, health scores, change-risk
- **codegraph** — symbol search, call graphs, dependency maps
- **grepai** — semantic code search by meaning, not text
- **bd / beads** — distributed issue tracker (if `tracking` skill category enabled)
- Various slop/dead-code detectors (see `.config/mise/conf.d/skills.toml`)
