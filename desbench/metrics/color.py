"""Color measurements, taken from the rendered design (photos included: their
colors are part of what you see).

Integrity (same at every level):
- low_contrast: text whose letters barely stand out from what's right behind
  them (WCAG contrast ratio, per pixel, text layer vs. the layers below it).
  Only nearly invisible text counts (see LOW_CONTRAST).

Style signals (boring -> fun):
- chroma: how vivid the colors are on average (0 grey .. 1 pure color).
- colorfulness: Hasler & Suesstrunk's measure of how much varied, vivid color
  an image has (0 = greyscale, ~100+ = very colorful).
- n_colors: distinct colors covering at least 2% of the canvas.
- hue_spread: 0 = one hue, 1 = hues all around the wheel (chromatic pixels only).
- lightness_range: spread of lightness, dark-to-light (0..1).
- neon_share: share of the canvas in extremely vivid color.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, replace

import numpy as np
from PIL import Image

from desbench.data.render import render
from desbench.data.schema import Design, Element
from desbench.metrics.typography import text_elements

SIZE = 256  # render size for whole-design color measures
TEXT_SIZE = 768  # render size for contrast (small text needs the resolution)
# Only nearly invisible text is a mistake. WCAG's 3:1 flags 36% of professional
# templates, and a size-tiered rule (3 / 2 / 1.5) still disagreed with the eye on
# 8 of 12 designs: readable low-contrast text is a style choice, and whether it
# reads depends on more than contrast (two texts at 1.6 and 1.7 were judged
# differently). min_contrast is kept as a signal for Tiers 2 and 3.
LOW_CONTRAST = 1.25
MIN_SHARE = 0.02  # a color must cover this much of the canvas to count
SAME_COLOR = 12.0  # colors closer than this (CIELAB distance) are the same color
CHROMATIC = 0.15  # chroma above this has a meaningful hue
NEON = 0.85  # chroma above this, at high brightness, is neon


@dataclass
class ColorStats:
    # Integrity
    min_contrast: float | None  # lowest text contrast in the design
    low_contrast: int  # nearly invisible text elements
    # Style signals
    chroma: float
    colorfulness: float
    n_colors: int
    hue_spread: float | None  # None if (almost) nothing has a hue
    lightness_range: float
    neon_share: float

    def to_dict(self) -> dict:
        return asdict(self)


# --- color science helpers -------------------------------------------------


def _linear(rgb: np.ndarray) -> np.ndarray:
    """sRGB (0..1) -> linear light."""
    return np.where(rgb <= 0.04045, rgb / 12.92, ((rgb + 0.055) / 1.055) ** 2.4)


def luminance(rgb: np.ndarray) -> np.ndarray:
    """Relative luminance (WCAG) of sRGB values in 0..1, last axis = RGB."""
    return _linear(rgb) @ np.array([0.2126, 0.7152, 0.0722])


def contrast_ratio(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    la, lb = luminance(a), luminance(b)
    return (np.maximum(la, lb) + 0.05) / (np.minimum(la, lb) + 0.05)


def to_lab(rgb: np.ndarray) -> np.ndarray:
    """sRGB (0..1) -> CIELAB (D65)."""
    m = np.array([[0.4124, 0.3576, 0.1805], [0.2126, 0.7152, 0.0722], [0.0193, 0.1192, 0.9505]])
    xyz = _linear(rgb) @ m.T / np.array([0.95047, 1.0, 1.08883])
    f = np.where(xyz > 0.008856, np.cbrt(xyz), 7.787 * xyz + 16 / 116)
    return np.stack(
        [116 * f[..., 1] - 16, 500 * (f[..., 0] - f[..., 1]), 200 * (f[..., 1] - f[..., 2])],
        axis=-1,
    )


def _hsv(rgb: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Hue (radians), chroma (max - min) and value, for sRGB in 0..1."""
    mx, mn = rgb.max(-1), rgb.min(-1)
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    # Hue from the standard opponent-axis formula; undefined (0) for greys.
    hue = np.arctan2(np.sqrt(3) * (g - b), 2 * r - g - b)
    return hue, mx - mn, mx


# --- measures --------------------------------------------------------------


def _pixels(design: Design, size: int = SIZE) -> np.ndarray:
    img = render(design, max_side=size).convert("RGB")
    return np.asarray(img, dtype=np.float64).reshape(-1, 3) / 255


