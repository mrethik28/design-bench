from PIL import Image

from desbench.data.schema import Design, Element, ElementType
from desbench.metrics import alignment
from desbench.metrics.geometry import visible_box

W = H = 1000  # exact tol = 4 px, near-miss tol = 15 px, canvas center at 500


def box(left, top, width=200, height=50, **kw) -> Element:
    return Element(
        kw.pop("type", ElementType.TEXT),
        left,
        top,
        width,
        height,
        image=Image.new("RGBA", (10, 10), (0, 0, 0, 255)),
        **kw,
    )


def stats(*elements, w=W, h=H):
    return alignment.measure(Design("t", w, h, list(elements)))


# --- lines ---------------------------------------------------------------------


def test_shared_left_edge_is_one_vertical_line():
    s = stats(box(100, 100), box(100, 300, width=400), box(102, 500, width=300))
    assert s.near_miss_pairs == 0
    assert s.aligned_share == 1.0


def test_lines_do_not_drift():
    # 100, 103, 106, 109: each step is within 4 px, but that's two columns 6 px
    # apart, which looks sloppy.
    s = stats(box(100, 100), box(103, 200), box(106, 300), box(109, 400))
    assert s.near_miss_pairs > 0


def test_large_text_gets_slack_for_letter_spacing():
    # 8 px apart: a miss for small text, within side-spacing slack for 300 px letters.
    small = stats(box(100, 100, font_size=40), box(108, 300, font_size=40))
    large = stats(box(100, 100, height=300, font_size=300), box(108, 500, font_size=40))
    assert small.near_miss_pairs == 1
    assert large.near_miss_pairs == 0
    assert large.aligned_share == 1.0


def test_tolerance_has_a_pixel_floor_on_small_canvases():
    # 2.5 px apart on a 300 px canvas: 0.4% would be 1.2 px, the floor is 3 px.
    s = stats(box(10, 10, width=100), box(12.5, 100, width=100), w=300, h=300)
    assert s.near_miss_pairs == 0


def test_centered_on_canvas_counts_as_aligned():
    assert stats(box(400, 100)).aligned_share == 1.0  # center 500


# --- near misses -----------------------------------------------------------------


def test_small_offset_is_a_near_miss():
    s = stats(box(100, 100), box(110, 300, width=400))
    assert s.near_miss_pairs == 1
    assert s.near_miss_share == 1.0


def test_large_offset_is_deliberate_not_a_near_miss():
    assert stats(box(100, 100), box(400, 300, width=400)).near_miss_pairs == 0


def test_other_edges_of_left_aligned_boxes_are_not_near_misses():
    # Same left edge, right edges 10 px apart: normal for left-aligned text.
    assert stats(box(100, 100, width=200), box(100, 300, width=210)).near_miss_pairs == 0


def test_just_off_canvas_center_is_a_near_miss():
    # Like "CHEAPEST" above "Cities in Europe": centered by eye, 7 px off.
    s = stats(box(407, 100), box(300, 300, width=400))  # centers 507 and 500
    assert s.near_miss_pairs >= 1


def test_off_center_shows_even_when_aligned_to_something_else():
    # Right edge shared with a thin rule below it, but 7 px off the canvas center.
    text = box(407, 100)  # center 507, right 607
    rule = box(400, 160, width=207, height=2, type=ElementType.SVG)  # right 607
    assert stats(text, rule).near_miss_pairs >= 1


def test_element_aligned_elsewhere_is_not_a_near_miss():
    # Caption centered under a logo; its left edge happens to sit 12 px from the text column.
    logo = box(130, 100, width=150, type=ElementType.SVG)  # center 205
    caption = box(112, 160, width=186)  # center 205, left 112
    column = [box(100, 300), box(100, 400)]
    assert stats(logo, caption, *column).near_miss_pairs == 0


