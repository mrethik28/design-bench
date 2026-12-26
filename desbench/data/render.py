"""Rebuild a flat image from a design's layers.

Each element already carries pre-rendered pixels, so rendering is just resizing,
rotating and alpha-compositing layers bottom to top. No fonts are needed, which
means a perturbed design (moved or resized layers) renders as easily as the
original.
"""

from __future__ import annotations

import math

import numpy as np
from PIL import Image

from desbench.data.schema import Design, Element


def render(
    design: Design, max_side: int | None = 1024, background=(255, 255, 255, 255)
) -> Image.Image:
    """Composite all layers into an RGBA image whose longer side is `max_side` px."""
    scale = 1.0 if max_side is None else max_side / max(design.width, design.height)
    size = (max(1, round(design.width * scale)), max(1, round(design.height * scale)))
    canvas = Image.new("RGBA", size, background)
    for el in design.elements:
        _composite(canvas, el, scale)
    return canvas


def _composite(canvas: Image.Image, el: Element, scale: float) -> None:
    if el.image is None or el.opacity <= 0:
        return
    w, h = round(el.width * scale), round(el.height * scale)
    if w < 1 or h < 1:
        return

    layer = el.image.convert("RGBA").resize((w, h), Image.Resampling.BILINEAR)
    if el.opacity < 1:
        alpha = np.asarray(layer.getchannel("A"), dtype=np.float32) * el.opacity
        layer.putalpha(Image.fromarray(alpha.round().astype(np.uint8)))

    cx, cy = el.center
    cx, cy = cx * scale, cy * scale
    if el.angle % 360:
        # PIL rotates counter-clockwise; Crello angles are clockwise.
        layer = layer.rotate(-el.angle, resample=Image.Resampling.BICUBIC, expand=True)
    x = math.floor(cx - layer.width / 2 + 0.5)
    y = math.floor(cy - layer.height / 2 + 0.5)
    _paste_clipped(canvas, layer, x, y)


def _paste_clipped(canvas: Image.Image, layer: Image.Image, x: int, y: int) -> None:
    """alpha_composite, but tolerant of layers that hang off the canvas edges."""
    x0, y0 = max(x, 0), max(y, 0)
    x1, y1 = min(x + layer.width, canvas.width), min(y + layer.height, canvas.height)
    if x0 >= x1 or y0 >= y1:
        return
    canvas.alpha_composite(layer, dest=(x0, y0), source=(x0 - x, y0 - y, x1 - x, y1 - y))


def preview_diff(design: Design, rendered: Image.Image | None = None) -> float:
    """Mean absolute pixel difference (0-1) between our render and the dataset preview."""
    if design.preview is None:
        raise ValueError("design has no preview")
    ref = design.preview.convert("RGB")
    ours = (rendered or render(design, max_side=max(ref.size))).convert("RGB").resize(ref.size)
    diff = np.abs(np.asarray(ours, dtype=np.int16) - np.asarray(ref, dtype=np.int16))
    return float(diff.mean() / 255.0)
