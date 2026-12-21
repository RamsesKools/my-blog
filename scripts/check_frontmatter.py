"""Validate post frontmatter. Usage: check_frontmatter.py FILE..."""

import re
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
POST_DIRS = ("docs/posts/", "docs/likes/posts/")
FRONTMATTER_RE = re.compile(r"\A---\n(.*?)\n---\n", re.DOTALL)


def check(path: Path) -> list[str]:
    rel = path.resolve().relative_to(ROOT).as_posix()
    text = path.read_text(encoding="utf-8")
    match = FRONTMATTER_RE.match(text)
    is_post = rel.startswith(POST_DIRS)
    if not match:
        return ["missing frontmatter"] if is_post else []
    try:
        meta = yaml.safe_load(match.group(1)) or {}
    except yaml.YAMLError as exc:
        return [f"invalid YAML: {exc}"]
    if not isinstance(meta, dict):
        return ["frontmatter is not a mapping"]

    errors = []
    if is_post:
        if not meta.get("date"):
            errors.append("missing `date`")
        tags = meta.get("tags")
        if not isinstance(tags, list) or not tags:
            errors.append("`tags` must be a non-empty list")
        if "<!-- more -->" not in text:
            errors.append("missing `<!-- more -->` excerpt marker")
    image = meta.get("image")
    if image and not (ROOT / "docs" / str(image)).is_file():
        errors.append(f"`image` not found: docs/{image}")
    return errors


def main(files: list[str]) -> int:
    failed = False
    for name in files:
        for error in check(Path(name)):
            print(f"{name}: {error}")
            failed = True
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
