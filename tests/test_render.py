import numpy as np
from PIL import Image

from desbench.data.render import render
from desbench.data.schema import Design, Element, ElementType

RED = (255, 0, 0, 255)


def solid(w: int, h: int, color=RED) -> Image.Image:
    return Image.new("RGBA", (w, h), color)


def make(elements, w=100, h=100) -> Design:
    return Design(id="t", width=w, height=h, elements=elements)


def px(img: Image.Image, x: int, y: int):
    return img.getpixel((x, y))


def test_layer_placed_at_its_box():
    el = Element(ElementType.SVG, left=10, top=20, width=30, height=40, image=solid(5, 5))
    img = render(make([el]), max_side=None)
    assert img.size == (100, 100)
    assert px(img, 25, 40) == RED
    assert px(img, 5, 40) == (255, 255, 255, 255)
    assert px(img, 25, 65) == (255, 255, 255, 255)


def test_layer_hanging_off_canvas_is_clipped_not_dropped():
    el = Element(ElementType.IMAGE, left=-50, top=-50, width=100, height=100, image=solid(10, 10))
    img = render(make([el]), max_side=None)
    assert px(img, 10, 10) == RED
    assert px(img, 60, 60) == (255, 255, 255, 255)


def test_later_layers_draw_on_top():
    bottom = Element(ElementType.BACKGROUND, 0, 0, 100, 100, image=solid(1, 1, (0, 0, 255, 255)))
    top = Element(ElementType.TEXT, 40, 40, 20, 20, image=solid(1, 1))
    img = render(make([bottom, top]), max_side=None)
    assert px(img, 50, 50) == RED
    assert px(img, 10, 10) == (0, 0, 255, 255)


def test_opacity_blends_with_background():
    el = Element(ElementType.SVG, 0, 0, 100, 100, opacity=0.5, image=solid(1, 1, (0, 0, 0, 255)))
    r, g, b, _ = px(render(make([el]), max_side=None), 50, 50)
    assert 120 <= r <= 135 and r == g == b


def test_rotation_is_clockwise_about_center():
    # A horizontal bar rotated 90° becomes vertical, still centered on (50, 50).
    el = Element(ElementType.SVG, left=20, top=45, width=60, height=10, angle=90, image=solid(6, 1))
    img = np.asarray(render(make([el]), max_side=None))
    red = (img[..., 0] == 255) & (img[..., 1] < 50)
    ys, xs = np.nonzero(red)
    assert ys.max() - ys.min() > xs.max() - xs.min()
    assert abs(xs.mean() - 50) < 2 and abs(ys.mean() - 50) < 2


def test_max_side_scales_canvas_and_layers():
    el = Element(ElementType.SVG, left=100, top=0, width=100, height=100, image=solid(1, 1))
    img = render(make([el], w=200, h=400), max_side=100)
    assert img.size == (50, 100)
    assert px(img, 40, 10) == RED
    assert px(img, 10, 10) == (255, 255, 255, 255)
