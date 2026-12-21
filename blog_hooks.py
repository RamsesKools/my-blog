"""
MkDocs hook that:
1. Generates tag styles CSS from mkdocs.yml extra.tags config
2. Renders a clickable tag-cloud + post table on docs/blog/index.md and
   docs/likes/index.md via a single-line placeholder
3. Injects latest-posts and latest-likes sections into docs/index.md
4. Writes a post-preview JSON file (title/excerpt HTML/tags/readtime per post,
   keyed by URL) for the hover-card link preview in docs/assets/link-preview.js
5. Fills in a missing `description:` from the page's first paragraph and
   exposes the Open Graph image (url, size, alt) to overrides/main.html

For docs/blog/index.md and docs/likes/index.md, use a single-line placeholder:

    <!-- tag-index:blog -->
    <!-- tag-index:likes -->

For index.md, use single-line placeholders:

    <!-- overview:latest-posts -->
    <!-- overview:latest-likes -->

Draft handling: post lists are sourced from the blog plugin's resolved post
list, so any post excluded by the blog plugin (drafts, future-dated, etc.) is
automatically omitted here too. When draft_on_serve makes drafts visible
(local `mkdocs serve`), they carry a small "Draft" marker in the rendered table.

Tag colors: defined in mkdocs.yml under extra.tags, generated as CSS at build time.
Dark-mode colors are derived from the light ones (same hue) unless the tag sets
dark_bg / dark_text / dark_border.

Excerpt/readtime: computed from each post's raw Markdown source (not the
rendered HTML) so the data is available immediately in on_files, independent
of per-page build order. The excerpt is everything up to the post's
`<!-- more -->` marker, rendered through the site's own Markdown pipeline
(same extensions as mkdocs.yml) so headings/code/links/images keep their
formatting in the hover-card preview.
"""

import colorsys
import html
import json
import posixpath
import re
import struct
from math import ceil
from pathlib import Path
from re import Match
from typing import Any

import markdown
from mkdocs.plugins import get_plugin_logger

log = get_plugin_logger(__name__)

TAG_INDEX_PLACEHOLDER = re.compile(r"<!-- tag-index:(blog|likes) -->")
OVERVIEW_PLACEHOLDER = re.compile(r"<!-- overview:(.+?) -->")

WORDS_PER_MINUTE = 265
EXCERPT_LENGTH_HINT = 600  # plain-text characters; just a build-time nudge,
# actual visual cutoff is handled client-side in
# link-preview.js (real layout, not a guess)

_FRONTMATTER_RE = re.compile(r"^---\n.*?\n---\n", re.DOTALL)
_HEADING_RE = re.compile(r"^#{1,6}[ \t].*$", re.MULTILINE)
_CODE_FENCE_RE = re.compile(r"```.*?```", re.DOTALL)
_IMAGE_RE = re.compile(r"!\[[^\]]*\]\([^)]*\)")
_WIKILINK_PIPED_RE = re.compile(r"\[\[([^\]|]+)\|([^\]]+)\]\]")
_WIKILINK_RE = re.compile(r"\[\[([^\]]+)\]\]")
_LINK_RE = re.compile(r"\[([^\]]*)\]\([^)]*\)")
_HTML_TAG_RE = re.compile(r"<[^>]+>")
_MD_SYMBOLS_RE = re.compile(r"[#*_>`~|]")
_WHITESPACE_RE = re.compile(r"\s+")
_MORE_MARKER_RE = re.compile(r"<!--\s*more\s*-->")
_LEADING_H1_RE = re.compile(r"\A\s*#[ \t][^\n]*\n+")

DESCRIPTION_MAX_LENGTH = 200
DEFAULT_OG_IMAGE = "assets/og-default.jpg"
_BLOCK_SKIP_RE = re.compile(r"^(#|!|<|[-*+]\s|\d+\.\s|```|\||!!!|\?\?\?|\{)")

_blog_posts: list[dict[str, Any]] = []
_likes_posts: list[dict[str, Any]] = []
_post_preview_json = "{}"


