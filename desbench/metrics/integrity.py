"""Integrity checks that need the letters' actual pixels.

- collisions: two texts whose letters run into each other. Measured as the share
  of the smaller text's letter pixels that sit on the other text's letters (text
  boxes carry padding, so boxes overlapping says little).
- cut_off: text losing part of its letters, either past the canvas edge or under
  a photo or shape layered on top of it.

Shadow and outline copies (the same words stacked slightly offset) are not
collisions and are not "covering" the text they belong to.

In professional templates every flag here is deliberate (script over capitals,
a mug in front of "BEER", lettering bleeding off the edge), but accidental
overlaps are a common failure in generated designs, so they are flagged anyway:
Tier 3 forgives the deliberate ones, and Tier 2 learns the difference from
designs with a text nudged into another or off the canvas.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, replace

import numpy as np

from desbench.data.render import render
from desbench.data.schema import Design, Element
from desbench.metrics.color import _is_copy
from desbench.metrics.typography import text_elements

SIZE = 512  # render size for letter masks
INK = 128  # alpha above this is part of a letter
COLLISION = 0.05  # share of the smaller text's letters overlapping another's
CUT_OFF = 0.05  # share of a text's letters outside the canvas or covered


@dataclass
class IntegrityStats:
    collisions: int  # pairs of colliding texts
    max_collision: float  # worst overlap share (0 if none)
    cut_off: int  # texts losing more than CUT_OFF of their letters
    max_outside: float  # worst share of letters past the canvas edge
    max_covered: float  # worst share of letters under a layer on top

    def to_dict(self) -> dict:
        return asdict(self)


def _scale(design: Design) -> float:
    return SIZE / max(design.width, design.height)


def _ink(design: Design, el: Element, pad: int = 0) -> np.ndarray:
    """Boolean mask of the element's letters. With pad > 0 the canvas is grown
    by pad canvas-pixels on each side, so letters past the edge are kept."""
    solid = replace(el.moved(pad, pad), opacity=1.0)
    canvas = replace(
        design, width=design.width + 2 * pad, height=design.height + 2 * pad, elements=[solid]
    )
    s = _scale(design)
    img = render(
        canvas, max_side=round(max(canvas.width, canvas.height) * s), background=(0, 0, 0, 0)
    )
    return np.asarray(img.getchannel("A")) > INK


def collisions(design: Design) -> list[tuple[Element, Element, float]]:
    """Text pairs whose letters overlap, with the share of the smaller one's letters."""
    texts = [el for el, _ in text_elements(design)]
    masks = [_ink(design, el) for el in texts]
    out = []
    for i in range(len(texts)):
        for j in range(i + 1, len(texts)):
            a, b = texts[i], texts[j]
            if _is_copy(a, b) or _is_copy(b, a):
                continue
            smaller = min(masks[i].sum(), masks[j].sum())
            if smaller == 0:
                continue
            share = float((masks[i] & masks[j]).sum() / smaller)
            if share > 0:
                out.append((a, b, share))
    return out


def lost_letters(design: Design) -> list[tuple[Element, float, float]]:
    """Per text: share of letters past the canvas edge, share covered from above."""
    elements = design.elements
    pad = max(design.width, design.height)  # room for anything hanging off the edge
    s = _scale(design)
    out = []
    for el, _ in text_elements(design):
        full = _ink(design, el, pad)
        total = full.sum()
        if total == 0:
            continue
        p, w, h = round(pad * s), round(design.width * s), round(design.height * s)
        inside = full[p : p + h, p : p + w]
        outside = 1 - inside.sum() / total

        i = next(k for k, e in enumerate(elements) if e is el)
        above = [e for e in elements[i + 1 :] if not e.is_text and e.opacity > 0.5]
        covered = 0.0
        if above and inside.sum():
            layer = render(design.with_elements(above), max_side=SIZE, background=(0, 0, 0, 0))
            cover = np.asarray(layer.getchannel("A")) > 200
            ink = _ink(design, el)
            covered = float((ink & cover).sum() / max(ink.sum(), 1))
        out.append((el, float(outside), covered))
    return out


def measure(design: Design) -> IntegrityStats:
    pairs = collisions(design)
    lost = lost_letters(design)
    return IntegrityStats(
        collisions=sum(share > COLLISION for *_, share in pairs),
        max_collision=max((share for *_, share in pairs), default=0.0),
        cut_off=sum(o > CUT_OFF or c > CUT_OFF for _, o, c in lost),
        max_outside=max((o for _, o, _ in lost), default=0.0),
        max_covered=max((c for *_, c in lost), default=0.0),
    )
