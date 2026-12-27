"""Vendor-neutral screen model shared by every HMI backend.

A backend turns one vendor's project file into these dataclasses; the layout
checker and the renderer only ever see this model. Unknown values stay None
rather than being guessed, and the checks skip what they cannot measure.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field

# role: what the operator does with the item. Checks key on this, never on the
# vendor's type name.
#   button  - operator actuates it (switch, function key, page button)
#   field   - numeric/text entry or read-out
#   display - read-only value or bar
#   lamp    - state indicator
#   text    - static caption
#   shape   - drawn rectangle/line/image used as decoration or a card
#   other   - recognised but not classified
ROLES = ("button", "field", "display", "lamp", "text", "shape", "other")

RGB = tuple[int, int, int]


@dataclass
class Item:
    name: str
    vendor_type: str
    role: str
    left: float | None
    top: float | None
    width: float | None
    height: float | None
    text: str = ""
    binding: str | None = None
    fore_color: RGB | None = None
    back_color: RGB | None = None
    font_px: float | None = None
    writes: bool = False  # pressing it writes a tag, so without a binding it does nothing

    @property
    def measured(self) -> bool:
        return None not in (self.left, self.top, self.width, self.height)

    @property
    def right(self) -> float:
        return self.left + self.width

    @property
    def bottom(self) -> float:
        return self.top + self.height


@dataclass
class Screen:
    name: str
    width: int
    height: int
    background: RGB | None
    items: list[Item] = field(default_factory=list)


@dataclass
class Project:
    backend: str
    source: str
    screens: list[Screen]
    notes: list[str] = field(default_factory=list)
    missing_screens: list[str] = field(default_factory=list)  # referenced by the project but not read

    def to_dict(self) -> dict:
        return asdict(self)


# CSS colour keywords seen in vendor files. Unknown names stay None.
_NAMED = {
    "black": (0, 0, 0), "white": (255, 255, 255), "red": (255, 0, 0),
    "green": (0, 128, 0), "blue": (0, 0, 255), "yellow": (255, 255, 0),
    "gray": (128, 128, 128), "grey": (128, 128, 128),
}


def parse_hex_rgb(value: str | None) -> RGB | None:
    """'#RRGGBB' or a basic CSS colour name -> (r, g, b); anything else -> None."""
    if not value:
        return None
    text = value.strip()
    if text.startswith("#") and len(text) == 7:
        try:
            return (int(text[1:3], 16), int(text[3:5], 16), int(text[5:7], 16))
        except ValueError:
            return None
    return _NAMED.get(text.lower())
