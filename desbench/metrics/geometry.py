"""Geometry helpers shared by the Tier 1 metrics."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from desbench.data.schema import Design, Element, ElementType

ALPHA_VISIBLE = 16  # alpha above this counts as a visible pixel (0-255)
BACKDROP_COVERAGE = 0.85  # elements covering this much of the canvas act as backdrops


@dataclass(frozen=True)
class Box:
    left: float
    top: float
    right: float
    bottom: float

    @property
    def width(self) -> float:
        return self.right - self.left

    @property
    def height(self) -> float:
        return self.bottom - self.top

    @property
    def area(self) -> float:
        return max(self.width, 0.0) * max(self.height, 0.0)

    @property
    def cx(self) -> float:
        return (self.left + self.right) / 2

    @property
    def cy(self) -> float:
        return (self.top + self.bottom) / 2

    def intersect(self, other: Box) -> Box:
        return Box(
            max(self.left, other.left),
            max(self.top, other.top),
            min(self.right, other.right),
            min(self.bottom, other.bottom),
        )


def element_box(el: Element) -> Box:
    return Box(el.left, el.top, el.right, el.bottom)


def visible_box(el: Element) -> Box | None:
    """Box around the layer's non-transparent pixels, in canvas pixels.

    A layer's declared box often includes empty padding (text boxes especially),
    so alignment measured on declared boxes would report misalignments that a
    viewer can't see. Returns None for a layer with no visible pixels.
    """
    if el.image is None:
        return element_box(el)
    img = el.image
    if img.mode != "RGBA":
        return element_box(el)
    alpha = np.asarray(img.getchannel("A"))
    ys, xs = np.nonzero(alpha > ALPHA_VISIBLE)
    if len(xs) == 0:
        return None
    sx, sy = el.width / img.width, el.height / img.height
    return Box(
        el.left + xs.min() * sx,
        el.top + ys.min() * sy,
        el.left + (xs.max() + 1) * sx,
        el.top + (ys.max() + 1) * sy,
    )


def canvas_box(design: Design) -> Box:
    return Box(0.0, 0.0, float(design.width), float(design.height))


def is_rotated(el: Element, min_degrees: float = 1.0) -> bool:
    a = el.angle % 360
    return min(a, 360 - a) >= min_degrees


def is_backdrop(el: Element, design: Design) -> bool:
    """Background fills and full-canvas photos: they frame the layout rather than sit in it."""
    if el.type is ElementType.BACKGROUND:
        return True
    box = element_box(el).intersect(canvas_box(design))
    return box.area >= BACKDROP_COVERAGE * design.width * design.height


def layout_elements(design: Design) -> list[tuple[Element, Box]]:
    """Elements that take part in the layout, with their visible boxes.

    Skips backdrops, invisible layers and layers that are entirely off-canvas.
    """
    canvas = canvas_box(design)
    out = []
    for el in design.elements:
        if el.opacity <= 0.05 or is_backdrop(el, design):
            continue
        box = visible_box(el)
        if box is None or box.intersect(canvas).area <= 0:
            continue
        out.append((el, box))
    return out


def components(links: list[tuple[int, int]]) -> dict[int, int]:
    """Union-find over linked ids: maps each id to its component's root."""
    parent: dict[int, int] = {}

    def find(i: int) -> int:
        parent.setdefault(i, i)
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for a, b in links:
        parent[find(a)] = find(b)
    return {i: find(i) for i in list(parent)}
