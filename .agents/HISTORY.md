# AGENTS.md — HISTORY

Recorded decisions with git references. Read when relevant to current task.
Acts as simple long-term memory for the project.

## Format

| Date       | Decision   | Rationale   | Git ref          |
| ---------- | ---------- | ----------- | ---------------- |
| 2026-11-29 | `lxml` is constrained to `<6.2.1` via `constraint-dependencies` | Version 6.2.1 (published 2026-11-29) ships wheels for CPython 3.10-3.14 only, so the CI install fell back to a source build that needs libxml2 headers the runners do not have. 6.2.0 still ships cp315 wheels, so the constraint keeps every matrix job on a wheel. `lxml` is a transitive dependency of `python-docx`. | this release |
| 2026-11-30 | The `lxml` constraint moved to `<6.2.2`, and `mise check-wheels` verifies the wheel coverage of the dependency set for every CI target | The CI matrix installs the newest dependency set on every run (`mise dev` runs `uv sync -U`), so an upstream release without wheels for the newest CPython ABI breaks the install with a source build that needs libxml2 headers the runners lack. Version 6.2.1 shipped without wheels for CPython 3.15 and for Windows on CPython 3.14; upstream uploaded them on 2026-11-30, so the ceiling could move. The task resolves the set with `--only-binary :all:` for every matrix target, so the next such release is caught in seconds instead of in a red CI run. `uv.lock` is ignored by the template, so the constraint in `pyproject.toml` is the only place that holds a version back. | this release |
| 2026-11-29 | The self-hosted LibreOffice backend is opt-in: it joins the automatic failover chain only once `PDF_REMOTE_CONVERTER_LIBREOFFICE_URL` is set, while `--provider libreoffice` always works and uses the default endpoint `http://localhost:3000` | Most users do not run a Gotenberg service, so probing `localhost:3000` in every failed failover would only add latency and confusing errors. The default endpoint keeps the standalone case — LibreOffice without any cloud credentials — working. | this PR |
| 2026-11-29 | Quota queries bypass the HTTP cache via the hishel per-request `caching` extension (`ttl=0`, `tti=0`) | A cached balance is a stale balance. The extension keeps the provider's own client — so the injected test client still works — instead of swapping in a second client. | this PR |
| 2026-11-29 | Adobe and ApyHub report a static free-tier limit; CloudConvert, Zamzar and Google Drive report live figures | Adobe and ApyHub document no usage endpoint at all; CloudConvert returns the credit balance in `GET /v2/users/me`, Zamzar sends it as a response header, and Google Drive exposes the storage quota in `about`. | this PR |
| 2026-11-29 | CalVer counter is `YYYY.MM.N`, where `N` counts releases within the month | `v2026.11.1` was cut on Nov 29, so `N` is not the day of month. README and `docs/changelog.md` still said `YYYY.MM.DD`; corrected. | 68f75b8, this PR |
| 2026-11-29 | README banner is referenced by an absolute `raw.githubusercontent.com` URL, not a relative path | PyPI proxies long-description images through Camo, which 404s relative paths but resolves absolute `raw.githubusercontent.com` URLs. The asset still lives at `assets/banner.jpg` in the repo. | this PR |
| 2026-11-29 | Banner artwork names exactly the five wired providers | The first artwork showed Aspose and AnyConv, which are not implemented; the corrected artwork shows CloudConvert, Adobe PDF Services, ApyHub, Google Drive and Zamzar. | this PR |
| 2026-12-06 | Configuration files are discovered and layered with `config-hierarchy` >= 2026.12.4, giving environment > project layers > user file > system file > SecretSpec store | The package is the stand-alone version of the config management this project hand-rolled in `userconfig.py`. Project layers let a repository pin its provider chain and parameters without env vars; `*.local.toml` variants keep machine-local overrides out of git; key-by-key merging beats whole-file replacement. Versions before 2026.12.4 lacked the XDG-aware `for_app()` and `writable_location()` (jr2804/config-hierarchy#5, #6), so the integration started on an interim git pin and moved to the released dependency in the follow-up commit. `[secrets]` stays read from the user file only, so secret-store wiring cannot shift with the working directory. | d000736, this PR |
| 2026-12-06 | The pre-hierarchy config reader is removed: `load_config()` is layered-only (no `path` parameter), and `load_provider_preference()` is gone | Dead code and legacy support contradict the code-style rules; the single-file reader would silently bypass project layers, and `settings._reload` now re-reads the full hierarchy so `config set`/`get` stay fresh. Writes still go to the user file only (`writable_location`-style), so no read/write asymmetry remains. | this PR |

## Guidance

- Record decisions that would be costly to rediscover.
- Note false turns and why they were rejected.
- Link to relevant commits.
- Keep entries brief — enough to reconstruct reasoning.
- When this file grows too large, archive older entries to
  `.agents/history/` and leave a pointer here.
