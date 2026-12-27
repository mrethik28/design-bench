"""Dataset-independent representation of a layered graphic design.

Every metric in DesBench works on these types, so a new data source only needs
a loader that produces a `Design`.
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from enum import Enum

from PIL import Image


class ElementType(str, Enum):
    SVG = "svg"
    TEXT = "text"
    IMAGE = "image"
    BACKGROUND = "background"
    SVG_MASK = "svg_mask"


@dataclass
class Element:
    """One layer. Geometry is in canvas pixels; `left`/`top` may be negative."""

    type: ElementType
    left: float
    top: float
    width: float
    height: float
    angle: float = 0.0  # degrees, clockwise, around the element's center
    opacity: float = 1.0
    image: Image.Image | None = None  # pre-rendered RGBA pixels of this layer
    colors: list[str] = field(default_factory=list)

    # Text-only attributes (empty / None for other types).
    text: str = ""
    font: str | None = None
    font_size: float = 0.0
    text_align: str | None = None
    text_colors: list[str] = field(default_factory=list)  # per character
    line_count: int = 0  # rendered lines of text
    bold: bool = False  # most characters bold
    italic: bool = False  # most characters italic
    all_caps: bool = False  # set to display in capitals (whatever was typed)
    line_height: float = 1.0  # multiple of the font size
    letter_spacing: float = 0.0  # extra space between letters, canvas pixels

    @property
    def right(self) -> float:
        return self.left + self.width

    @property
    def bottom(self) -> float:
        return self.top + self.height

    @property
    def center(self) -> tuple[float, float]:
        return (self.left + self.width / 2, self.top + self.height / 2)

    @property
    def is_text(self) -> bool:
        return self.type is ElementType.TEXT

    def moved(self, dx: float = 0.0, dy: float = 0.0) -> Element:
        return replace(self, left=self.left + dx, top=self.top + dy)


@dataclass
class Design:
    """A canvas plus its layers, bottom layer first."""

    id: str
    width: int
    height: int
    elements: list[Element]
    preview: Image.Image | None = None  # reference render from the source, if any
    meta: dict = field(default_factory=dict)

    @property
    def text_elements(self) -> list[Element]:
        return [e for e in self.elements if e.is_text]

    def with_elements(self, elements: list[Element]) -> Design:
        return replace(self, elements=elements)
