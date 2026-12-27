"""Typography measurements: the letters themselves.

Tier 1 only catches plain mistakes here and records style signals. Whether fonts
pair well, suit the message or rank the words in the right order is left to
Tier 2 and Tier 3.

Integrity (same at every level):
- tiny_text: text too small to read at all (a safety net, see TINY_TEXT).
- many_fonts: four or more font families. In professional templates this is
  usually a deliberate eclectic style; flagged anyway, Tier 3 forgives it.
- tight_lines: multi-line text with lines squeezed into each other (a safety
  net: never happens in professional templates).

Style signals (boring -> fun, weighed later by Tier 3), shares are of the
visible text area, so a big headline counts more than small print:
- n_fonts, size_contrast (largest / smallest), headline_scale (largest / short
  side), caps_share, spaced_share, bold_share, expressive_share (display and
  handwriting fonts).
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from functools import cache
from pathlib import Path

from desbench.data.schema import Design, Element
from desbench.metrics.geometry import layout_elements

# Safety net only: no professional template goes this small (smallest is 0.9%).
# Small print at 1.2-1.5% is normal in letterheads, resumes and logo taglines;
# text shrunk to cram too much in is a Tier 2 damage, not a size limit.
TINY_TEXT = 0.008  # font size below this share of the short side is unreadable
MANY_FONTS = 4
TIGHT_LINES = 0.8  # line height (multiple of font size) below this squeezes lines together
SPACED = 0.1  # letter spacing above this share of the font size reads as spaced out
EXPRESSIVE = {"Display", "Handwriting"}
FONTS_FILE = Path(__file__).parent / "fonts.json"


@cache
def font_categories() -> dict[str, str]:
    return {k.lower(): v for k, v in json.loads(FONTS_FILE.read_text()).items()}


def category(font: str | None) -> str | None:
    return font_categories().get((font or "").lower())


@dataclass
class TypographyStats:
    n_text: int
    # Integrity
    smallest_text: float | None  # smallest font size, share of the short side
    tiny_text: int
    many_fonts: bool
    tight_lines: int
    # Style signals
    n_fonts: int
    size_contrast: float | None
    headline_scale: float | None
    caps_share: float | None
    spaced_share: float | None
    bold_share: float | None
    expressive_share: float | None  # None when no font has a known category

    def to_dict(self) -> dict:
        return asdict(self)


def _is_caps(el: Element) -> bool:
    letters = [c for c in el.text if c.isalpha()]
    return el.all_caps or (bool(letters) and all(c.isupper() for c in letters))


def _share(items: list[tuple[Element, float]], test) -> float | None:
    total = sum(a for _, a in items)
    return sum(a for e, a in items if test(e)) / total if total else None


def text_elements(design: Design) -> list[tuple[Element, float]]:
    """Visible text with words in it, paired with its visible area."""
    return [
        (el, box.area)
        for el, box in layout_elements(design)
        if el.is_text and el.text.strip() and el.font_size > 0
    ]


def measure(design: Design) -> TypographyStats:
    items = text_elements(design)
    short = min(design.width, design.height)
    sizes = [e.font_size for e, _ in items]
    fonts = {e.font.lower() for e, _ in items if e.font}
    known = [(e, a) for e, a in items if category(e.font)]
    return TypographyStats(
        n_text=len(items),
        smallest_text=min(sizes) / short if sizes else None,
        tiny_text=sum(s / short < TINY_TEXT for s in sizes),
        many_fonts=len(fonts) >= MANY_FONTS,
        tight_lines=sum(e.line_count > 1 and e.line_height < TIGHT_LINES for e, _ in items),
        n_fonts=len(fonts),
        size_contrast=max(sizes) / min(sizes) if sizes else None,
        headline_scale=max(sizes) / short if sizes else None,
        caps_share=_share(items, _is_caps),
        spaced_share=_share(items, lambda e: e.letter_spacing / e.font_size > SPACED),
        bold_share=_share(items, lambda e: e.bold),
        expressive_share=_share(known, lambda e: category(e.font) in EXPRESSIVE),
    )
