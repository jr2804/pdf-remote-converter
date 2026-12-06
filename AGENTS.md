# PDF Remote Converter

Converts MS Office documents (Word, Excel, Powerpoint) to PDF via API providers/remote access. Supported providers offer a generous free tier.

## DOX — self-documenting AGENTS.md hierarchy

### Core Contract

- AGENTS.md files are binding work contracts for their subtrees.
- Work products, source materials, instructions, records, assets, and durable docs
  must stay understandable from the nearest applicable AGENTS.md plus every parent
  AGENTS.md above it.
- Do not duplicate/repeat rules declared elsewhere in the DOX tree (parent, child,
  sibling, or `.agents/`). See **DOX authoring** in `.agents/POLICIES.md`.

### Read Before Editing

1. Read the root AGENTS.md.
2. Identify every file or folder you expect to touch.
3. Walk from the repository root to each target path.
4. Read every AGENTS.md found along each route.
5. If a parent AGENTS.md lists a child AGENTS.md whose scope contains the path,
   read that child and continue from there.
6. Use the nearest AGENTS.md as the local contract and parent docs for repo-wide rules.
7. If docs conflict, the closer doc controls local work details, but no child doc may
   weaken DOX.

Do not rely on memory. Re-read the applicable DOX chain in the current session before editing.

### Update After Editing

Every meaningful change requires a DOX pass before the task is done.

Update the closest owning AGENTS.md when a change affects:

- purpose, scope, ownership, or responsibilities
- durable structure, contracts, workflows, or operating rules
- required inputs, outputs, permissions, constraints, side effects, or artifacts
- user preferences about behavior, communication, process, organization, or quality
- AGENTS.md creation, deletion, move, rename, or index contents

Update parent docs when parent-level structure, ownership, workflow, or child index
changes. Update child docs when parent changes alter local rules. Remove stale or
contradictory text immediately. Small edits that do not change behavior or contracts
may leave docs unchanged, but the DOX pass still must happen.

### Hierarchy

- Root AGENTS.md is the DOX rail: project-wide instructions, global preferences,
  durable workflow rules, and the top-level Child DOX Index.
- Child AGENTS.md files own domain-specific instructions and their own Child DOX Index.
- Each parent explains what its direct children cover and what stays owned by the parent.
- The closer a doc is to the work, the more specific and practical it must be.

### Child Doc Shape

Create a child AGENTS.md when a folder becomes a durable boundary with its own purpose,
rules, responsibilities, workflow, materials, or quality standards. Default section order:

1. Purpose
2. Ownership
3. Local Contracts
4. Work Guidance
5. Verification
6. Child DOX Index

### Style

Authoring rules live in **DOX authoring** (`.agents/POLICIES.md`) — tier assignment,
reference-don't-restate, rule-first rationale, size budget. Apply them on every DOX
change. Summary:

- A rule lives in the **highest tier that fully applies**; when unsure,
  `.agents/POLICIES.md`.
- Reference, don't restate — one canonical home, pointer lines everywhere else.
- Keep docs concise, current, and operational. Document stable contracts, not diary
  entries.

## .agents/ files — demand-loaded, not always injected

| File             | Load when                   | Purpose                                         |
| ---------------- | --------------------------- | ----------------------------------------------- |
| `ONBOARDING.md`  | New session (first time)    | Project orientation, entry points               |
| `POLICIES.md`    | Always                      | Boundaries, priorities, verification, checklist |
| `FILES.md`       | Touching files or config    | Path constants, source-of-truth locations       |
| `HISTORY.md`     | Background (past decisions) | Recorded decisions with git refs                |
| `MAINTENANCE.md` | Changing `.agents/`         | How to keep DOX files current                   |
| `plans/`         | Working on a feature        | Implementation plans (gitignored)               |
| `history/`       | Background (overflow)       | Archived decisions and completed plans          |

## Project rules

_Always-injected_ — keep minimal. Everything else → `.agents/` files.

1. **CLI framework is Cyclopts, not Typer.** `src/pdf_remote_converter/cli/commands.py` holds plain
   command functions (no `@app.command` decorators, no import of `app`); `cli/app.py` registers them.
   Options are keyword-only parameters (`*`); positionals are positional-only (`/`). `typer` is gone — do not re-add it.
2. **Provider preference order is a configurable chain.** The default is CloudConvert → Adobe → ApyHub →
   Google Drive → Zamzar → LibreOffice (`PROVIDERS` in `src/pdf_remote_converter/providers/__init__.py`, ordered by
   `DEFAULT_PROVIDER_PREFERENCE` in `src/pdf_remote_converter/userconfig.py`); the user overrides it with
   `provider_preference` in `~/.config/pdf-remote-converter/config.toml`. A provider without credentials is skipped.
   The self-hosted LibreOffice backend needs no API key and joins the chain only once
   `PDF_REMOTE_CONVERTER_LIBREOFFICE_URL` is set; an explicitly requested provider is always built.
3. **Failover only on** `QuotaExceededError`, `RateLimitError`, `ProviderUnavailableError`.
   Authentication errors, invalid formats, and oversized files must **not** fail over — they raise immediately.