def test_symbol_and_number_are_aligned_as_one_group():
    # Title centered at 300. "$" + "2100" are centered under it as a pair; the
    # number alone sits 8 px right of the title's center.
    title = box(150, 100, width=300, font_size=40)  # center 300
    dollar = box(250, 205, width=20, height=40, font_size=30)
    number = box(266, 200, width=84, height=50, font_size=40)  # group 250-350: center 300
    group = stats(title, dollar, number)
    alone = stats(title, number)  # number alone: center 308
    assert group.n_units == 2
    assert group.near_miss_pairs == 0
    assert alone.near_miss_pairs == 1


def test_decoration_is_not_checked():
    shapes = stats(box(100, 100, type=ElementType.SVG), box(110, 300, type=ElementType.SVG))
    text_and_shape = stats(box(100, 100), box(110, 300, type=ElementType.SVG))
    assert shapes.near_miss_pairs == 0
    assert text_and_shape.near_miss_pairs == 0


def test_photo_and_text_are_checked():
    s = stats(box(100, 100, type=ElementType.IMAGE, height=200), box(110, 400))
    assert s.near_miss_pairs == 1


def test_text_inside_a_box_is_not_a_near_miss():
    banner = box(100, 100, width=600, height=120, type=ElementType.IMAGE)
    text = box(110, 135, width=580)  # 10 px padding on the left
    assert stats(banner, text).near_miss_pairs == 0


def test_large_framing_photo_is_not_checked():
    photo = box(0, 0, width=990, height=400, type=ElementType.IMAGE)  # 40% of canvas
    assert stats(photo, box(10, 600)).near_miss_pairs == 0


# --- other measurements ------------------------------------------------------------


def test_backdrop_is_ignored():
    backdrop = box(0, 0, width=W, height=H, type=ElementType.IMAGE)
    assert stats(backdrop, box(100, 100), box(100, 300)).n_elements == 2


def test_tilted_and_vertical_elements_are_counted_separately():
    s = stats(
        box(100, 100),
        box(100, 300, angle=-12),
        box(100, 600, angle=170),  # reads as a 10 degree tilt
        box(800, 100, angle=90),  # vertical side text
    )
    assert s.n_upright == 1
    assert s.tilted_share == 0.5
    assert s.vertical_share == 0.25
    assert s.max_tilt == 12


def test_positions_per_unit_is_low_when_positions_are_reused():
    column = stats(*(box(100, 100 + 100 * i) for i in range(5)))
    scattered = stats(*(box(50 + 120 * i, 100 + 100 * i, width=60) for i in range(5)))
    assert column.positions_per_unit == 0.2  # one column for five units
    assert scattered.positions_per_unit == 1.0


def test_positions_per_unit_stays_within_zero_and_one():
    # Units sharing a left edge and a canvas-centered line: one main line each.
    s = stats(box(400, 100, width=200), box(400, 300, width=200), box(420, 500, width=160))
    assert 0 < s.positions_per_unit <= 1


def test_mixed_alignment_counts_only_multiline_text():
    s = stats(
        box(100, 100, text_align="left", line_count=3),
        box(100, 300, text_align="center", line_count=2),
        box(100, 600, text_align="right", line_count=1),
    )
    assert s.text_align_kinds == 2


def test_visible_box_ignores_transparent_padding():
    img = Image.new("RGBA", (100, 100), (0, 0, 0, 0))
    img.paste((0, 0, 0, 255), (20, 10, 80, 90))
    el = Element(ElementType.TEXT, 0, 0, 200, 200, image=img)
    b = visible_box(el)
    assert (b.left, b.top, b.right, b.bottom) == (40, 20, 160, 180)


def test_rows_of_small_text_are_not_near_misses():
    # Two 10 px tall text rows, bottoms 12 px apart: separate rows, not a miss.
    s = stats(box(100, 400, width=80, height=10), box(300, 412, width=80, height=10))
    assert s.near_miss_pairs == 0


