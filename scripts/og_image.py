"""Prepare an image for link previews: optional ratio change (crop or pad) and optional downscale.

Run: uv run scripts/og_image.py INPUT [-o OUTPUT] [--ratio 1:1 --mode crop|pad] [--max-width N] [--max-kb N]
Without --ratio, --max-width and --max-kb the image is only converted to JPEG.
"""

import argparse
import sys
from io import BytesIO
from pathlib import Path

from PIL import Image, ImageColor

ANCHORS = {
    "center": (0.5, 0.5),
    "top": (0.5, 0.0),
    "bottom": (0.5, 1.0),
    "left": (0.0, 0.5),
    "right": (1.0, 0.5),
}


def dominant_color(img: Image.Image) -> tuple[int, int, int]:
    small = img.convert("RGB").resize((96, 96))
    pal = small.quantize(colors=8, method=Image.Quantize.MEDIANCUT)
    counts = sorted(pal.getcolors(), reverse=True)
    idx = counts[0][1]
    return tuple(pal.getpalette()[idx * 3 : idx * 3 + 3])


def crop_to_ratio(img: Image.Image, ratio: float, anchor: str) -> Image.Image:
    w, h = img.size
    if w / h > ratio:
        new_w, new_h = round(h * ratio), h
    else:
        new_w, new_h = w, round(w / ratio)
    ax, ay = ANCHORS[anchor]
    left = round((w - new_w) * ax)
    top = round((h - new_h) * ay)
    return img.crop((left, top, left + new_w, top + new_h))


def pad_to_ratio(
    img: Image.Image, ratio: float, color: tuple[int, int, int]
) -> Image.Image:
    w, h = img.size
    if w / h > ratio:
        new_w, new_h = w, round(w / ratio)
    else:
        new_w, new_h = round(h * ratio), h
    canvas = Image.new("RGB", (new_w, new_h), color)
    canvas.paste(img, ((new_w - w) // 2, (new_h - h) // 2))
    return canvas


def encode(img: Image.Image, quality: int) -> bytes:
    buf = BytesIO()
    img.save(buf, "JPEG", quality=quality, optimize=True)
    return buf.getvalue()


def shrink_to_size(
    img: Image.Image, max_bytes: int, quality: int
) -> tuple[Image.Image, int, bytes]:
    data = encode(img, quality)
    while len(data) > max_bytes and quality > 60:
        quality -= 5
        data = encode(img, quality)
    while len(data) > max_bytes and img.width > 200:
        img = img.resize(
            (round(img.width * 0.9), round(img.height * 0.9)), Image.LANCZOS
        )
        data = encode(img, quality)
    return img, quality, data


def main() -> int:
    p = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    p.add_argument("input", type=Path)
    p.add_argument(
        "-o", "--output", type=Path, help="default: docs/assets/<stem>-og.jpg"
    )
    p.add_argument(
        "--ratio", help="target aspect ratio W:H, e.g. 1:1 or 1.91:1 (omit to keep)"
    )
    p.add_argument(
        "--mode",
        choices=["crop", "pad"],
        default="pad",
        help="how to reach the ratio (default: pad)",
    )
    p.add_argument(
        "--anchor",
        choices=list(ANCHORS),
        default="center",
        help="crop mode: which part to keep",
    )
    p.add_argument(
        "--pad-color",
        default="auto",
        help="pad mode: 'auto' (most prevalent color), a name, or hex like #ffffff",
    )
    p.add_argument(
        "--max-width", type=int, help="downscale if wider than this (omit to keep)"
    )
    p.add_argument(
        "--max-kb",
        type=int,
        help="shrink quality, then size, until under this (omit to keep)",
    )
    p.add_argument("--quality", type=int, default=85)
    a = p.parse_args()

    img = Image.open(a.input).convert("RGBA")
    flat = Image.new("RGBA", img.size, "white")
    img = Image.alpha_composite(flat, img).convert("RGB")

    if a.ratio:
        rw, rh = (float(x) for x in a.ratio.split(":"))
        ratio = rw / rh
        if a.mode == "crop":
            img = crop_to_ratio(img, ratio, a.anchor)
        else:
            color = (
                dominant_color(img)
                if a.pad_color == "auto"
                else ImageColor.getrgb(a.pad_color)
            )
            img = pad_to_ratio(img, ratio, color)

    if a.max_width and img.width > a.max_width:
        img = img.resize(
            (a.max_width, round(img.height * a.max_width / img.width)), Image.LANCZOS
        )

    quality = a.quality
    data = encode(img, quality)
    if a.max_kb:
        img, quality, data = shrink_to_size(img, a.max_kb * 1024, quality)

    out = a.output or Path("docs/assets") / f"{a.input.stem}-og.jpg"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(data)
    print(
        f"{out}: {img.width}x{img.height}, quality {quality}, {len(data) / 1024:.0f} KB",
        file=sys.stderr,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
