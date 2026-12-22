"""Check Open Graph tags on a built site. Errors fail the run, warnings are annotations only.

Run after `uv run mkdocs build`: uv run python scripts/check_og.py [SITE_DIR]
"""

import sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlparse

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from blog_hooks import DEFAULT_OG_IMAGE, _image_size

WARN_BYTES = 1 * 1024 * 1024
MAX_BYTES = 5 * 1024 * 1024
MIN_RATIO, MAX_RATIO = 0.5, 2.0  # width / height


class _OgParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.og: dict[str, str] = {}

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag != "meta":
            return
        a = dict(attrs)
        prop = a.get("property") or ""
        if prop.startswith("og:") and prop not in self.og:
            self.og[prop] = (a.get("content") or "").strip()


def _annotate(level: str, page: str, message: str) -> None:
    print(f"::{level} title=OG {page}::{message}")


def main() -> int:
    site = Path(sys.argv[1] if len(sys.argv) > 1 else "site")
    pages = sorted(
        p for p in site.rglob("index.html") if "assets" not in p.relative_to(site).parts
    )
    errors = warnings = 0

    for html_file in pages:
        rel_dir = html_file.parent.relative_to(site).as_posix()
        page = "/" if rel_dir == "." else f"/{rel_dir}/"
        parser = _OgParser()
        parser.feed(html_file.read_text(encoding="utf-8"))
        og = parser.og

        if not og.get("og:description"):
            _annotate("error", page, "og:description is missing or empty")
            errors += 1

        image_url = og.get("og:image")
        if not image_url:
            _annotate("warning", page, "no og:image")
            warnings += 1
            continue

        rel = urlparse(image_url).path.lstrip("/")
        image = site / rel
        if not image.is_file():
            _annotate("error", page, f"og:image file not found in build: {rel}")
            errors += 1
            continue

        if rel == DEFAULT_OG_IMAGE:
            _annotate(
                "warning",
                page,
                "uses the default og:image, consider adding image: to the frontmatter",
            )
            warnings += 1

        size = image.stat().st_size
        if size > MAX_BYTES:
            _annotate(
                "error",
                page,
                f"og:image {rel} is {size / 1024 / 1024:.1f} MB (max 5 MB)",
            )
            errors += 1
        elif size > WARN_BYTES:
            _annotate(
                "warning",
                page,
                f"og:image {rel} is {size / 1024 / 1024:.1f} MB (advised max 1 MB)",
            )
            warnings += 1

        dims = _image_size(image)
        if dims:
            ratio = dims[0] / dims[1]
            if not MIN_RATIO <= ratio <= MAX_RATIO:
                _annotate(
                    "warning",
                    page,
                    f"og:image {rel} is {dims[0]}x{dims[1]}, very {'wide' if ratio > MAX_RATIO else 'tall'} (ratio {ratio:.2f})",
                )
                warnings += 1

    print(f"Checked {len(pages)} pages: {errors} errors, {warnings} warnings")
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
