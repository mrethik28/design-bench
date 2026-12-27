"""Every Tier 1 score for one design.

- Integrity: one score for plain mistakes (1 = none), with what each cost.
- Arrangement, Spacing, Color: how well the design fits each level of the
  boring (1) -> fun (5) scale, the best-fitting level, and a continuous reading.
- Typography: style signals only (no fitted levels; see the README).
"""

from __future__ import annotations

from dataclasses import asdict, dataclass

from PIL import Image, ImageDraw, ImageFont

from desbench.data.render import render
from desbench.data.schema import Design
from desbench.metrics import alignment, color, integrity, levels, spacing, typography

AREAS = ("arrangement", "spacing", "color")  # areas with fitted level targets

LABELS = {
    "low_contrast": "nearly invisible text",
    "tiny_text": "unreadable text",
    "near_misses": "near-miss alignment",
    "tight_lines": "squeezed lines",
    "rhythm_slips": "rhythm slip",
    "cramped": "cramped text",
    "edge_crowded": "text crammed against an edge",
    "collisions": "colliding letters",
    "cut_off": "cut-off text",
    "many_fonts": "four or more fonts",
}


@dataclass
class AreaScore:
    levels: list[float]  # fit at levels 1..5, each 0..1
    best: int  # best-fitting level
    expected: float  # fit-weighted mean level, e.g. 2.4


@dataclass
class Scorecard:
    design_id: str
    integrity: float
    mistakes: dict[str, int]  # checks that fired, with counts
    areas: dict[str, AreaScore | None]  # None if no measure applies (e.g. no content)
    typography: dict[str, float | int | None]

    def to_dict(self) -> dict:
        return asdict(self)

    def text(self) -> str:
        lines = [f"Integrity  {self.integrity:.2f}"]
        for check, n in self.mistakes.items():
            cost = 1 - (1 - integrity.COSTS[check]) ** n
            lines.append(f"  {LABELS[check]} x{n}  (-{cost:.0%})")
        if not self.mistakes:
            lines.append("  no mistakes found")
        lines += ["", "Style, boring 1 -> 5 fun     1     2     3     4     5   fits"]
        for area, a in self.areas.items():
            if a is None:
                lines.append(f"  {area.capitalize():<26} (nothing to measure)")
                continue
            fits = "  ".join(f"{s:.2f}" for s in a.levels)
            lines.append(f"  {area.capitalize():<26} {fits}   {a.best}  ({a.expected:.1f})")
        t = self.typography
        lines += ["", "Typography signals"]
        lines.append(f"  fonts {t['n_fonts']}, size contrast {_fmt(t['size_contrast'], 'x')}")
        lines.append(
            f"  capitals {_pct(t['caps_share'])}, spaced out {_pct(t['spaced_share'])}, "
            f"bold {_pct(t['bold_share'])}, display/script {_pct(t['expressive_share'])}"
        )
        return "\n".join(lines)


def _pct(v: float | None) -> str:
    return "-" if v is None else f"{v:.0%}"


def _fmt(v: float | None, unit: str = "") -> str:
    return "-" if v is None else f"{v:.1f}{unit}"


def scorecard(design: Design) -> Scorecard:
    stats = {
        "arrangement": alignment.measure(design),
        "spacing": spacing.measure(design),
        "typography": typography.measure(design),
        "color": color.measure(design),
        "integrity": integrity.measure(design),
    }
    counts = integrity.counts(
        stats["arrangement"],
        stats["spacing"],
        stats["typography"],
        stats["color"],
        stats["integrity"],
    )
    areas: dict[str, AreaScore | None] = {}
    for area in AREAS:
        fit = levels.level_scores(stats[area].to_dict(), levels.load(area))
        areas[area] = (
            None
            if fit is None
            else AreaScore(fit, levels.best_level(fit), levels.expected_level(fit))
        )
    ty = stats["typography"]
    return Scorecard(
        design_id=design.id,
        integrity=integrity.score(counts),
        mistakes={c: n for c, n in counts.items() if n},
        areas=areas,
        typography={
            k: getattr(ty, k)
            for k in (
                "n_fonts",
                "size_contrast",
                "headline_scale",
                "caps_share",
                "spaced_share",
                "bold_share",
                "expressive_share",
            )
        },
    )


# --- picture -----------------------------------------------------------------

PANEL = 520
BG, INK, MUTED, BAR, BEST, BAD = "#ffffff", "#1d1d1f", "#6e6e73", "#d2d2d7", "#3b5bdb", "#d9480f"


def _font(size: int) -> ImageFont.ImageFont:
    return ImageFont.load_default(size=size)


def picture(design: Design, card: Scorecard, size: int = 640) -> Image.Image:
    """The design next to its scorecard, as one image."""
    art = render(design, max_side=size).convert("RGB")
    h = max(art.height, 560)
    img = Image.new("RGB", (art.width + PANEL, h), BG)
    img.paste(art, (0, (h - art.height) // 2))
    d = ImageDraw.Draw(img)
    x, y = art.width + 32, 28

    d.text((x, y), "Integrity", font=_font(16), fill=MUTED)
    d.text((x, y + 20), f"{card.integrity:.2f}", font=_font(40), fill=INK)
    y += 72
    for check, n in card.mistakes.items():
        d.text((x, y), f"{LABELS[check]} x{n}", font=_font(14), fill=BAD)
        y += 20
    if not card.mistakes:
        d.text((x, y), "no mistakes found", font=_font(14), fill=MUTED)
        y += 20

    y += 18
    d.text((x, y), "Style   boring 1 ... 5 fun", font=_font(16), fill=MUTED)
    y += 30
    bar_w, gap, bar_h = 56, 8, 44
    for area, a in card.areas.items():
        d.text((x, y), area.capitalize(), font=_font(15), fill=INK)
        if a is None:
            d.text((x + 120, y), "nothing to measure", font=_font(13), fill=MUTED)
            y += 30
            continue
        d.text((x + 120, y + 1), f"fits {a.best}  ({a.expected:.1f})", font=_font(13), fill=MUTED)
        y += 22
        for i, s in enumerate(a.levels):
            bx = x + i * (bar_w + gap)
            fill = BEST if i + 1 == a.best else BAR
            d.rectangle([bx, y + bar_h * (1 - s), bx + bar_w, y + bar_h], fill=fill)
            d.text((bx + bar_w // 2 - 4, y + bar_h + 3), str(i + 1), font=_font(12), fill=MUTED)
        y += bar_h + 28

    t = card.typography
    d.text((x, y), "Typography", font=_font(15), fill=INK)
    y += 22
    for line in (
        f"fonts {t['n_fonts']}   size contrast {_fmt(t['size_contrast'], 'x')}",
        f"capitals {_pct(t['caps_share'])}   bold {_pct(t['bold_share'])}",
        f"spaced out {_pct(t['spaced_share'])}   display/script {_pct(t['expressive_share'])}",
    ):
        d.text((x, y), line, font=_font(13), fill=MUTED)
        y += 18
    return img
