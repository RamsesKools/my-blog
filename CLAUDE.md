# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project overview

Personal blog built with MkDocs Material. Content is Markdown under `docs/`, the site is built to `site/`, and there are two deployment targets:

- `blog.ramseskools.nl` — public, GitHub Pages, deployed via `.github/workflows/deploy-gh-pages.yml` on every push to `main` (plus release publish or manual `workflow_dispatch`); push and dispatch auto-create a CalVer release `vYYYY.MM.DD.N`. `main` is protected: changes land via squash-merged PRs only.
- `blog-preview.ramseskools.nl` — private preview, served by the nginx container in `docker-compose.yml`. A Dagu DAG (`blog-preview-deploy`) on the host polls this repo every 5 minutes and rebuilds with `mkdocs build`.

## Common commands

Dependencies are managed with `uv` (see `pyproject.toml` / `uv.lock`). Run mkdocs through `uv run`:

- `uv run mkdocs serve` — local dev server with live reload (drafts are visible because `draft_on_serve: true` is set on both blog plugins).
- `uv run mkdocs build` — produce `site/`. This is what both deployment targets run.

Checks are managed with [pre-commit](https://pre-commit.com), installed in the uv env:

- `uv sync` then `uv run pre-commit install` — run the hooks before every commit (config: `.pre-commit-config.yaml`).
- `uv run pre-commit run --all-files` — run every hook on the whole repo.

Hooks: whitespace and file hygiene, YAML/TOML/JSON validity, large files (5 MB), ruff, markdownlint, actionlint, lychee (external links), `scripts/check_frontmatter.py` (post `date`, `tags`, `<!-- more -->`, `image` exists) and `scripts/check_image_size.py` (images max 1 MB).
The `CI` workflow runs them on changed files for each PR and on all files every Monday, next to `mkdocs build --strict` and the OG check.
There are no tests configured in this repo.

## Architecture

### Two blog plugins, one site

`mkdocs.yml` configures the `blog` plugin twice — once for actual posts (`docs/posts/` → `blog/`) and once for the "Things I Like" posts (`docs/likes/posts/` → `likes/`). Both disable `pagination` and `categories` (unused) and use flat post URLs (no date prefix): the blog instance via `post_url_format: "../{slug}"`, the likes instance via `post_url_format: "{slug}"` since its `blog_dir` is already `likes`.

Both `docs/blog/index.md` and `docs/likes/index.md` set `template: main.html` in frontmatter, which overrides the blog plugin's default `template: blog.html` (a `meta.setdefault` the plugin only applies if the page doesn't already set one) — this makes them render as plain content pages instead of getting an auto-generated post list/pagination appended. The actual post listing on both pages is hand-rendered by `blog_hooks.py` instead (see below).

### `blog_hooks.py` — custom MkDocs hook

This is the one piece of non-obvious machinery. It is registered both as a `hook` and under `watch` in `mkdocs.yml`. Its `on_files` runs after the blog plugin (`mkdocs_priority = -75`, blog plugin is `-50`) so it can read the resolved post lists — meaning drafts and future-dated posts the blog plugin already filtered out are automatically excluded here too.

It does three things:

