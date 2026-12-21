# my-blog

[![CI](https://github.com/RamsesKools/my-blog/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/RamsesKools/my-blog/actions/workflows/ci.yml)

A personal blog where I write about things I build, learn, and think about.
Topics (will) range from:

- Data Engineering
- Software Engineering
- DevOps and Cloud
- Using AI tools and building custom AI tools
- Things I like
- Projects I've worked on

## Ideas behind it

- Writing as a way to solidify thinking, not just to publish
- Short, focused posts over long comprehensive guides
- Honest about what's in progress or unfinished
- No tracking, no ads, no newsletter prompts

## Plugins and features

### MkDocs plugins

Configured in `mkdocs.yml` under `plugins:`.

- `search` — built-in full-text search.
- `ezlinks` — resolves `[[wikilinks]]` between pages.
- `blog` (configured twice) — powers `/blog/` (posts) and `/likes/` (things I like); `blog_hooks.py` layers the tag-index table and post listings on top.

### Custom JS features

Small hand-rolled features, each opt-in or scoped to specific pages rather than applied site-wide.

- Tag filter (`docs/assets/tag-filter.js`) — click a tag pill on the blog/likes overview page to filter the post table; deselect all tags to show everything again.
- Link preview (`docs/assets/link-preview.js`) — hovering an internal link shows a card previewing the linked post, built from the content up to its `<!-- more -->` marker. See [Post excerpts and the hover preview](#post-excerpts-and-the-hover-preview).
- Image zoom (`docs/assets/image-zoom.js`) — click-to-zoom lightbox for a single image. Opt in per image by adding `{: .zoomable }` after the Markdown image (uses the `attr_list` extension), rather than applying it to every image on the site. Close with Escape, a click on the backdrop, a click on the enlarged image, or the × button.

## Development checks

Checks run through [pre-commit](https://pre-commit.com), installed in the uv env.

```bash
uv sync
uv run pre-commit install
uv run pre-commit run --all-files
```

The `CI` workflow runs the hooks on the changed files of each PR and on all files every Monday, plus `mkdocs build --strict` and the Open Graph check.

## Deployment

Two deployment targets: `blog-preview.ramseskools.nl` (private preview, accessible via VPN or local network) and `blog.ramseskools.nl` (public, on GitHub Pages).

### Deployment to preview

The preview site at `https://blog-preview.ramseskools.nl` is auto-deployed via a Dagu DAG (`blog-preview-deploy`).
It polls this repo every 5 minutes for new commits and rebuilds with `mkdocs build`.
The built `site/` directory is served by nginx.

The DAG supports three modes via the `MODE` parameter:

| Mode | Trigger | Behavior |
| --- | --- | --- |
| `check` (default) | Scheduled (every 5 min) | Fetch + compare, skip if no new commits |
| `force` | Manual | Fetch + compare, pull and build regardless |
| `deploy` | Manual | Skip fetch/pull, rebuild from current state |

Manual runs with a mode override:

```bash
dagu start /opt/dagu/dags/blog-preview-deploy.yaml -- MODE=force
dagu start /opt/dagu/dags/blog-preview-deploy.yaml -- MODE=deploy
```

## Post excerpts and the hover preview

Internal links show a hover-card preview (see `docs/assets/link-preview.js`) built from the content up to a `<!-- more -->` marker in the post.
Put `<!-- more -->` right after the intro paragraph(s), since that's the actual rendered Markdown shown in the card, headings/code/links/images and all.
Skip the marker and the whole page becomes the preview instead, which is rarely what you want.

Always hover the link locally (`uv run mkdocs serve`) before publishing to check the card looks right.

## Embedding videos

Videos are stored in `docs/assets/` and embedded using a plain HTML `<video>` tag with an absolute path:

```html
<div style="text-align: center;">
  <video controls autoplay loop muted playsinline style="max-width: 100%;">
    <source src="/assets/your-video.mp4" type="video/mp4">
  </video>
</div>
```

The leading `/` is required — MkDocs' `use_directory_urls: true` restructures page URLs, so relative paths from within a post don't resolve correctly. Absolute paths from `docs/assets/` always work.

Convert screen recordings before committing:

```bash
ffmpeg -i input.mov -vcodec h264 -acodec aac -crf 28 -preset slow docs/assets/output.mp4
```

### Deployment to GitHub Pages

The public site at `https://blog.ramseskools.nl` is deployed via the GitHub Actions workflow `.github/workflows/deploy-gh-pages.yml`.

**Triggers:**

- **Push to `main`** - every merged PR deploys automatically.
- **GitHub Release** - deploys the tagged commit when a release is published.
- **Manual (`workflow_dispatch`)** - can be triggered from the Actions tab in GitHub.

`main` is protected: no direct pushes, changes go through a PR and are squash-merged.

**What it does:**

On push or manual trigger, the workflow first checks whether the current commit already has a tag.
If not, it creates a CalVer release tag (`vYYYY.MM.DD.N`, auto-incrementing on same-day releases) and generates release notes from commits.
It then checks out that tagged commit, builds the site with `uv run mkdocs build`, and deploys the `site/` directory to GitHub Pages.
