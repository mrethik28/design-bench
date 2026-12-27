"""Spacing measurements (Tier 1). Measures only; scoring per level lives in levels.py.

Spacing is about the empty space: how far content stays from the canvas edges,
how much of the canvas it fills, and the gaps between neighbouring pieces.

Works on the same units as alignment (content only, visible boxes, side-by-side
pieces grouped), so "$" + "2100" is one piece and decoration is ignored.

Gaps: for each unit, the nearest unit directly below it (sharing part of its
column) and directly to its right (sharing part of its row). Overlapping pairs
have no gap; that's layering, measured as straddling in alignment.

Rhythm is read within a stack of text (a chain of blocks one below another, or
side by side), never across unrelated parts of the layout or between axes.
Gaps within RHYTHM_TOL of each other form a rhythm (a repeated spacing).
A gap that lands just off a rhythm (more than RHYTHM_TOL, at most RHYTHM_NEAR
away) is a spacing slip: 24, 24, 24, 31 flags the 31. With no rhythm (every gap
different) nothing is flagged: consistent looseness isn't a mistake.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass

import numpy as np
from PIL import Image, ImageDraw

from desbench.data.schema import Design
from desbench.metrics.alignment import CONTENT, Unit, _analyze
from desbench.metrics.geometry import Box

EDGE_CROWDED = 0.015  # text closer than this share of the short side to an edge is crammed
COLUMN_OVERLAP = 0.3  # share of the narrower unit two units must share to be neighbours
RHYTHM_TOL = 0.15  # gaps within this share of each other are the same spacing
RHYTHM_MIN_PX = 3.0  # ...or within this many px, for small gaps
RHYTHM_NEAR = 0.3  # up to this share off a rhythm reads as a slip, beyond as a deliberate break
CRAMPED = 0.15  # text blocks closer than this × the smaller font size read as one
COVERAGE_RES = 256  # longer side of the mask used to measure coverage


@dataclass
class Gap:
    a: Box
    b: Box
    axis: str  # "y": b is below a; "x": b is right of a
    size: float  # px


@dataclass
class SpacingStats:
    n_content: int  # content units (text, photos, groups)
    edge_margin: float | None  # nearest text to any canvas edge, as share of short side
    edge_crowded: int  # text units crammed against (or past) an edge
    coverage: float  # share of the canvas covered by content
    n_gaps: int
    gap_median: float | None  # typical gap, as share of the short side
    gap_variety: float | None  # spread of gaps (std / mean): 0 = even rhythm
    rhythm_slips: int  # gaps just off a repeated spacing
    cramped: int  # text blocks so close they read as one

    def to_dict(self) -> dict:
        return asdict(self)


def _content_units(design: Design) -> list[Unit]:
    return [u for u in _analyze(design).units if u.is_content]


def _shared(a0: float, a1: float, b0: float, b1: float) -> float:
    """Share of the shorter span that two spans share."""
    shorter = min(a1 - a0, b1 - b0)
    return (min(a1, b1) - max(a0, b0)) / shorter if shorter > 0 else 0.0


def _gaps(units: list[Unit]) -> list[tuple[Unit, Unit, Gap]]:
    out = []
    for a in units:
        below = [
            b
            for b in units
            if b is not a
            and b.box.top >= a.box.bottom
            and _shared(a.box.left, a.box.right, b.box.left, b.box.right) >= COLUMN_OVERLAP
        ]
        if below:
            b = min(below, key=lambda u: u.box.top)
            out.append((a, b, Gap(a.box, b.box, "y", b.box.top - a.box.bottom)))
        right = [
            b
            for b in units
            if b is not a
            and b.box.left >= a.box.right
            and _shared(a.box.top, a.box.bottom, b.box.top, b.box.bottom) >= COLUMN_OVERLAP
        ]
        if right:
            b = min(right, key=lambda u: u.box.left)
            out.append((a, b, Gap(a.box, b.box, "x", b.box.left - a.box.right)))
    return out


def _same_spacing(g: float, h: float) -> bool:
    return abs(g - h) <= max(RHYTHM_MIN_PX, RHYTHM_TOL * max(g, h))


def rhythm_slips(gaps: list[Gap]) -> list[Gap]:
    """Gaps that land just off a spacing used at least twice elsewhere."""
    slips = []
    for g in gaps:
        others = [h for h in gaps if h is not g]
        if any(_same_spacing(g.size, h.size) for h in others):
            continue  # g is part of a rhythm
        for h in others:
            peers = [k for k in others if k is not h and _same_spacing(h.size, k.size)]
            if not peers:
                continue  # h isn't a rhythm
            off = abs(g.size - h.size) / max(g.size, h.size)
            if off <= RHYTHM_NEAR:
                slips.append(g)
                break
    return slips


def _components(links: list[tuple[int, int]]) -> dict[int, int]:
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


def stacks(pairs: list[tuple[Unit, Unit, Gap]]) -> list[list[Gap]]:
    """Text-to-text gaps grouped into stacks: chains of blocks one below another
    (or side by side). Rhythm is only read within a stack: a gap in the
    headline stack says nothing about the gaps in the footer."""
    text = [(a, b, g) for a, b, g in pairs if a.is_text and b.is_text]
    groups = []
    for axis in ("y", "x"):
        chain = [(a, b, g) for a, b, g in text if g.axis == axis]
        root = _components([(id(a), id(b)) for a, b, _ in chain])
        by_root: dict[int, list[Gap]] = {}
        for a, _, g in chain:
            by_root.setdefault(root[id(a)], []).append(g)
        groups.extend(by_root.values())
    return groups


def slips(pairs: list[tuple[Unit, Unit, Gap]]) -> list[Gap]:
    """Rhythm slips across all stacks of a design."""
    return [g for stack in stacks(pairs) for g in rhythm_slips(stack)]


def _coverage(design: Design) -> float:
    scale = COVERAGE_RES / max(design.width, design.height)
    w, h = max(1, round(design.width * scale)), max(1, round(design.height * scale))
    mask = Image.new("L", (w, h), 0)
    draw = ImageDraw.Draw(mask)
    for el, box in _analyze(design).elements:
        if el.type in CONTENT:
            draw.rectangle(
                [box.left * scale, box.top * scale, box.right * scale, box.bottom * scale], fill=255
            )
    return float((np.asarray(mask) > 0).mean())


def analyze(design: Design) -> tuple[list[Unit], list[tuple[Unit, Unit, Gap]]]:
    units = _content_units(design)
    return units, _gaps(units)


def measure(design: Design) -> SpacingStats:
    units, pairs = analyze(design)
    short = min(design.width, design.height)

    texts = [u for u in units if u.is_text]
    margins = [
        min(u.box.left, u.box.top, design.width - u.box.right, design.height - u.box.bottom)
        for u in texts
    ]

    # Gaps involving text: gaps between pieces of a layered illustration aren't spacing.
    gaps = [g for a, b, g in pairs if a.is_text or b.is_text]
    sizes = np.array([g.size for g in gaps], dtype=float)
    cramped = sum(
        1
        for a, b, g in pairs
        if a.is_text and b.is_text and g.size < CRAMPED * min(a.font_size, b.font_size)
    )

    return SpacingStats(
        n_content=len(units),
        edge_margin=min(margins) / short if margins else None,
        edge_crowded=sum(1 for m in margins if m < EDGE_CROWDED * short),
        coverage=_coverage(design),
        n_gaps=len(gaps),
        gap_median=float(np.median(sizes)) / short if len(sizes) else None,
        gap_variety=float(sizes.std() / sizes.mean())
        if len(sizes) >= 2 and sizes.mean() > 0
        else None,
        rhythm_slips=len(slips(pairs)),
        cramped=cramped,
    )