1. On `docs/blog/index.md` and `docs/likes/index.md`, replaces a single-line `<!-- tag-index:blog -->` / `<!-- tag-index:likes -->` placeholder with an alphabetical tag "cloud" of clickable pills followed by a table of all posts (title, created date, tags). Clicking a tag pill filters the table client-side (see `docs/assets/tag-filter.js`) — OR logic across multiple selected tags, deselecting all tags shows everything again. Posts with `draft: true` (only ever visible locally, since `draft_on_serve: true`) get a small "Draft" badge next to the title.
2. In `docs/index.md`, replaces `<!-- overview:latest-posts -->` and `<!-- overview:latest-likes -->` with rows for the latest items: whole same-date groups are added newest first, and no further group is added once the list has at least 3 items (so ties can make the list longer than 3).
3. Writes `site/assets/post-preview.json`, keyed by URL, consumed by `docs/assets/link-preview.js` to show a hover-card preview over internal links. Each entry's `excerptHtml` is the Markdown up to that page's `<!-- more -->` marker, rendered through a standalone `markdown.Markdown()` instance built from the same `markdown_extensions`/`mdx_configs` as the real build — so headings, code blocks, links, and images keep their formatting in the card. See [Post excerpts and the hover preview](#post-excerpts-and-the-hover-preview) below. Note: this standalone converter doesn't run the `ezlinks` plugin, so `[[wikilinks]]` inside an excerpt degrade to plain text rather than a resolved link.

The tag-index table uses `.tag-filter` / `.tag-cloud` / `.tag-filter-table` / `.tag-filter-row` classes; the homepage overview rows still use the older `.likes-list` / `.likes-row` / `.likes-title` / `.likes-date` classes. Both are styled in `docs/assets/custom.css`.

### Theme overrides

`overrides/` is the Material theme `custom_dir`. `overrides/partials/header.html` and `nav.html` override stock partials; `overrides/blog-post.html` overrides the blog post template.

### Dark mode

Material's `default`/`slate` palette toggle (`mkdocs.yml`), ported from wayfinder-maps minus its starfield.
The `[data-md-color-scheme="slate"]` block at the end of `docs/assets/custom.css` re-points the `--c-*` tokens at `--sk-*` dark values, so styles using tokens recolor automatically.
Hardcoded colors need their own slate override there.

## Content conventions

### Embedding videos

Store videos in `docs/assets/` and embed with a plain `<video>` tag using an **absolute** `src="/assets/..."`. Relative paths break because `use_directory_urls: true` restructures page URLs. To convert a screen recording before committing:

```bash
ffmpeg -i input.mov -vcodec h264 -acodec aac -crf 28 -preset slow docs/assets/output.mp4
```

### Compressing images

Store images in `docs/assets/` as JPEG with 85% quality to balance file size and visual fidelity. Convert PNG images before committing using `sips` (built into macOS):

```bash
sips -s format jpeg -s formatOptions 85 input.png --out docs/assets/output.jpg
```

This typically reduces file size by 70-80%. Use absolute paths in Markdown (`![alt](/assets/filename.jpg)`) so images load correctly regardless of page depth.

### Diagrams (Excalidraw)

For architecture/flow diagrams, use the `excalidraw` skill (installed at `~/.agents/skills/excalidraw-skill`, symlinked into `~/.claude/skills`).
Preferred style: hand-drawn shapes and arrows (`roughness: 1`, Virgil font) but clean, non-sketchy icons/logos (`roughness: 0`), so tool logos stay crisp while the diagram itself keeps the drawn look.
Real logos should come from the [Excalidraw community libraries](https://libraries.excalidraw.com) via `scripts/excalidraw_lib.py` when available; for a logo not in any library, embed the actual brand PNG as a native Excalidraw `image` element rather than hand-drawing a substitute.
Wrap the whole diagram in a single hand-drawn border rectangle (white fill, solid stroke, `roughness: 1`) as the very first element in the scene, so it renders behind everything else and gives the diagram a contained edge instead of bleeding into the page background.

Keep **two files** per diagram in `docs/assets/`, sharing a basename:

- `<name>.excalidraw`: the editable source, opened/edited directly in the Excalidraw app.
- `<name>.png`: the exported image actually embedded in the post.

Do not use the exporter's `--embed-scene` flag, it bakes the full editable scene (plus any embedded logo images) into the PNG's metadata, which bloats the file for no benefit on a page that only displays it.
The `.excalidraw` file is the single source of truth for editing; the PNG is a disposable render of it.

**The two files don't auto-sync.** Whenever `<name>.excalidraw` changes, re-export the PNG:

```bash
excalidraw-brute-export-cli -i docs/assets/<name>.excalidraw -f png -o docs/assets/<name>.png -b false -s 1
```

`-b false` exports a transparent background outside the diagram's own border rectangle, instead of a solid white canvas, so the image doesn't show a hard rectangle on a page with a different background color.
`-s 1` (scale) is the diagram's native resolution, enough to keep text and arrows readable at the size these render on the blog; going higher only inflates file size without a visible benefit, and lower isn't offered (scale is `1`, `2`, or `3`).

### Post excerpts and the hover preview

Every post and page that should get a hover-card preview needs a `<!-- more -->` marker after its intro paragraph(s) — the marker is what `blog_hooks.py` cuts the excerpt at (see [`blog_hooks.py`](#blog_hookspy--custom-mkdocs-hook) above). Everything before it is rendered through the real Markdown pipeline and shown verbatim in the hover card, so:

- Write the intro so it reads well standalone — it's the actual preview text, not just a plain-text summary anymore.
- Headings, code blocks, links, and images in that section keep their formatting in the card.
- `[[wikilinks]]` inside the excerpt degrade to plain unlinked text (the `ezlinks` plugin that resolves them doesn't run in the standalone converter used for previews).
- If a page has no `<!-- more -->` marker, the *entire* page becomes the excerpt and a build warning is logged — always add the marker rather than rely on that fallback.

Always check the rendered hover preview locally before publishing: run `uv run mkdocs serve`, hover an internal link to the new post/page, and confirm the card looks right (not overflowing, nothing look broken).

### Link preview image

`overrides/main.html` adds Open Graph and Twitter tags to every page, so shared links (Teams, WhatsApp, Slack) show a preview card.
The image defaults to `docs/assets/og-default.jpg`.
Override it per post with `image: assets/<name>.jpg` in the frontmatter (JPEG or PNG, path relative to `docs/`).
Do this whenever the post contains a good image; `image` is excluded from the Metadata sidebar.
The description comes from the `description:` frontmatter field, or else the page's first paragraph (cut at 200 characters with `...`) via `blog_hooks.py`.
Image width, height and alt are filled in automatically; set `image_alt:` in the frontmatter to override the alt text (default is the page title).

Aim for a 1:1 aspect ratio, at least 1080 px wide, and under 1 MB (hard platform limit is about 5 MB).
`scripts/og_image.py` prepares an image; ratio change and downscaling are both optional, so skip them when the image would become unreadable:

```bash
uv run scripts/og_image.py docs/assets/in.jpg --ratio 1:1 --mode pad --pad-color auto -o docs/assets/in-og.jpg
uv run scripts/og_image.py docs/assets/in.jpg --ratio 1:1 --mode crop --anchor left
uv run scripts/og_image.py docs/assets/in.jpg --max-width 1080 --max-kb 800
```

- `--mode pad` adds borders (`--pad-color auto` uses the most prevalent color, or pass a name or hex), `--mode crop` cuts away the sides or top (`--anchor center|top|bottom|left|right`).
- Wide text-heavy images get tiny when padded to a square, so check the result.

The `CI` workflow (`scripts/check_og.py`, run after `mkdocs build --strict`) fails on a missing `og:description`, a missing image file, or an image over 5 MB.
It warns about the default image, images over 1 MB, and very wide or tall ratios (outside 1:2 to 2:1).

### Title logos

Where possible, give every post an inline logo in its title, especially under `docs/likes/posts/`.
Use the official logo, store it in `docs/assets/`, and follow this pattern:

```markdown
# <img src="/assets/<name>.png" alt="<Name> logo" style="height:1em; vertical-align:middle; display:inline;"> <Name>
```

### Adding a "like"

Create a Markdown file under `docs/likes/posts/` with frontmatter that includes `date:` and `tags:` (e.g. `Tools`, `People`, `Products`, `Websites`, `Movies`). Tags drive the tag-cloud filter on `docs/likes/index.md` — no separate registration step needed, any tag used on a post automatically appears in the cloud.

### Post metadata: tags, dates, and custom fields

All posts (blog and likes) support **tags** and optional **created/updated date distinction**. Custom metadata fields can be added to individual posts and will automatically render in the post's sidebar "Metadata" block.

#### Tags

Add `tags:` as a list to any post frontmatter:

```yaml
---
date: 2026-05-12
tags:
  - Tools
  - DevOps
  - Infrastructure
---
```

Tags render as pill-shaped chips above the post title. They're also clickable, filterable elements on the tag-cloud overview pages — see `docs/blog/index.md` and `docs/likes/index.md`.

##### Customizing tag colors

Tag colors are defined in `mkdocs.yml` under `extra.tags`. Each tag entry specifies `bg` (background), `text` (text color), and optionally `border`:

```yaml
extra:
  tags:
    Tools:
      bg: "#D6E4FA"
      text: "#1E4A9C"
    AI:
      bg: "#E8F0FF"
      text: "#1A3A8A"
      border: "1px solid #1A3A8A"
```

In dark mode (`slate`) the pills keep each tag's hue: a muted dark fill with light text, derived from `bg`/`text` in `blog_hooks.py` and checked for WCAG AA contrast (a build warning is logged if an override fails it).
Override per tag with optional `dark_bg`, `dark_text`, and `dark_border` (full CSS border value, default is `border` recolored to the dark text).
Tags without an entry use the grey fallback pill, whose dark variant lives in the slate block of `docs/assets/custom.css`.

```yaml
extra:
  tags:
    Tools:
      bg: "#D6E4FA"
      text: "#1E4A9C"
      dark_bg: "#223759"   # optional
      dark_text: "#A1BBED" # optional
```

Tag colors are generated at build time (via the `on_config` and `on_post_build` hooks in `blog_hooks.py`) and appended to the final `site/assets/custom.css` file. No source file changes needed — just edit the YAML config and rebuild.

#### Created and updated dates

Use `date:` as a dict to distinguish **created** and **updated** dates:

```yaml
---
date:
  created: 2026-05-12
  updated: 2026-07-01
---
```

Both dates appear in the "Metadata" sidebar; only `created` is used for chronological sorting. Existing scalar `date: 2026-05-12` posts are internally normalized to `{created: 2026-05-12}` and continue to work unchanged.

#### Custom metadata fields

Any frontmatter field not in the reserved list (date, categories, tags, slug, draft, authors, links, readtime, hide, title, description, template, icon) is automatically rendered as a row in the post's "Metadata" sidebar with a generic icon and `Key: value` format.

Two special cases are built in:

1. **`rating`** — a 0-10 integer rendered as a 5-star scale. Example:

```yaml
rating: 9
```

Displays as `★★★★½ 9/10` (4 full stars + 1 half star for `9/10`).

2. Other custom fields render as plain text. Example:

```yaml
myfield: "Some value"
```

Displays as `Myfield: Some value` with an info icon.

To add a new special-cased field with custom rendering (e.g. a badge, colored pill, or different icon), edit `overrides/blog-post.html` lines 102–110 to add a `{% if page.meta.myfield %}` block following the same pattern as the `rating` block.

### Markdown extensions enabled

`attr_list`, `pymdownx.blocks.caption`, and `pymdownx.superfences` with a `mermaid` fence — so ` ```mermaid ` code blocks render as diagrams. `attr_list` also powers the opt-in image lightbox: add `{: .zoomable }` after an image to make it open full-page on click (see `docs/assets/image-zoom.js`).

## Writing style

The user prefers concise, light, extroverted prose. Avoid em-dashes, unicode flourishes, and emojis unless specifically asked. One sentence per line in Markdown. Prefer linking to and briefly quoting existing writing over re-explaining it. Avoid horizontal rules (`---`) unless necessary.