def _plain_text(markdown_text: str) -> str:
    """Strip frontmatter, Markdown syntax, and raw HTML down to plain text."""
    text = _FRONTMATTER_RE.sub("", markdown_text, count=1)
    text = _HEADING_RE.sub(" ", text)
    text = _CODE_FENCE_RE.sub(" ", text)
    text = _IMAGE_RE.sub(" ", text)
    text = _WIKILINK_PIPED_RE.sub(r"\2", text)
    text = _WIKILINK_RE.sub(r"\1", text)
    text = _LINK_RE.sub(r"\1", text)
    text = _HTML_TAG_RE.sub(" ", text)
    text = _MD_SYMBOLS_RE.sub(" ", text)
    return _WHITESPACE_RE.sub(" ", text).strip()


def _readtime(markdown_text: str) -> int:
    words = _plain_text(markdown_text).split(" ")
    return max(1, ceil(len(words) / WORDS_PER_MINUTE))


def _excerpt_html(markdown_text: str, file_label: str, md: markdown.Markdown) -> str:
    """Render the Markdown up to `<!-- more -->` (dropping a leading H1 title,
    since the card already shows the post/page title on its own). The full
    excerpt is rendered as-is; link-preview.js decides at hover time how much
    of it actually fits the card and trims the rest, since only the browser
    knows real line heights/wrapping."""
    text = _FRONTMATTER_RE.sub("", markdown_text, count=1)
    match = _MORE_MARKER_RE.search(text)
    if match:
        text = text[: match.start()]
    else:
        log.warning(
            f"'{file_label}' has no <!-- more --> excerpt marker; using the "
            "full page content for its hover preview card. Add a "
            "<!-- more --> marker to control what shows up there."
        )
    text = _LEADING_H1_RE.sub("", text, count=1).strip()
    if not text:
        return ""
    excerpt_length = len(_plain_text(text))
    if excerpt_length > EXCERPT_LENGTH_HINT:
        log.warning(
            f"'{file_label}' excerpt is {excerpt_length} characters (over the "
            f"~{EXCERPT_LENGTH_HINT} that comfortably fit the hover preview "
            "card); it'll likely get trimmed there. Consider moving "
            "<!-- more --> earlier or trimming the intro."
        )
    # The ezlinks plugin (not a Markdown extension) resolves [[wikilinks]]
    # during the normal page build; our standalone converter never sees that
    # step, so drop the [[ ]] syntax to plain text rather than show it raw.
    text = _WIKILINK_PIPED_RE.sub(r"\2", text)
    text = _WIKILINK_RE.sub(r"\1", text)
    md.reset()
    return md.convert(text)


_HEX_RE = re.compile(r"#[0-9a-fA-F]{6}")
_MIN_CONTRAST = 4.5  # WCAG AA for normal text


def _rgb(hex_color: str) -> tuple[float, float, float]:
    h = hex_color.lstrip("#")
    return tuple(int(h[i : i + 2], 16) / 255 for i in (0, 2, 4))  # type: ignore[return-value]


def _hex(rgb: tuple[float, float, float]) -> str:
    return "#" + "".join(f"{round(c * 255):02X}" for c in rgb)