def test_centering_tolerance_scales_with_element_width():
    # 7 px off the canvas center: visible on a short word, not on a wide line.
    short = stats(box(457, 100, width=100))  # 2.5% of 100 = 2.5 px -> miss
    wide = stats(box(157, 100, width=700))  # 2.5% of 700 = 17.5 px -> fine
    assert short.near_miss_pairs == 1
    assert wide.near_miss_pairs == 0


def test_left_aligned_text_is_not_checked_for_centering():
    # Like the corporate banner's last line: left-aligned, center happens to sit near the middle.
    left = stats(box(407, 100, text_align="left", line_count=2))
    centered = stats(box(407, 100, text_align="center", line_count=2))
    assert left.near_miss_pairs == 0
    assert centered.near_miss_pairs == 1


def test_left_aligned_pair_is_not_compared_by_centers():
    a = box(100, 100, width=300, text_align="left", line_count=2)  # center 250
    b = box(160, 300, width=200, text_align="left", line_count=2)  # center 260
    assert stats(a, b).near_miss_pairs == 0


def test_vertical_canvas_middle_is_not_a_target():
    # Sitting a little above the middle is deliberate (optical center).
    assert stats(box(300, 465, width=400, height=50)).near_miss_pairs == 0  # middle 490


def test_ragged_right_edges_of_left_aligned_text_are_not_compared():
    a = box(100, 100, width=300, text_align="left", line_count=3)  # right 400
    b = box(100, 300, width=292, text_align="left", line_count=3)  # right 392
    c = box(300, 500, width=100, text_align="center", line_count=2)  # right 400
    assert stats(a, b).near_miss_pairs == 0
    assert stats(a, c).near_miss_pairs == 0


def test_single_line_alignment_setting_is_ignored():
    # One line hugs its box, so "left" is invisible: its center still counts.
    s = stats(box(407, 100, text_align="left", line_count=1))  # center 507
    assert s.near_miss_pairs == 1


def test_text_half_over_a_photo_straddles():
    photo = box(300, 300, width=400, height=300, type=ElementType.IMAGE)
    half_on = box(200, 400, width=200)  # left half off the photo
    inside = box(400, 400, width=200)  # fully inside: an ordinary caption
    assert stats(photo, half_on).straddle_share == 1.0
    assert stats(photo, inside).straddle_share == 0.0


def test_touching_text_lines_do_not_straddle():
    # Tightly set lines whose boxes overlap by a sliver.
    s = stats(box(100, 100, height=50), box(100, 145, height=50))
    assert s.straddle_share == 0.0
    assert stats(box(100, 100, height=50), box(150, 110, height=50)).straddle_share == 1.0


def test_line_measures_not_applicable_when_all_content_is_tilted():
    s = stats(box(100, 100, angle=10), box(100, 300, angle=10))
    assert s.positions_per_unit is None
    assert s.aligned_share is None


def test_wide_element_cannot_hide_a_large_offset():
    # Like "HOMELESS": 740 px wide, 17 px off center. 2.5% of its width would
    # allow 18.5 px; the 1% canvas cap allows 10.
    assert stats(box(147, 100, width=740)).near_miss_pairs == 1  # center 517
    assert stats(box(136, 100, width=740)).near_miss_pairs == 0  # center 506


def test_one_misplaced_block_is_one_slip():
    from desbench.metrics.alignment import NearMiss, slip_count
    from desbench.metrics.geometry import Box

    canvas = Box(0, 0, 1000, 1000)
    off, n1, n2, other = (Box(x, 0, x + 10, 10) for x in (100, 200, 300, 400))
    misses = [NearMiss(off, n1, "x", "left", 3), NearMiss(off, n2, "x", "left", 3)]
    assert slip_count(misses, canvas) == 1  # one block, two neighbours
    misses.append(NearMiss(other, canvas, "x", "center_x", 4))
    assert slip_count(misses, canvas) == 2  # unrelated miss against the canvas
