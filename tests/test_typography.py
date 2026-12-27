from PIL import Image

from desbench.data.schema import Design, Element, ElementType
from desbench.metrics import typography

W = H = 1000


def text(left=100, top=100, width=200, height=50, **kw) -> Element:
    kw.setdefault("text", "Hello")
    kw.setdefault("font", "Montserrat")
    kw.setdefault("font_size", 40.0)
    return Element(
        ElementType.TEXT,
        left,
        top,
        width,
        height,
        image=Image.new("RGBA", (10, 10), (0, 0, 0, 255)),
        **kw,
    )


def stats(*elements, w=W, h=H):
    return typography.measure(Design("t", w, h, list(elements)))


def test_font_categories_cover_google_and_hand_sorted_fonts():
    assert typography.category("Montserrat") == "Sans Serif"
    assert typography.category("playfair display") == "Serif"
    assert typography.category("Blogger Sans") == "Sans Serif"  # sorted by eye
    assert typography.category("Not A Real Font") is None


def test_tiny_text_is_relative_to_the_canvas():
    assert stats(text(font_size=7)).tiny_text == 1  # 0.7% of 1000
    assert stats(text(font_size=7), w=500, h=500).tiny_text == 0  # 1.4% of 500
    assert stats(text(font_size=12)).tiny_text == 0  # small print, not unreadable
    assert stats(text(font_size=12)).smallest_text == 0.012


def test_four_fonts_is_too_many_three_is_not():
    three = [text(top=100 * i, font=f) for i, f in enumerate(["A", "B", "C"])]
    assert not stats(*three).many_fonts
    assert stats(*three, text(top=500, font="D")).many_fonts
    assert stats(*three).n_fonts == 3


def test_same_font_in_different_case_counts_once():
    assert stats(text(font="Montserrat"), text(top=300, font="montserrat")).n_fonts == 1


def test_tight_lines_only_for_multi_line_text():
    assert stats(text(line_count=2, line_height=0.7)).tight_lines == 1
    assert stats(text(line_count=1, line_height=0.7)).tight_lines == 0
    assert stats(text(line_count=2, line_height=0.9)).tight_lines == 0


def test_size_contrast_and_headline_scale():
    s = stats(text(font_size=200), text(top=400, font_size=20))
    assert s.size_contrast == 10
    assert s.headline_scale == 0.2


def test_shares_weigh_by_area():
    big = text(width=400, height=300, text="SALE")  # area 120k, typed in capitals
    small = text(top=600, width=200, height=100, text="details")  # area 20k
    assert round(stats(big, small).caps_share, 3) == round(120 / 140, 3)


def test_caps_flag_counts_even_if_typed_lowercase():
    assert stats(text(text="hello", all_caps=True)).caps_share == 1


def test_spaced_letters_relative_to_font_size():
    assert stats(text(font_size=40, letter_spacing=8)).spaced_share == 1  # 0.2 em
    assert stats(text(font_size=40, letter_spacing=2)).spaced_share == 0  # 0.05 em


def test_expressive_share_ignores_unknown_fonts():
    script = text(font="Pacifico")  # Handwriting
    plain = text(top=300, font="Montserrat")
    unknown = text(top=600, font="Mystery")
    assert stats(script, plain, unknown).expressive_share == 0.5
    assert stats(unknown).expressive_share is None


def test_empty_and_hidden_text_is_ignored():
    s = stats(text(text="   "), text(top=300, opacity=0))
    assert s.n_text == 0 and s.smallest_text is None and s.caps_share is None
