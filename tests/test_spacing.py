from PIL import Image

from desbench.data.schema import Design, Element, ElementType
from desbench.metrics import spacing

W = H = 1000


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
    return spacing.measure(Design("t", w, h, list(elements)))


def stack(*gaps, left=100, height=50, **kw):
    """A column of text blocks separated by the given gaps."""
    top, out = 100, [box(left, 100, height=height, **kw)]
    for g in gaps:
        top += height + g
        out.append(box(left, top, height=height, **kw))
    return out


def test_gap_to_the_block_below_is_measured():
    s = stats(*stack(40))
    assert s.n_gaps == 1
    assert s.gap_median == 0.04


def test_even_rhythm_has_no_slips_and_no_variety():
    s = stats(*stack(24, 24, 24))
    assert s.rhythm_slips == 0
    assert s.gap_variety == 0


def test_gap_just_off_a_rhythm_is_a_slip():
    assert stats(*stack(24, 24, 24, 31)).rhythm_slips == 1


def test_clearly_different_gap_is_deliberate():
    # 24, 24, 24, then a 60 px break between sections.
    assert stats(*stack(24, 24, 24, 60)).rhythm_slips == 0


def test_no_rhythm_means_nothing_to_slip_from():
    # Every gap different: consistently loose, not a mistake.
    assert stats(*stack(20, 45, 90, 150)).rhythm_slips == 0


def test_small_gaps_use_a_pixel_tolerance():
    assert stats(*stack(4, 4, 6)).rhythm_slips == 0


def test_blocks_in_different_columns_are_not_neighbours():
    s = stats(box(100, 100), box(600, 300))
    assert s.n_gaps == 0


def test_side_by_side_gap_is_measured():
    s = stats(box(100, 100, width=200), box(400, 100, width=200))
    assert s.n_gaps == 1
    assert s.gap_median == 0.1


def test_overlapping_blocks_have_no_gap():
    assert stats(box(100, 100, height=80), box(100, 150, height=80)).n_gaps == 0


def test_text_against_the_edge_is_crowded():
    s = stats(box(5, 400), box(100, 600))
    assert s.edge_crowded == 1
    assert s.edge_margin == 0.005


def test_cramped_text_blocks():
    tight = stats(*stack(3, height=50, font_size=40))  # 3 px < 0.15 x 40
    roomy = stats(*stack(20, height=50, font_size=40))
    assert tight.cramped == 1
    assert roomy.cramped == 0


def test_coverage_counts_content_not_decoration():
    photo = box(0, 0, width=500, height=500, type=ElementType.IMAGE)
    shape = box(500, 500, width=500, height=500, type=ElementType.SVG)
    s = stats(photo, shape)
    assert abs(s.coverage - 0.25) < 0.01


def test_rhythm_is_read_within_a_stack_only():
    # Left stack with gaps 24, 24; a separate right stack with one 31 px gap.
    left = stack(24, 24, left=100)
    right = [box(600, 100), box(600, 181)]
    assert stats(*left, *right).rhythm_slips == 0


def test_vertical_and_horizontal_gaps_are_not_compared():
    column = stack(24, 24, left=100)
    beside = box(330, 100)  # 30 px to the right of the first block
    assert stats(*column, beside).rhythm_slips == 0


def test_gaps_between_photos_are_not_spacing():
    pieces = [box(100, 100 + 80 * i, height=50, type=ElementType.IMAGE) for i in range(4)]
    s = stats(*pieces)
    assert s.n_gaps == 0


def test_section_break_is_not_a_slip():
    # 80, 80, then 127: about 1.5x the rhythm, a deliberate break between sections.
    assert stats(*stack(80, 80, 127)).rhythm_slips == 0
