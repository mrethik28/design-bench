"""Draw spacing on real designs: every measured gap, with rhythm slips in red.

Gaps are drawn as a line between the two pieces with their size in px. Red
gaps are rhythm slips (just off a spacing used elsewhere); red boxes are text
crammed against the canvas edge.

    uv run python scripts/show_spacing.py --rows 0 5 12
    uv run python scripts/show_spacing.py --slips 6     # designs that have slips
"""

from __future__ import annotations

import argparse
import random
from pathlib import Path

from PIL import Image, ImageDraw

from desbench.data import crello
from desbench.data.render import render
from desbench.metrics import spacing

SIZE = 600
GAP, SLIP, EDGE = (0, 200, 255), (255, 0, 60), (255, 0, 60)


def draw(design, label: str) -> Image.Image:
    img = render(design, max_side=SIZE).convert("RGB")
    s = img.width / design.width
    d = ImageDraw.Draw(img)
    units, pairs = spacing.analyze(design)
    slips = {id(g) for g in spacing.slips(pairs)}
    short = min(design.width, design.height)

    for u in units:
        if not u.is_text:
            continue
        b = u.box
        m = min(b.left, b.top, design.width - b.right, design.height - b.bottom)
        if m < spacing.EDGE_CROWDED * short:
            d.rectangle([b.left * s, b.top * s, b.right * s, b.bottom * s], outline=EDGE, width=3)

    for _, _, g in pairs:
        c = SLIP if id(g) in slips else GAP
        w = 4 if id(g) in slips else 2
        if g.axis == "y":
            x = (max(g.a.left, g.b.left) + min(g.a.right, g.b.right)) / 2 * s
            y0, y1 = g.a.bottom * s, g.b.top * s
            d.line([x, y0, x, y1], fill=c, width=w)
            d.line([x - 6, y0, x + 6, y0], fill=c, width=w)
            d.line([x - 6, y1, x + 6, y1], fill=c, width=w)
            tx, ty = x + 5, (y0 + y1) / 2 - 7
        else:
            y = (max(g.a.top, g.b.top) + min(g.a.bottom, g.b.bottom)) / 2 * s
            x0, x1 = g.a.right * s, g.b.left * s
            d.line([x0, y, x1, y], fill=c, width=w)
            d.line([x0, y - 6, x0, y + 6], fill=c, width=w)
            d.line([x1, y - 6, x1, y + 6], fill=c, width=w)
            tx, ty = (x0 + x1) / 2 - 10, y + 5
        d.rectangle([tx - 1, ty, tx + 34, ty + 13], fill=(0, 0, 0))
        d.text((tx + 1, ty), f"{g.size:.0f}", fill=c)

    d.rectangle([0, 0, img.width, 18], fill=(0, 0, 0))
    d.text((4, 3), f"{label}  gaps: {len(pairs)}  slips: {len(slips)}", fill=(255, 255, 255))
    return img


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--rows", type=int, nargs="*")
    ap.add_argument("--slips", type=int, default=0, help="pick N random designs that have slips")
    ap.add_argument("--sample", type=int, default=6)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--out", default="outputs/spacing.png")
    args = ap.parse_args()

    ds = crello.load_parquet(crello.local_shards())
    rng = random.Random(args.seed)
    if args.rows:
        rows = args.rows
    elif args.slips:
        order = rng.sample(range(len(ds)), len(ds))
        rows = []
        for r in order:
            if spacing.measure(crello.row_to_design(ds[r], ds.features)).rhythm_slips:
                rows.append(r)
            if len(rows) == args.slips:
                break
    else:
        rows = rng.sample(range(len(ds)), args.sample)

    tiles = [draw(crello.row_to_design(ds[r], ds.features), f"row {r}") for r in rows]
    cols = 3
    w = max(t.width for t in tiles)
    h = max(t.height for t in tiles)
    sheet = Image.new(
        "RGB", (cols * (w + 8), ((len(tiles) + cols - 1) // cols) * (h + 8)), (30, 30, 30)
    )
    for i, t in enumerate(tiles):
        sheet.paste(t, ((i % cols) * (w + 8), (i // cols) * (h + 8)))
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    sheet.save(args.out)
    print(args.out, "rows:", rows)


if __name__ == "__main__":
    main()
