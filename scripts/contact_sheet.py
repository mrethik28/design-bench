"""Render designs side by side, labelled with letters only, for blind rating.

    uv run python scripts/contact_sheet.py --rows 12 40 77 --out outputs/rate.png
    uv run python scripts/contact_sheet.py --rows 12 40 77 --wireframe

--text-only shows typography only: every text layer in its real font, size,
position and tilt, drawn black on white; photos, shapes and color removed.

--mosaic shows color only: the design pixelated into big square blocks (about
12 across the short side), so you see how much of each color there is and
where, but nothing is readable.

--wireframe shows arrangement only: text as dark blocks, photos as light boxes
with a cross, tilt kept; no colors, fonts, images, decoration or backdrops. Use
it to rate alignment without color and typography pulling the rating.

The letter-to-row key is printed and saved next to the image (<out>.key.txt),
so ratings can be matched back to designs without the sheet giving anything away.
"""

from __future__ import annotations

import argparse
import math
import string
from dataclasses import replace
from pathlib import Path

from PIL import Image, ImageDraw

from desbench.data import crello
from desbench.data.render import render
from desbench.data.schema import Design
from desbench.metrics.alignment import CONTENT
from desbench.metrics.geometry import layout_elements

TILE = 420
TEXT_FILL, PHOTO_FILL, PHOTO_LINE = (70, 70, 70), (205, 205, 205), (150, 150, 150)


def _corners(box, el, scale):
    """The box's corners in canvas order, rotated clockwise about the element's center."""
    cx, cy = el.center
    a = math.radians(el.angle)
    pts = []
    for x, y in (
        (box.left, box.top),
        (box.right, box.top),
        (box.right, box.bottom),
        (box.left, box.bottom),
    ):
        dx, dy = x - cx, y - cy
        rx = cx + dx * math.cos(a) - dy * math.sin(a)
        ry = cy + dx * math.sin(a) + dy * math.cos(a)
        pts.append((rx * scale, ry * scale))
    return pts


MOSAIC_BLOCKS = 12  # blocks across the short side


def mosaic(design: Design, max_side: int) -> Image.Image:
    """Color only: big flat blocks, each the average color of its patch."""
    img = render(design, max_side=max_side).convert("RGB")
    block = max(1, min(img.size) // MOSAIC_BLOCKS)
    small = img.resize(
        (max(1, img.width // block), max(1, img.height // block)), Image.Resampling.BOX
    )
    return small.resize(img.size, Image.Resampling.NEAREST)


def text_only(design: Design, max_side: int) -> Image.Image:
    """Text layers in their real font, size and position, black on white."""
    texts = []
    for el in design.elements:
        if not el.is_text or el.image is None:
            continue
        ink = Image.new("RGBA", el.image.size, (0, 0, 0, 255))
        ink.putalpha(el.image.convert("RGBA").getchannel("A"))
        texts.append(replace(el, image=ink))
    return render(design.with_elements(texts), max_side=max_side).convert("RGB")


def wireframe(design: Design, max_side: int) -> Image.Image:
    scale = max_side / max(design.width, design.height)
    img = Image.new("RGB", (round(design.width * scale), round(design.height * scale)), "white")
    d = ImageDraw.Draw(img)
    for el, box in layout_elements(design):
        if el.type not in CONTENT:
            continue  # decoration is taste, not arrangement
        pts = _corners(box, el, scale)
        if el.is_text:
            d.polygon(pts, fill=TEXT_FILL)
        else:
            d.polygon(pts, fill=PHOTO_FILL, outline=PHOTO_LINE, width=2)
            d.line([pts[0], pts[2]], fill=PHOTO_LINE, width=1)
            d.line([pts[1], pts[3]], fill=PHOTO_LINE, width=1)
    return img


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--rows", type=int, nargs="+", required=True)
    ap.add_argument("--cols", type=int, default=4)
    ap.add_argument("--out", default="outputs/contact_sheet.png")
    view = ap.add_mutually_exclusive_group()
    view.add_argument("--wireframe", action="store_true", help="arrangement only, no styling")
    view.add_argument("--text-only", action="store_true", help="typography only, no color")
    view.add_argument("--mosaic", action="store_true", help="color only, nothing readable")
    args = ap.parse_args()

    ds = crello.load_parquet(crello.local_shards())
    tiles = []
    for letter, r in zip(string.ascii_uppercase, args.rows):
        design = crello.row_to_design(ds[r], ds.features)
        if args.wireframe:
            img = wireframe(design, TILE)
        elif args.text_only:
            img = text_only(design, TILE)
        elif args.mosaic:
            img = mosaic(design, TILE)
        else:
            img = render(design, max_side=TILE).convert("RGB")
        tile = Image.new("RGB", (TILE, TILE + 30), (30, 30, 30))
        tile.paste(img, ((TILE - img.width) // 2, 30 + (TILE - img.height) // 2))
        ImageDraw.Draw(tile).text((8, 6), letter, fill=(255, 255, 255), font_size=22)
        tiles.append(tile)

    cols = args.cols
    rows = (len(tiles) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * (TILE + 10), rows * (TILE + 40)), (30, 30, 30))
    for i, t in enumerate(tiles):
        sheet.paste(t, ((i % cols) * (TILE + 10), (i // cols) * (TILE + 40)))

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out)
    key = "\n".join(f"{l} {r}" for l, r in zip(string.ascii_uppercase, args.rows))
    out.with_suffix(".key.txt").write_text(key + "\n")
    print(out)


if __name__ == "__main__":
    main()
