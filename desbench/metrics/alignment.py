"""Alignment measurements (Tier 1). Measures only; scoring per level lives elsewhere.

An "alignment line" is an invisible line that two or more units share: the same
left edge, right edge or center (vertical lines), or the same top, bottom or
middle (horizontal lines). The canvas's horizontal center counts as a line too:
centering on the canvas is an alignment. (Not its vertical middle: designers
deliberately sit content a little above it, at the optical center.)

Vertical edges only count where they were placed on purpose: left-aligned text
fixes its left edge only, right-aligned its right edge, centered text its center.

A *unit* is what a viewer aligns by eye: usually one element, but elements
sitting side by side in a row (a "$" and its number, an icon and its label) form
one unit, measured on their combined box.

A *near miss* is a pair of units that almost, but don't, share an edge: close
enough to look intended, far enough to look wrong. Only content (text, photos,
groups) is checked for near misses; decorative shapes are a matter of taste.

Tolerances are fractions of the canvas side, with a pixel floor and extra slack
for large text, whose letters carry side spacing. Starting values, tuned by eye
against Crello designs.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from itertools import combinations

from desbench.data.schema import Design, Element, ElementType
from desbench.metrics.geometry import Box, canvas_box, components, is_rotated, layout_elements

EXACT_TOL = 0.004  # ≈ 4 px on a 1080 px canvas
NEAR_MISS_TOL = 0.015  # ≈ 16 px on a 1080 px canvas
MIN_EXACT_PX = 3.0  # floor: layer pixels are only this precise on small canvases
GLYPH_SLACK = 0.1  # extra edge tolerance per px of font size, for letter side spacing
LARGE_SHAPE = 0.2  # non-text units over this share of the canvas frame the layout
CENTER_REL = 0.025  # centering tolerance as a share of the element's own size
CENTER_CAP = 0.01  # ...but never more than this share of the canvas: an offset is still an offset
NEAR_REL = 0.4  # a near miss must also be under this share of the smaller unit's size

# Grouping side-by-side elements into one unit.
ROW_OVERLAP = 0.5  # share of the shorter element's height the two must share
ROW_GAP = 0.6  # max horizontal gap, as a share of the shorter element's height
SUPERSCRIPT = 0.25  # a deeply overlapping element this much smaller still joins
ICON_HEIGHT = 1.5  # a non-text element joins text only if at most this × the text height

X_EDGES = {"left": lambda b: b.left, "center_x": lambda b: b.cx, "right": lambda b: b.right}
Y_EDGES = {"top": lambda b: b.top, "center_y": lambda b: b.cy, "bottom": lambda b: b.bottom}
CONTENT = (ElementType.TEXT, ElementType.IMAGE, ElementType.SVG_MASK)

STRADDLE_RANGE = (0.05, 0.95)  # share of a text's area over a photo that counts as straddling
TEXT_OVERLAP = 0.25  # overlap with other text, as a share of the smaller, that counts
VERTICAL_FROM = 80  # degrees: a turn this large reads as vertical text, not a tilt
CANVAS = -1  # index of the virtual canvas unit in line memberships


@dataclass
class Unit:
    box: Box
    members: list[Element]
    is_text: bool  # contains text
    is_content: bool  # text, a photo, or a group
    x_edges: frozenset[str]  # vertical edges placed on purpose (see _intended_x_edges)
    font_size: float  # largest font in the unit (0 if none)
    large: bool  # a big non-text shape that frames the layout

    @property
    def slack(self) -> float:
        return GLYPH_SLACK * self.font_size


@dataclass
class NearMiss:
    a: Box
    b: Box  # the canvas box when the miss is against the canvas center
    axis: str  # "x": left/center/right edges; "y": top/middle/bottom edges
    edge: str  # the edge kind with the smallest offending gap
    gap: float  # px


@dataclass
class AlignmentStats:
    n_elements: int  # elements taking part in the layout (backdrops excluded)
    n_upright: int  # of those, not rotated; only these are checked for alignment
    n_units: int  # upright elements after grouping side-by-side ones
    vertical_lines: int  # shared left / center / right lines, incl. canvas center
    positions_per_unit: (
        float | None
    )  # distinct horizontal positions / content units; None if none upright
    horizontal_lines: int  # shared top / middle / bottom lines, incl. canvas middle
    aligned_share: float | None  # content elements on a vertical line; None if none upright
    near_miss_pairs: int  # unit pairs (or unit vs canvas center) that almost align
    near_miss_slips: int  # near misses grouped by shared units: one misplaced unit = one slip
    near_miss_share: float  # share of content units involved in a near miss
    tilted_share: float  # elements tilted 1-80 degrees (playful)
    vertical_share: float  # elements turned to vertical, 80-90 degrees (tidy side text)
    max_tilt: float  # largest tilt in degrees, vertical elements excluded (0-80)
    text_align_kinds: int  # distinct alignments among multi-line text blocks
    straddle_share: float  # text partly over a photo or overlapping other text (see _straddles)

    def to_dict(self) -> dict:
        return asdict(self)


# --- units -------------------------------------------------------------------


def _same_row(a: tuple[Element, Box], b: tuple[Element, Box]) -> bool:
    (ea, ba), (eb, bb) = a, b
    if not (ea.is_text or eb.is_text):
        return False
    shorter = min(ba.height, bb.height)
    if shorter <= 0:
        return False
    if not (ea.is_text and eb.is_text):  # icon next to text
        text, other = (ba, bb) if ea.is_text else (bb, ba)
        if other.height > ICON_HEIGHT * text.height:
            return False
    v_overlap = min(ba.bottom, bb.bottom) - max(ba.top, bb.top)
    h_gap = max(ba.left, bb.left) - min(ba.right, bb.right)
    if v_overlap < ROW_OVERLAP * shorter or h_gap > ROW_GAP * shorter:
        return False
    if h_gap >= -ROW_GAP * shorter:
        return True  # side by side, touching or slightly overlapping (tight text)
    # Overlapping deeply: a small mark tucked onto a big one ("40" + "%") still
    # reads as one unit; two comparable blocks crashing together is layering.
    return min(ba.area, bb.area) <= SUPERSCRIPT * max(ba.area, bb.area)


def _intended_x_edges(members: list[Element]) -> frozenset[str]:
    """The vertical edges a designer actually placed.

    In multi-line text, left alignment only fixes the left edge (the right edge
    is wherever each line ends); right alignment fixes the right edge; centered
    text fixes its center. A single line hugs its box, so its alignment setting
    is invisible (and usually left at the default): all three edges count, as
    for photos and shapes.
    """
    intended = {"left": "left", "center": "center_x", "right": "right"}
    texts = [e for e in members if e.is_text]
    if not texts or any(e.text_align not in intended or e.line_count < 2 for e in texts):
        return frozenset(X_EDGES)
    return frozenset(intended[e.text_align] for e in texts)


def _units(upright: list[tuple[Element, Box]], design: Design) -> list[Unit]:
    parent = list(range(len(upright)))

    def find(i: int) -> int:
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for i, j in combinations(range(len(upright)), 2):
        if _same_row(upright[i], upright[j]):
            parent[find(i)] = find(j)

    groups: dict[int, list[int]] = {}
    for i in range(len(upright)):
        groups.setdefault(find(i), []).append(i)

    canvas_area = design.width * design.height
    units = []
    for idxs in groups.values():
        members = [upright[i][0] for i in idxs]
        boxes = [upright[i][1] for i in idxs]
        box = Box(
            min(b.left for b in boxes),
            min(b.top for b in boxes),
            max(b.right for b in boxes),
            max(b.bottom for b in boxes),
        )
        is_text = any(e.is_text for e in members)
        units.append(
            Unit(
                box=box,
                members=members,
                is_text=is_text,
                is_content=len(members) > 1 or members[0].type in CONTENT,
                x_edges=_intended_x_edges(members),
                font_size=max((e.font_size for e in members if e.is_text), default=0.0),
                large=not is_text and box.area > LARGE_SHAPE * canvas_area,
            )
        )
    return units


# --- lines -------------------------------------------------------------------


def _exact_tol(dim: float) -> float:
    return max(EXACT_TOL * dim, MIN_EXACT_PX)


def _lines(entries: list[tuple[float, int, float]], base_tol: float) -> list[set[int]]:
    """Group (position, unit, slack) entries into lines shared by 2+ units.

    A line spans at most its tolerance, measured from its first member, so it
    can't drift: 100, 103, 106, 109 is two lines, not one 9 px wide line. The
    tolerance grows with the largest font on the line (letter side spacing).
    """
    lines: list[set[int]] = []
    current: set[int] = set()
    start = slack = 0.0
    for pos, idx, s in sorted(entries):
        if current and pos - start <= max(base_tol, slack, s):
            current.add(idx)
            slack = max(slack, s)
            continue
        if len(current) >= 2:
            lines.append(current)
        current, start, slack = {idx}, pos, s
    if len(current) >= 2:
        lines.append(current)
    return lines


def _center_tol(size: float, dim: float) -> float:
    """Centering is judged relative to the element (a wide line a few px off looks
    fine, a short word doesn't), capped so a wide element can't hide a big offset."""
    return min(CENTER_REL * size, CENTER_CAP * dim)


def _axis_lines(
    units: list[Unit], edges: dict, canvas: Box, dim: float
) -> dict[str, list[set[int]]]:
    """Lines per edge kind. The canvas joins the center lines only."""
    out = {}
    for kind, edge in edges.items():
        if kind.startswith("center"):  # same rule as near misses: relative to own size
            size = (lambda u: u.box.width) if kind == "center_x" else (lambda u: u.box.height)

            def slack(u, size=size):
                return _center_tol(size(u), dim)
        else:

            def slack(u):
                return u.slack

        entries = [
            (edge(u.box), i, slack(u))
            for i, u in enumerate(units)
            if kind in Y_EDGES or kind in u.x_edges
        ]
        if kind == "center_x":
            entries.append((edge(canvas), CANVAS, 0.0))
        out[kind] = _lines(entries, _exact_tol(dim))
    return out


# --- near misses ---------------------------------------------------------------


def _pair_tols(a: Unit, b: Unit | None, axis: str, kind: str, dim: float) -> tuple[float, float]:
    """(exact, near) tolerances for one edge kind of a pair; b is None for the canvas.

    Centering is judged relative to the element itself: a wide line of text 6 px
    off center looks fine, a short word 7 px off doesn't. So for center edges the
    exact tolerance also scales with the smaller unit's size along the axis.

    The near band is capped by that size too: two 10 px tall text rows whose
    bottoms are 10 px apart are separate rows, not a near miss, while a 10 px
    offset between 200 px wide blocks is.
    """
    extent = (lambda u: u.box.width) if axis == "x" else (lambda u: u.box.height)
    size = min(extent(a), extent(b)) if b else extent(a)
    if kind.startswith("center"):
        exact = max(_exact_tol(dim), _center_tol(size, dim))
    else:  # letter side spacing shifts edges, not centers
        exact = max(_exact_tol(dim), a.slack, b.slack if b else 0.0)
    near = min(max(NEAR_MISS_TOL * dim, 2 * exact), NEAR_REL * size)
    return exact, near


def _near_misses(
    units: list[Unit],
    edges: dict,
    lines: dict[str, list[set[int]]],
    canvas: Box,
    axis: str,
    dim: float,
) -> list[NearMiss]:
    """Unit pairs, and units vs the canvas center, that almost share an edge.

    A pair counts when some edge gap is just over the exact tolerance and no
    edge of the pair matches exactly. When two units both already sit on lines
    on this axis they were placed deliberately, so a close edge between them is
    a side effect, unless the two sit on *different lines of the same kind* (two
    left-edge columns 6 px apart look sloppy, not intentional). That exemption
    never applies against the canvas center.

    Skipped: decoration (non-content units), large framing shapes, pairs with no
    text, and overlapping pairs (text on a banner relates by padding instead).
    """
    line_of = {
        kind: {i: n for n, line in enumerate(ls) for i in line} for kind, ls in lines.items()
    }
    on_line = {i for ls in lines.values() for line in ls for i in line}

    def check(i: int, j: int, a: Unit, b: Unit | None, kinds: dict) -> NearMiss | None:
        b_box = b.box if b else canvas
        gaps, close = {}, {}
        for k, f in kinds.items():
            if k in X_EDGES and not (k in a.x_edges and (b is None or k in b.x_edges)):
                continue  # an edge one of them didn't place on purpose
            exact, near = _pair_tols(a, b, axis, k, dim)
            gaps[k] = abs(f(a.box) - f(b_box))
            if gaps[k] <= exact:
                return None  # aligned on this edge
            if gaps[k] <= near:
                close[k] = gaps[k]
        # Being just off the canvas center shows regardless of other alignments,
        # so the "placed deliberately" exemption applies to unit pairs only.
        if b is not None and i in on_line and j in on_line:
            close = {
                k: g
                for k, g in close.items()
                if i in line_of[k] and j in line_of[k] and line_of[k][i] != line_of[k][j]
            }
        if not close:
            return None
        edge = min(close, key=close.get)
        return NearMiss(a.box, b_box, axis, edge, close[edge])

    checkable = [i for i, u in enumerate(units) if u.is_content and not u.large]
    misses = []
    for i, j in combinations(checkable, 2):
        a, b = units[i], units[j]
        if not (a.is_text or b.is_text) or a.box.intersect(b.box).area > 0:
            continue
        if m := check(i, j, a, b, edges):
            misses.append(m)

    # Canvas centering is checked horizontally only: designers place things a
    # little above the vertical middle (the optical center) on purpose.
    center = {k: f for k, f in edges.items() if k == "center_x"}
    for i in checkable if center else []:
        if m := check(i, CANVAS, units[i], None, center):
            misses.append(m)
    return misses


# --- straddling ----------------------------------------------------------------


def _straddles(elements: list[tuple[Element, Box]], units: list[Unit]) -> float:
    """Share of text elements sitting partly over a photo or over other text.

    Text half on, half off a photo (or crossing its edge) is a playful choice;
    text fully inside a photo is an ordinary caption and doesn't count, nor
    does text beside it. Text over text counts when they overlap by a real
    amount (TEXT_OVERLAP), so tightly set lines whose boxes touch don't.
    Elements grouped into one unit ("40" + "%") never count against each other.
    """
    unit_of = {id(e): n for n, u in enumerate(units) for e in u.members}
    content = [(e, b) for e, b in elements if e.type in CONTENT]
    texts = [(e, b) for e, b in content if e.is_text]
    lo, hi = STRADDLE_RANGE
    count = 0
    for e, b in texts:
        for e2, b2 in content:
            if e2 is e or (id(e) in unit_of and unit_of.get(id(e2)) == unit_of[id(e)]):
                continue
            inter = b.intersect(b2).area
            if inter <= 0 or b.area <= 0:
                continue
            if e2.is_text:
                hit = inter / min(b.area, b2.area) > TEXT_OVERLAP
            else:
                hit = lo < inter / b.area < hi
            if hit:
                count += 1
                break
    return count / len(texts) if texts else 0.0


# --- public --------------------------------------------------------------------


@dataclass
class _Analysis:
    elements: list
    upright: list
    units: list[Unit]
    v_lines: dict[str, list[set[int]]]
    h_lines: dict[str, list[set[int]]]
    near_misses: list[NearMiss] = field(default_factory=list)


def _analyze(design: Design) -> _Analysis:
    elements = layout_elements(design)
    upright = [(el, box) for el, box in elements if not is_rotated(el)]
    units = _units(upright, design)
    canvas = Box(0.0, 0.0, float(design.width), float(design.height))
    v_lines = _axis_lines(units, X_EDGES, canvas, design.width)
    h_lines = _axis_lines(units, Y_EDGES, canvas, design.height)
    misses = _near_misses(units, X_EDGES, v_lines, canvas, "x", design.width)
    misses += _near_misses(units, Y_EDGES, h_lines, canvas, "y", design.height)
    return _Analysis(elements, upright, units, v_lines, h_lines, misses)


def near_misses(design: Design) -> list[NearMiss]:
    return _analyze(design).near_misses


def slip_count(misses: list[NearMiss], canvas: Box) -> int:
    """Near misses that share a unit are one slip: a block a few pixels off
    usually near-misses several neighbours at once. Misses against the canvas
    center link only through the unit, not through the canvas."""
    ids: dict[Box, int] = {}
    links = []
    for m in misses:
        a = ids.setdefault(m.a, len(ids))
        b = ids.setdefault(m.b, len(ids)) if m.b != canvas else a
        links.append((a, b))
    return len(set(components(links).values()))


def measure(design: Design) -> AlignmentStats:
    a = _analyze(design)
    n = len(a.elements)

    # Structure is judged on content (text, photos): decoration is taste.
    content_idx = {i for i, u in enumerate(a.units) if u.is_content and not u.large}
    content = [a.units[i] for i in sorted(content_idx)]
    on_vertical = {i for ls in a.v_lines.values() for line in ls for i in line} & content_idx
    content_elements = sum(len(u.members) for u in content)
    aligned_elements = sum(len(a.units[i].members) for i in on_vertical)
    content_boxes = {id(u.box) for u in content}
    missed = {id(b) for m in a.near_misses for b in (m.a, m.b) if id(b) in content_boxes}

    tilts = [min(el.angle % 360, 360 - el.angle % 360) for el, _ in a.elements]
    tilts = [min(t, 180 - t) for t in tilts]  # 170° reads as a 10° tilt
    tilted = [t for t in tilts if 1 <= t < VERTICAL_FROM]
    vertical = [t for t in tilts if t >= VERTICAL_FROM]
    v_lines = sum(len(ls) for ls in a.v_lines.values())
    # Distinct horizontal positions of content. Each content unit takes its
    # main vertical line (the one shared with the most units); positions are
    # the main lines in use plus one per unit on no line. Low = a few lines
    # carry everything (strict); 1.0 = every unit placed on its own (loose).
    all_lines = [line for ls in a.v_lines.values() for line in ls]
    main_lines = {
        max((n for n, line in enumerate(all_lines) if i in line), key=lambda n: len(all_lines[n]))
        for i in on_vertical
    }
    positions = len(main_lines) + len(content) - len(on_vertical)
    multiline = {el.text_align for el, _ in a.elements if el.is_text and el.line_count >= 2}

    return AlignmentStats(
        n_elements=n,
        n_upright=len(a.upright),
        n_units=len(a.units),
        vertical_lines=v_lines,
        positions_per_unit=positions / len(content) if content else None,
        horizontal_lines=sum(len(ls) for ls in a.h_lines.values()),
        aligned_share=aligned_elements / content_elements if content_elements else None,
        near_miss_pairs=len(a.near_misses),
        near_miss_slips=slip_count(a.near_misses, canvas_box(design)),
        near_miss_share=len(missed) / len(content) if content else 0.0,
        tilted_share=len(tilted) / n if n else 0.0,
        vertical_share=len(vertical) / n if n else 0.0,
        max_tilt=max(tilted, default=0.0),
        text_align_kinds=len(multiline),
        straddle_share=_straddles(a.elements, a.units),
    )