def colorfulness(rgb: np.ndarray) -> float:
    """Hasler & Suesstrunk (2003), on 0..255 values."""
    r, g, b = (rgb * 255).T
    rg, yb = r - g, 0.5 * (r + g) - b
    return float(np.hypot(rg.std(), yb.std()) + 0.3 * np.hypot(rg.mean(), yb.mean()))


def palette(rgb: np.ndarray) -> list[tuple[np.ndarray, float]]:
    """Main colors (CIELAB) with the share of the canvas each covers."""
    img = Image.fromarray((rgb.reshape(1, -1, 3) * 255).astype(np.uint8))
    q = img.quantize(colors=16, method=Image.Quantize.MEDIANCUT)
    counts = np.bincount(np.asarray(q).ravel(), minlength=16) / rgb.shape[0]
    pal = np.array(q.getpalette()[: 16 * 3], dtype=np.float64).reshape(-1, 3) / 255
    merged: list[tuple[np.ndarray, float]] = []
    for i in np.argsort(-counts):
        if counts[i] == 0:
            continue
        lab = to_lab(pal[i])
        for j, (c, share) in enumerate(merged):
            if np.linalg.norm(c - lab) < SAME_COLOR:
                merged[j] = (c, share + counts[i])
                break
        else:
            merged.append((lab, counts[i]))
    return merged


def hue_spread(rgb: np.ndarray) -> float | None:
    hue, chroma, _ = _hsv(rgb)
    keep = chroma > CHROMATIC
    if keep.mean() < MIN_SHARE:
        return None
    w = chroma[keep]
    vec = np.average(np.exp(1j * hue[keep]), weights=w)
    return float(1 - abs(vec))  # circular variance


def _is_copy(a: Element, b: Element) -> bool:
    """Same words, overlapping: a shadow or outline copy of the text."""
    same = a.text.strip().lower() == b.text.strip().lower()
    overlap = min(a.right, b.right) > max(a.left, b.left) and min(a.bottom, b.bottom) > max(
        a.top, b.top
    )
    return b.is_text and same and overlap


def text_contrast(design: Design) -> list[tuple[Element, float]]:
    """Median contrast of each text element's letters against what's behind them.
    Text too small to have solid letter pixels at TEXT_SIZE is skipped."""
    out = []
    elements = design.elements
    for el, _ in text_elements(design):
        i = next(k for k, e in enumerate(elements) if e is el)
        if any(_is_copy(el, e) for e in elements[i + 1 :]):
            continue  # a shadow or outline under the real text, not text to read
        # Behind = the non-text layers below. Other text is left out: designers
        # stack offset copies of the same text as a shadow, which would make the
        # letters look identical to what's "behind" them.
        backdrop = [e for e in elements[:i] if not e.is_text]
        below = np.asarray(render(design.with_elements(backdrop), TEXT_SIZE).convert("RGB"), float)
        above = np.asarray(
            render(design.with_elements([*backdrop, el]), TEXT_SIZE).convert("RGB"), float
        )
        # Where the letters are, even if the text itself is faint (that's the point).
        solid = replace(el, opacity=1.0)
        ink = render(design.with_elements([solid]), TEXT_SIZE, background=(0, 0, 0, 0))
        core = np.asarray(ink.getchannel("A")) > 200  # solid parts of the letters
        if core.sum() < 4:
            continue
        ratios = contrast_ratio(above[core] / 255, below[core] / 255)
        out.append((el, float(np.median(ratios))))
    return out


def low_contrast(design: Design) -> list[tuple[Element, float]]:
    """Nearly invisible text elements."""
    return [(el, c) for el, c in text_contrast(design) if c < LOW_CONTRAST]


def measure(design: Design) -> ColorStats:
    rgb = _pixels(design)
    _, chroma, value = _hsv(rgb)
    lightness = to_lab(rgb)[:, 0] / 100
    contrast = text_contrast(design)
    contrasts = [c for _, c in contrast]
    return ColorStats(
        min_contrast=min(contrasts) if contrasts else None,
        low_contrast=sum(c < LOW_CONTRAST for _, c in contrast),
        chroma=float(chroma.mean()),
        colorfulness=colorfulness(rgb),
        n_colors=sum(share >= MIN_SHARE for _, share in palette(rgb)),
        hue_spread=hue_spread(rgb),
        lightness_range=float(np.percentile(lightness, 95) - np.percentile(lightness, 5)),
        neon_share=float(((chroma > NEON) & (value > 0.85)).mean()),
    )
