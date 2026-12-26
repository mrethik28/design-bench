"""Draw flagged alignment near misses on real designs, to judge whether they're real.

Each near miss is drawn as two boxes (the two elements) plus a short line at
each one's offending edge, labelled with the gap in pixels.

    uv run python scripts/show_near_misses.py --rows 0 5 12
    uv run python scripts/show_near_misses.py --sample 8 --seed 1
"""

from __future__ import annotations

import argparse
import random
from pathlib import Path

from PIL import Image, ImageDraw

from desbench.data import crello
from desbench.data.render import render
from desbench.metrics.alignment import X_EDGES, Y_EDGES, near_misses

PALETTE = [
    (255, 0, 90),
    (0, 200, 255),
    (255, 180, 0),
    (140, 255, 0),
    (200, 80, 255),
    (255, 255, 255),
]
SIZE = 600


def draw(design, label: str) -> Image.Image:
    img = render(design, max_side=SIZE).convert("RGB")
    s = img.width / design.width
    d = ImageDraw.Draw(img)
    misses = near_misses(design)
    for k, m in enumerate(misses):
        c = PALETTE[k % len(PALETTE)]
        for b in (m.a, m.b):
            d.rectangle([b.left * s, b.top * s, b.right * s, b.bottom * s], outline=c, width=2)
            pos = (X_EDGES if m.axis == "x" else Y_EDGES)[m.edge](b) * s
            if m.axis == "x":
                d.line([pos, b.top * s - 8, pos, b.bottom * s + 8], fill=c, width=3)
            else:
                d.line([b.left * s - 8, pos, b.right * s + 8, pos], fill=c, width=3)
        x, y = min(m.a.left, m.b.left) * s, min(m.a.top, m.b.top) * s
        d.rectangle([x, y - 14, x + 78, y], fill=c)
        d.text((x + 2, y - 13), f"{m.edge} {m.gap:.0f}px", fill=(0, 0, 0))
    d.rectangle([0, 0, img.width, 18], fill=(0, 0, 0))
    d.text((4, 3), f"{label}  near misses: {len(misses)}", fill=(255, 255, 255))
    return img


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--rows", type=int, nargs="*")
    ap.add_argument("--sample", type=int, default=6)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--out", default="outputs/near_misses.png")
    args = ap.parse_args()

    ds = crello.load_parquet(crello.local_shards())
    rows = args.rows or random.Random(args.seed).sample(range(len(ds)), args.sample)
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
