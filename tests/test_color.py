import numpy as np
from PIL import Image

from desbench.data.schema import Design, Element, ElementType
from desbench.metrics import color

W = H = 200


def layer(rgb, left=0, top=0, width=W, height=H, type=ElementType.SVG, **kw) -> Element:
    img = Image.new("RGBA", (20, 20), (*rgb, 255))
    return Element(type, left, top, width, height, image=img, **kw)


def letters(rgb, **kw) -> Element:
    """A text layer: a solid block standing in for letters."""
    kw.setdefault("text", "Hi")
    kw.setdefault("font_size", 40.0)
    return layer(rgb, 50, 50, 100, 40, type=ElementType.TEXT, **kw)


def stats(*elements):
    return color.measure(Design("t", W, H, list(elements)))


def test_contrast_ratio_matches_wcag():
    black, white = np.array([0.0, 0, 0]), np.array([1.0, 1, 1])
    assert round(float(color.contrast_ratio(black, white)), 1) == 21.0
    assert float(color.contrast_ratio(white, white)) == 1.0


def test_nearly_invisible_text_is_flagged():
    s = stats(layer((200, 200, 200)), letters((180, 180, 180)))
    assert s.low_contrast == 1 and s.min_contrast < 1.25


def test_readable_text_is_not():
    s = stats(layer((255, 255, 255)), letters((20, 20, 20)))
    assert s.low_contrast == 0 and s.min_contrast > 15


def test_contrast_is_against_what_is_right_behind_the_text():
    # White canvas, but a dark panel right behind white text: readable.
    panel = layer((20, 20, 60), 40, 40, 120, 60)
    assert stats(layer((255, 255, 255)), panel, letters((255, 255, 255))).low_contrast == 0


def test_faint_text_counts_as_low_contrast():
    s = stats(layer((255, 255, 255)), letters((0, 0, 0), opacity=0.08))  # ~1.2:1
    assert s.low_contrast == 1


def test_grey_design_has_no_color():
    s = stats(layer((128, 128, 128)))
    assert s.chroma == 0 and s.colorfulness == 0 and s.hue_spread is None
    assert s.n_colors == 1 and s.neon_share == 0


def test_vivid_design_is_colorful_and_neon():
    s = stats(layer((255, 0, 200)))
    assert s.chroma > 0.9 and s.colorfulness > 50 and s.neon_share == 1


def test_hue_spread_one_hue_vs_opposites():
    same = stats(layer((200, 30, 30)), layer((120, 10, 10), 0, 0, 100, 200))
    opposite = stats(layer((200, 30, 30)), layer((30, 200, 200), 0, 0, 100, 200))  # red, cyan
    assert same.hue_spread < 0.01 and opposite.hue_spread > 0.9


def test_similar_shades_count_as_one_color_small_specks_not_at_all():
    s = stats(layer((200, 30, 30)), layer((205, 32, 30), 0, 0, 100, 200))
    assert s.n_colors == 1
    speck = stats(layer((255, 255, 255)), layer((0, 0, 255), 0, 0, 10, 10))  # 0.25%
    assert speck.n_colors == 1


def test_lightness_range():
    flat = stats(layer((128, 128, 128)))
    stark = stats(layer((255, 255, 255)), layer((0, 0, 0), 0, 0, 100, 200))
    assert flat.lightness_range == 0 and stark.lightness_range > 0.95


def test_readable_low_contrast_is_a_style_not_an_error():
    # White on a light blue: about 2.4:1, below WCAG but readable at any size.
    bg = layer((120, 170, 240))
    for size in (4, 80):
        s = stats(bg, letters((255, 255, 255), font_size=size))
        assert s.low_contrast == 0 and 2 < s.min_contrast < 3


def test_a_shadow_copy_of_the_text_does_not_hide_it():
    # White text over a black copy of itself, on blue: readable.
    shadow = letters((0, 0, 0))
    s = stats(layer((40, 80, 200)), shadow, letters((255, 255, 255)))
    assert s.low_contrast == 0


def test_a_shadow_in_the_background_color_is_not_flagged():
    # The shadow copy itself matches the background; only the text on top counts.
    shadow = letters((40, 80, 200))
    s = stats(layer((40, 80, 200)), shadow, letters((255, 255, 255)))
    assert s.low_contrast == 0 and s.min_contrast > 4
