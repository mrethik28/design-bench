from PIL import Image

from desbench.data.schema import Design, Element, ElementType
from desbench.scorecard import AREAS, picture, scorecard


def text(left, top, words="Hello", **kw) -> Element:
    img = Image.new("RGBA", (20, 6), (0, 0, 0, 255))
    return Element(ElementType.TEXT, left, top, 300, 60, image=img, text=words,
                   font="Montserrat", font_size=50.0, **kw)  # fmt: skip


def design():
    bg = Element(ElementType.BACKGROUND, 0, 0, 1000, 1000,
                 image=Image.new("RGBA", (10, 10), (255, 255, 255, 255)))  # fmt: skip
    return Design("t", 1000, 1000, [bg, text(100, 100), text(100, 200, "World")])


def test_scorecard_has_every_part():
    card = scorecard(design())
    assert 0 <= card.integrity <= 1
    assert set(card.areas) == set(AREAS)
    for a in card.areas.values():
        assert a is None or (len(a.levels) == 5 and 1 <= a.best <= 5)
    assert card.typography["n_fonts"] == 1


def test_mistakes_lower_integrity_and_are_listed():
    clean = scorecard(design())
    bad = design()
    bad.elements.append(text(110, 210, "Overlap"))  # letters on letters
    card = scorecard(bad)
    assert "collisions" in card.mistakes and card.integrity < clean.integrity


def test_text_and_picture_render():
    card = scorecard(design())
    assert "Integrity" in card.text() and "Arrangement" in card.text()
    img = picture(design(), card, size=300)
    assert img.width > 300
