from PIL import Image

from desbench.data.schema import Design, Element, ElementType
from desbench.metrics import integrity

W = H = 1000


def text(left, top, width=200, height=60, words="Hello", **kw) -> Element:
    img = Image.new("RGBA", (20, 6), (0, 0, 0, 255))  # solid block = letters
    return Element(ElementType.TEXT, left, top, width, height, image=img, text=words,
                   font_size=40.0, **kw)  # fmt: skip


def photo(left, top, width=300, height=300) -> Element:
    img = Image.new("RGBA", (10, 10), (120, 120, 120, 255))
    return Element(ElementType.IMAGE, left, top, width, height, image=img)


def stats(*elements):
    return integrity.measure(Design("t", W, H, list(elements)))


def test_separate_texts_do_not_collide():
    s = stats(text(100, 100), text(100, 300, words="World"))
    assert s.collisions == 0 and s.max_collision == 0


def test_overlapping_letters_collide():
    s = stats(text(100, 100), text(150, 120, words="World"))
    assert s.collisions == 1 and s.max_collision > 0.4


def test_share_is_of_the_smaller_text():
    big = text(100, 100, width=600, height=300, words="SALE")
    small = text(150, 150, width=100, height=30, words="now")  # fully on the big one
    assert stats(big, small).max_collision == 1


def test_shadow_copy_is_not_a_collision():
    assert stats(text(100, 100), text(104, 104)).collisions == 0  # same words


def test_text_past_the_edge_is_cut_off():
    s = stats(text(900, 100))  # half of its 200 px past the right edge
    assert s.cut_off == 1 and 0.45 < s.max_outside < 0.55


def test_text_inside_the_canvas_is_not():
    s = stats(text(790, 100))
    assert s.cut_off == 0 and s.max_outside == 0


def test_text_covered_by_a_photo_on_top_is_cut_off():
    s = stats(text(100, 100), photo(200, 0))  # photo covers the right half
    assert s.cut_off == 1 and 0.45 < s.max_covered < 0.55


def test_photo_behind_text_does_not_cover_it():
    s = stats(photo(200, 0), text(100, 100))
    assert s.cut_off == 0 and s.max_covered == 0


def test_score_starts_at_one_and_each_mistake_costs_its_share():
    assert integrity.score({}) == 1
    assert integrity.score({"near_misses": 1}) == 0.85
    assert round(integrity.score({"near_misses": 2}), 4) == 0.7225  # 0.85 squared
    assert round(integrity.score({"low_contrast": 1, "collisions": 1}), 2) == 0.76


def test_every_check_has_a_cost():
    d = Design("t", W, H, [text(100, 100)])
    assert set(integrity.checks(d)) == set(integrity.COSTS)
    assert integrity.score(integrity.checks(d)) == 1