def _luminance(hex_color: str) -> float:
    r, g, b = (
        c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
        for c in _rgb(hex_color)
    )
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def _contrast(a: str, b: str) -> float:
    hi, lo = sorted((_luminance(a), _luminance(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def _derive_dark(bg: str, text: str) -> tuple[str, str]:
    """Same hues as the light pair: muted dark fill, light text lifted until it passes AA."""
    bh, _, bs = colorsys.rgb_to_hls(*_rgb(bg))
    th, _, ts = colorsys.rgb_to_hls(*_rgb(text))
    dark_bg = _hex(colorsys.hls_to_rgb(bh, 0.24, min(bs * 0.6, 0.45)))
    lightness = 0.78
    dark_text = _hex(colorsys.hls_to_rgb(th, lightness, ts))
    while _contrast(dark_text, dark_bg) < _MIN_CONTRAST and lightness < 1:
        lightness += 0.02
        dark_text = _hex(colorsys.hls_to_rgb(th, min(lightness, 1), ts))
    return dark_bg, dark_text


def _tag_rule(selector: str, bg: str, text: str, border: str) -> str:
    css = f"{selector} {{\n    background: {bg};\n    color: {text};\n"
    if border:
        css += f"    border: {border};\n"
    return css + "}\n"


def on_config(config: Any, **__: Any) -> None:
    """Generate tag styles CSS from mkdocs.yml extra.tags config and store in memory."""
    tags = config.get("extra", {}).get("tags", {})
    if not tags:
        return

    css_lines = ["/* Generated tag styles from mkdocs.yml extra.tags */\n"]
    dark_lines = ["/* Generated dark-mode tag styles */\n"]
    for tag_name, tag_spec in tags.items():
        bg = tag_spec.get("bg", "#E0E0E0")
        text = tag_spec.get("text", "#424242")
        border = tag_spec.get("border", "")
        sel = f'.md-tag-pill[data-tag="{tag_name}"]'
        css_lines.append(_tag_rule(sel, bg, text, border))

        derived_bg, derived_text = _derive_dark(bg, text)
        dark_bg = tag_spec.get("dark_bg", derived_bg)
        dark_text = tag_spec.get("dark_text", derived_text)
        dark_border = tag_spec.get("dark_border") or _HEX_RE.sub(dark_text, border)
        if _contrast(dark_text, dark_bg) < _MIN_CONTRAST:
            log.warning(
                "Tag %r dark colors fail WCAG AA contrast (%.1f)",
                tag_name,
                _contrast(dark_text, dark_bg),
            )
        dark_lines.append(
            _tag_rule(
                f'[data-md-color-scheme="slate"] {sel}', dark_bg, dark_text, dark_border
            )
        )

    # Store generated CSS in config.extra for use in on_post_build
    config.setdefault("extra", {})["tags_css"] = "\n".join(css_lines + dark_lines)


on_config.mkdocs_priority = 100  # type: ignore[attr-defined]  # run early, before other plugins


def on_files(_files: Any, *, config: Any, **__: Any) -> None:
    global _post_preview_json
    _blog_posts.clear()
    _likes_posts.clear()
    known_tags = config.get("extra", {}).get("tags", {})
    md = markdown.Markdown(
        extensions=config.get("markdown_extensions", []),
        extension_configs=config.get("mdx_configs") or {},
    )
    for plugin in config["plugins"].values():
        posts = getattr(getattr(plugin, "blog", None), "posts", None)
        if posts is None:
            continue
        blog_dir = getattr(getattr(plugin, "config", None), "blog_dir", None)
        is_likes = blog_dir == "likes"
        for post in posts:
            date = getattr(getattr(post, "config", None), "date", None)
            created = getattr(date, "created", None)
            # post_url_format can contain "../" (e.g. the main blog's
            # "../{slug}"); normalize it so it matches the browser's
            # normalized link.pathname used by link-preview.js.
            url = posixpath.normpath(post.url) + "/"
            slug = url.rstrip("/").rsplit("/", 1)[-1]
            if not (post.title and created):
                continue
            markdown_text = Path(post.file.abs_src_path).read_text(encoding="utf-8")
            readtime = _readtime(markdown_text)
            excerpt_html = _excerpt_html(markdown_text, post.file.src_path, md)
            post_tags = list(post.meta.get("tags") or [])
            unknown_tags = [t for t in post_tags if t not in known_tags]
            if unknown_tags:
                log.warning(
                    f"Doc file '{post.file.src_path}' uses tag(s) not defined in "
                    f"mkdocs.yml extra.tags: {', '.join(sorted(unknown_tags))}. "
                    "Add a color entry under extra.tags, or fix the typo."
                )
            entry = {
                "title": post.title,
                "date": created,
                "slug": slug,
                "url": url,
                "tags": post_tags,
                "draft": bool(post.meta.get("draft", False)),
                "excerptHtml": excerpt_html,
                "readtime": readtime,
            }
            (_likes_posts if is_likes else _blog_posts).append(entry)

    preview = {
        f"/{p['url']}": {
            "title": p["title"],
            "date": p["date"].strftime("%Y-%m-%d"),
            "tags": p["tags"],
            "draft": p["draft"],
            "excerptHtml": p["excerptHtml"],
            "readtime": p["readtime"],
        }
        for p in (*_blog_posts, *_likes_posts)
    }

    about_path = Path(config["docs_dir"]) / "about.md"
    if about_path.exists():
        about_text = about_path.read_text(encoding="utf-8")
        excerpt_html = _excerpt_html(about_text, "about.md", md)
        preview["/about/"] = {"title": "About", "excerptHtml": excerpt_html}

    _post_preview_json = json.dumps(preview)


on_files.mkdocs_priority = -75  # type: ignore[attr-defined]  # run after blog plugin (priority -50)


def on_post_build(config: Any, **__: Any) -> None:
    """Append generated tag CSS to custom.css and write the post-preview JSON."""
    site_dir = Path(config.get("site_dir", "site"))

    tags_css = config.get("extra", {}).get("tags_css")
    custom_css = site_dir / "assets" / "custom.css"
    if tags_css and custom_css.exists():
        current_css = custom_css.read_text()
        custom_css.write_text(current_css + "\n" + tags_css)

    preview_path = site_dir / "assets" / "post-preview.json"
    preview_path.parent.mkdir(parents=True, exist_ok=True)
    preview_path.write_text(_post_preview_json)


on_post_build.mkdocs_priority = -100  # type: ignore[attr-defined]  # run after all other processing


def _latest_groups(posts: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Newest first, whole same-date groups, stop adding groups once we have 3+."""
    sorted_posts = sorted(posts, key=lambda p: p["date"], reverse=True)
    selected: list[dict[str, Any]] = []
    for post in sorted_posts:
        if len(selected) >= 3 and post["date"].date() != selected[-1]["date"].date():
            break
        selected.append(post)
    return selected


def _render_rows(posts: list[dict[str, Any]]) -> str:
    if not posts:
        return ""
    rows: list[str] = []
    for p in posts:
        date_str = p["date"].strftime("%Y-%m-%d")
        rows.append(
            f'<a class="likes-row" href="/{p["url"]}">'
            f'<span class="likes-title">{p["title"]}</span>'
            f'<span class="likes-date">{date_str}</span>'
            f"</a>"
        )
    return '<div class="likes-list">\n' + "\n".join(rows) + "\n</div>"


def _render_tag_index(posts: list[dict[str, Any]]) -> str:
    """Render a clickable tag cloud plus a filterable table of all posts."""
    if not posts:
        return "<p><em>Nothing here yet.</em></p>"

    all_tags = sorted({tag for p in posts for tag in p["tags"]})
    cloud = ""
    if all_tags:
        buttons = "\n".join(
            f'<button type="button" class="md-tag-pill md-tag-pill--filter" '
            f'data-tag="{tag}" aria-pressed="false">{tag}</button>'
            for tag in all_tags
        )
        clear_button = (
            '<button type="button" class="md-tag-pill--clear" '
            'data-tag-clear disabled aria-label="Clear selected tags">&times;</button>'
        )
        cloud = f'<div class="tag-cloud" data-tag-filter-cloud>\n{buttons}\n{clear_button}\n</div>'

    rows: list[str] = []
    for p in sorted(posts, key=lambda p: p["date"], reverse=True):
        date_str = p["date"].strftime("%Y-%m-%d")
        tags_attr = ",".join(p["tags"])
        pills = "".join(
            f'<span class="md-tag-pill" data-tag="{t}">{t}</span>' for t in p["tags"]
        )
        draft_marker = (
            ' <span class="tag-filter-draft-marker" title="Draft">Draft</span>'
            if p["draft"]
            else ""
        )
        rows.append(
            f'<div class="tag-filter-row" data-tags="{tags_attr}">'
            f'<span class="tag-filter-title"><a href="/{p["url"]}">{p["title"]}</a>{draft_marker}</span>'
            f'<span class="tag-filter-meta">'
            f'<span class="tag-filter-tags">{pills}</span>'
            f'<span class="tag-filter-date">{date_str}</span>'
            f"</span>"
            f"</div>"
        )

    list_html = (
        '<div class="tag-filter-list" data-tag-filter-list>\n'
        + "\n".join(rows)
        + "\n</div>"
    )
    empty_html = (
        '<p class="tag-filter-empty" data-tag-filter-empty style="display:none">'
        "No posts match the selected tags.</p>"
    )

    return f'<div class="tag-filter" data-tag-filter>\n{cloud}\n{list_html}\n{empty_html}\n</div>'


def on_page_markdown(markdown: str, page: Any, **__: Any) -> str:
    description = page.meta.get("description")
    if not description:
        body = _LEADING_H1_RE.sub("", markdown, count=1)
        description = _truncate(_first_paragraph(body), DESCRIPTION_MAX_LENGTH)
    if description:
        page.meta["description"] = html.escape(
            html.unescape(str(description)), quote=True
        )

    if page.file.src_path in ("blog/index.md", "likes/index.md"):

        def replace_tag_index(m: Match[str]) -> str:
            key = m.group(1)
            return _render_tag_index(_blog_posts if key == "blog" else _likes_posts)

        return TAG_INDEX_PLACEHOLDER.sub(replace_tag_index, markdown)

    if page.file.src_path == "index.md":

        def replace_overview(m: Match[str]) -> str:
            key = m.group(1).strip()
            if key == "latest-posts":
                return _render_rows(_latest_groups(_blog_posts))
            if key == "latest-likes":
                return _render_rows(_latest_groups(_likes_posts))
            return m.group(0)

        return OVERVIEW_PLACEHOLDER.sub(replace_overview, markdown)

    return markdown


def _first_paragraph(markdown_text: str) -> str:
    text = _CODE_FENCE_RE.sub("\n\n", markdown_text)
    for block in re.split(r"\n\s*\n", text):
        block = block.strip()
        if block and not _BLOCK_SKIP_RE.match(block):
            plain = _plain_text(block)
            if plain:
                return plain
    return ""


def _truncate(text: str, limit: int) -> str:
    if len(text) <= limit:
        return text
    return text[:limit].rsplit(" ", 1)[0].rstrip(" ,;:.") + "..."


def _image_size(path: Path) -> tuple[int, int] | None:
    """Read pixel size from a PNG or JPEG header (stdlib only)."""
    try:
        data = path.read_bytes()
    except OSError:
        return None
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return struct.unpack(">II", data[16:24])
    if data[:2] == b"\xff\xd8":
        i = 2
        while i + 9 < len(data):
            if data[i] != 0xFF:
                i += 1
                continue
            marker = data[i + 1]
            if 0xC0 <= marker <= 0xCF and marker not in (0xC4, 0xC8, 0xCC):
                h, w = struct.unpack(">HH", data[i + 5 : i + 9])
                return w, h
            i += 2 + struct.unpack(">H", data[i + 2 : i + 4])[0]
    return None


def on_page_context(
    context: dict[str, Any], *, page: Any, config: Any, **__: Any
) -> dict[str, Any]:
    meta = page.meta or {}
    rel = str(meta.get("image") or DEFAULT_OG_IMAGE).strip("/")
    size = _image_size(Path(config["docs_dir"]) / rel)
    context["og"] = {
        "image": f"{config['site_url'].rstrip('/')}/{rel}",
        "width": size[0] if size else None,
        "height": size[1] if size else None,
        "alt": meta.get("image_alt")
        or (config["site_name"] if page.is_homepage else page.title),
    }
    return context
