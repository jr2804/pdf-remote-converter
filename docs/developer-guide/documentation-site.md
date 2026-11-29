---
title: Documentation Site
---

## Documentation Site

The documentation is published as a website: **[jr2804.github.io](https://jr2804.github.io/)**.

### Where It Lives

| Part | Place |
|------|-------|
| The pages | `docs/` in this repository |
| The site configuration | `zensical.toml` |
| The published site | the `jr2804/jr2804.github.io` repository, served by GitHub Pages |
| The deployment | `.github/workflows/docs.yml` |

The site is a separate repository so that it answers on the root URL of the
user site, `https://jr2804.github.io/`, and not on a subpath of the project
repository. `zensical.toml` declares that URL as `site_url`, which is what the
canonical links, the sitemap and the search index are built from.

### Building It Locally

```bash
mise docs      # builds the site into site/
```

The build fails on a link to a page that does not exist, so a broken
cross-reference is caught before it reaches the site.

### How It Is Published

The `docs` workflow builds the site on every push to `main` that touches
`docs/`, `zensical.toml`, `README.md` or the workflow itself, and pushes the
result into the `jr2804/jr2804.github.io` repository. The push uses a
deploy key stored as the `SITE_DEPLOY_KEY` secret: it is a write key for the
site repository only and grants no access to the project repository.

The workflow can also be started by hand from the Actions tab.

### Changing the Site

- The pages are Markdown files under `docs/`, one directory level per section:
  `user-guide/`, `developer-guide/` and `reference/`.
- Every page needs a `title` in its front matter.
- The navigation is the `nav` table in `zensical.toml`; a page that is not
  listed there is not reachable from the menu.
- `docs/assets/` holds the static files of the site, the favicon among them.
- Cross-references between pages are relative links, and they are checked by
  the build.
