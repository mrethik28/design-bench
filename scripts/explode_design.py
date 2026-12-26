"""Unpack Crello designs into plain files you can open and look at.

For each design this writes a folder:

    outputs/explore/<id>/
        preview.png        the finished design (Crello's own image)
        layers/NN_type.png each layer's pixels on its own, bottom layer first
        boxes.png          the design with every layer's box drawn and numbered
        build_up.png       the design built one layer at a time
        layers.json        every layer's attributes as readable JSON

Usage:
    uv run python scripts/explode_design.py            # first 3 designs
    uv run python scripts/explode_design.py -n 5 --start 10
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from PIL import Image, ImageDraw

from desbench.data import crello
from desbench.data.render import render
from desbench.data.schema import Design, ElementType

COLORS = {
    ElementType.BACKGROUND: (120, 120, 120),
    ElementType.IMAGE: (30, 120, 255),
    ElementType.SVG: (0, 170, 80),
    ElementType.SVG_MASK: (160, 60, 200),
    ElementType.TEXT: (230, 40, 40),
}
CHECKER = 16  # size of the transparency checkerboard squares


def checkerboard(size: tuple[int, int]) -> Image.Image:
    """Grey checkerboard, so transparent parts of a layer are visible."""
    img = Image.new("RGBA", size, (255, 255, 255, 255))
    draw = ImageDraw.Draw(img)
    for y in range(0, size[1], CHECKER):
        for x in range(0, size[0], CHECKER):
            if (x // CHECKER + y // CHECKER) % 2:
                draw.rectangle([x, y, x + CHECKER - 1, y + CHECKER - 1], fill=(215, 215, 215, 255))
    return img


def save_layers(design: Design, out: Path) -> None:
    layer_dir = out / "layers"
    layer_dir.mkdir(parents=True, exist_ok=True)
    for i, el in enumerate(design.elements):
        if el.image is None:
            continue
        img = el.image.convert("RGBA")
        bg = checkerboard(img.size)
        bg.alpha_composite(img)
        bg.convert("RGB").save(layer_dir / f"{i:02d}_{el.type.value}.png")


def draw_boxes(design: Design, size: int = 1024) -> Image.Image:
    img = render(design, max_side=size)
    scale = img.width / design.width
    overlay = Image.new("RGBA", img.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    for i, el in enumerate(design.elements):
        c = COLORS[el.type]
        box = [el.left * scale, el.top * scale, el.right * scale, el.bottom * scale]
        draw.rectangle(box, outline=c + (255,), width=3)
        x, y = max(box[0], 0) + 4, max(box[1], 0) + 4
        draw.rectangle([x - 2, y - 2, x + 30, y + 14], fill=c + (230,))
        draw.text((x, y), f"{i:02d}", fill=(255, 255, 255, 255))
    img.alpha_composite(overlay)
    return img.convert("RGB")


def build_up(design: Design, thumb: int = 260, cols: int = 5) -> Image.Image:
    """Grid of thumbnails: after layer 0, after layers 0-1, after 0-2, ..."""
    frames = []
    for k in range(1, len(design.elements) + 1):
        frame = render(design.with_elements(design.elements[:k]), max_side=thumb).convert("RGB")
        ImageDraw.Draw(frame).rectangle([0, 0, 120, 16], fill=(0, 0, 0))
        ImageDraw.Draw(frame).text(
            (4, 3), f"+ {k - 1:02d} {design.elements[k - 1].type.value}", fill=(255, 255, 255)
        )
        frames.append(frame)
    w, h = frames[0].size
    rows = (len(frames) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * (w + 6), rows * (h + 6)), (40, 40, 40))
    for i, f in enumerate(frames):
        sheet.paste(f, ((i % cols) * (w + 6), (i // cols) * (h + 6)))
    return sheet


def layers_json(design: Design) -> dict:
    layers = []
    for i, el in enumerate(design.elements):
        d = {
            "index": i,
            "type": el.type.value,
            "box_px": {
                "left": round(el.left, 1),
                "top": round(el.top, 1),
                "width": round(el.width, 1),
                "height": round(el.height, 1),
            },
            "angle": el.angle,
            "opacity": el.opacity,
            "layer_image_size": list(el.image.size) if el.image else None,
            "colors": el.colors,
        }
        if el.is_text:
            d["text"] = el.text
            d["font"] = el.font
            d["font_size"] = el.font_size
            d["text_align"] = el.text_align
            d["text_colors"] = sorted(set(el.text_colors))
        layers.append(d)
    return {
        "id": design.id,
        "canvas": {"width": design.width, "height": design.height},
        **design.meta,
        "layers": layers,
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("-n", type=int, default=3)
    ap.add_argument("--start", type=int, default=0)
    ap.add_argument("--split", default="validation")
    ap.add_argument("--out", default="outputs/explore")
    args = ap.parse_args()

    ds = crello.load_parquet(crello.local_shards(args.split))
    for idx in range(args.start, min(args.start + args.n, len(ds))):
        design = crello.row_to_design(ds[idx], ds.features)
        out = Path(args.out) / design.id
        out.mkdir(parents=True, exist_ok=True)
        design.preview.convert("RGB").save(out / "preview.png")
        save_layers(design, out)
        draw_boxes(design).save(out / "boxes.png")
        build_up(design).save(out / "build_up.png")
        (out / "layers.json").write_text(json.dumps(layers_json(design), indent=2))
        print(f"{out}  ({len(design.elements)} layers) {design.meta['title']}")


if __name__ == "__main__":
    main()