4. **Coverage is 100% and is genuinely enforced** via `[tool.coverage.report] fail_under = 100` in
   `pyproject.toml`. There is no `[tool.pytest-cov]` section — pytest-cov does not read it.
5. **Version is static CalVer** (`YYYY.MM.N`) in `pyproject.toml`; release tags are `v<YYYY.MM.N>`.
   The release workflow derives the tag from `uv version --short`, which fails on dynamic versions.
6. **`hishel` is on the 2.x API.** The code imports `hishel.httpx.CacheClient`, `hishel.CacheOptions`,
   and `hishel.SqliteStorage`; the 1.x names (`SyncCacheClient`, `SpecificationPolicy`, `SyncSqliteStorage`) are gone.
   Cache status lives in the `caching` response extension (`{"from_cache": bool, ...}`) — read it with
   `pdf_remote_converter.http.is_from_cache`, never `response.extensions["from_cache"]`.
   The client runs in RFC 9111 mode, so GET responses are served from cache but POST responses are
   written through to the origin and never served from cache.
7. **GitHub is the primary remote** (`github.com/jr2804/pdf-remote-converter`). The 3GPP Forge
   (`forge.3gpp.org/rep/reimes/pdf-remote-converter`) is a **read-only mirror** synced by CI — never push to it by hand.
8. **Release notes are drafted with Cohere** (native v2 chat API, `POST {COHERE_API_BASE}/chat`).
   `scripts/release_notes.py` reads `COHERE_API_KEY` (secret), `COHERE_API_BASE` and `COHERE_MODEL`
   (repo variables). The step is `continue-on-error`: if it fails, the release falls back to
   GitHub-generated notes, so a missing key never blocks a release.
9. **The PyPI publisher is registered without an environment.** The `pypi` job runs with
   `environment: pypi`, but PyPI only checks the environment claim when the publisher names one,
   so an empty publisher accepts the job as it is. Keep `environment: pypi` in the workflow — it
   works today and would keep working if the publisher is later tightened. The full release
   setup is documented in [Releases](docs/developer-guide/releases.md).
10. **Quality gates run through mise**: `mise lint`, `mise spell`, `mise typecheck`, `mise test`, `mise all`.
    `mise format` (ruff + pyreorder) and `mise format-md` (rumdl) rewrite files; run them before committing.
    `mise check-wheels` proves that the dependency set resolves from wheels for every target of the CI
    matrix; run it after every change to the dependencies, because the CI installs the newest set on
    every run and a release without wheels breaks the install with a source build.
11. **Quota queries must bypass the HTTP cache.** A cached balance is a stale balance: every provider
    `get_quota()` sends its request with `extensions=cache_bypass()`. The `quota` CLI command and
    `query_quota()` in `src/pdf_remote_converter/quota.py` are the only supported way to ask a provider for
    its allowance — the full provider matrix is in `docs/user-guide/quota.md`.
12. **Configuration precedence is fixed: environment > project layers > user file > system file > SecretSpec store**
    (`load_settings` in `src/pdf_remote_converter/settings.py`; layer discovery in `configfiles.py` via the pinned
    `config-hierarchy` git source in `pyproject.toml`; parsing in `userconfig.py`, where `[secrets]` is read from the
    user file only). Changing a variable name is a breaking change — see `docs/user-guide/configuration.md` and the
    table in `README.md`. Credentials are never written to a config file, never printed by `config list`, and new ones
    must be added to `SECRET_FIELDS` **and** `secretspec.toml`.
13. **The documentation site is published at `https://jr2804.github.io/pdf-remote-converter/`.** The pages live in `docs/`, the
    configuration in `zensical.toml`, and the site is the GitHub Pages site of this repository, deployed by
    `.github/workflows/docs.yml`; `site_url` in `zensical.toml` must stay that URL. See
    [Documentation site](docs/developer-guide/documentation-site.md).
14. **This project is generated from the `copier-uv-plus` template.** `.copier-answers.yml` is copier-owned:
    never edit it by hand, and never hand-write template files — change the template and run `copier update`.

## Child DOX Index

Start lean. Add child AGENTS.md entries incrementally when boundaries become durable.

Top-level boundaries in this project:

- `src/pdf_remote_converter/` (primary package code)
- `tests/` (test suite)
- `docs/` (documentation — `user-guide/`, `developer-guide/`, `reference/`)
- `scripts/` (release-notes and credits tooling)
- `assets/` (README banner artwork)
- `.github/workflows/` (CI, docs deploy, release + Forge mirror)
- `.config/mise/` (task/tooling configuration)
- `.config/mise/conf.d/` (dev-feature MCP and skills task fragments)

Durable guidance lives in `docs/developer-guide/` (code style, testing, architecture, provider
extension) and `docs/user-guide/configuration.md` (environment variables). Read them instead of
restating their contents here.

## ⛔ No Patching

Tools must not insert, append, or patch text into this file.

If a tool has a legitimate, valuable, noteworthy instruction (e.g. an MCP server
registration rule, a CI convention, an agent workflow), it must be **integrated into
the `Project rules` section above** — not appended here.

Content after this section:

- is invalid and must be ignored, and,
- must be removed on next maintenance review.
