"""Omron NB-Designer reader (.nbp project, .whe screen file; DBVersion 160/161).

The .nbp names its HMI screen files (`<HMI URL=".\\HMI0\\HMI0.whe">`). Every
<Window> in a .whe is one screen. A <Part> stores its box as Left/Top/Width/
Height; a <draw> stores start and end points (pos_sx..pos_ey). Colours are
0xRRGGBB.
"""

from __future__ import annotations

from pathlib import Path, PureWindowsPath
import xml.etree.ElementTree as ET

from ..model import Item, Project, Screen

ROLE = {
    "Set Bit": "button", "Function Key": "button", "Direct Window": "button",
    "Set Word": "button", "Multi-State Set": "button",
    "Number Input": "field", "Text Input": "field",
    "Number Display": "display", "Text Display": "display", "Bar": "display", "Meter": "display",
    "Bit Lamp": "lamp", "Word Lamp": "lamp",
}


# Function Key and Direct Window can work without an address.
WRITES = {"Set Bit", "Set Word", "Multi-State Set"}


def _hex_rgb(value: str | None):
    if not value or not value.lower().startswith("0x"):
        return None
    try:
        number = int(value, 16)
    except ValueError:
        return None
    if number > 0xFFFFFF:  # 0xffffffff is used for "no colour"
        return None
    return ((number >> 16) & 0xFF, (number >> 8) & 0xFF, number & 0xFF)


def _int(text):
    try:
        return int(text)
    except (TypeError, ValueError):
        return None


def _box(position: ET.Element | None):
    if position is None:
        return (None,) * 4
    v = {child.tag: _int(child.text) for child in position}
    if "Width" in v:
        return v.get("Left"), v.get("Top"), v.get("Width"), v.get("Height")
    if "Right" in v and None not in (v.get("Left"), v.get("Right"), v.get("Top"), v.get("Bottom")):
        return v["Left"], v["Top"], v["Right"] - v["Left"], v["Bottom"] - v["Top"]
    return (None,) * 4


def _address(part: ET.Element) -> str | None:
    for tag in ("BitAddr", "RegAddr"):
        node = part.find(f"Address/{tag}")
        if node is not None and node.findtext("AddressType"):
            return f"{node.findtext('AddressType')} {node.findtext('AddressValue')}"
    return None


def _part(part: ET.Element) -> Item:
    kind = part.get("Type") or "Part"
    font = part.find("Font")
    label = part.find("Lable/States/State/Text/Font")
    text = (label.text or "").replace("$_enter_$", " ").strip() if label is not None else ""
    size = _int(font.findtext("Size")) if font is not None else (_int(label.get("Size")) if label is not None else None)
    color = (font.findtext("Color") if font is not None else None) or (label.get("Color") if label is not None else None)
    left, top, width, height = _box(part.find("Position"))
    return Item(name=part.get("Name") or kind, vendor_type=kind, role=ROLE.get(kind, "other"),
                left=left, top=top, width=width, height=height, text=text,
                binding=_address(part), fore_color=_hex_rgb(color), font_px=size, writes=kind in WRITES)


def _draw(draw: ET.Element) -> Item:
    kind = draw.get("type") or "draw"
    sx, sy, ex, ey = (_int(draw.get(k)) for k in ("pos_sx", "pos_sy", "pos_ex", "pos_ey"))
    if None in (sx, sy, ex, ey):
        left = top = width = height = None
    else:
        left, top, width, height = min(sx, ex), min(sy, ey), abs(ex - sx), abs(ey - sy)
    is_text = kind == "text"
    fill = draw.get("BackgroundColor") if draw.get("fill") not in (None, "none") else None
    return Item(name=draw.get("name") or kind, vendor_type=f"draw:{kind}",
                role="text" if is_text else "shape",
                left=left, top=top, width=width, height=height,
                text=(draw.get("src") or "") if is_text else "",
                fore_color=_hex_rgb(draw.get("color")) if is_text else None,
                back_color=_hex_rgb(fill),
                font_px=_int(draw.get("VectorFontSize")) if is_text else None)


def _screens(whe: Path) -> list[Screen]:
    root = ET.parse(whe).getroot()
    screens = []
    for window in root.iter("Window"):
        _, _, width, height = _box(window.find("Position"))
        items = []
        parts = window.find("Parts")
        if parts is not None:
            for child in parts:
                if child.tag == "Part":
                    items.append(_part(child))
                elif child.tag == "draw":
                    items.append(_draw(child))
        screens.append(Screen(name=window.get("Name") or "", width=width or 0, height=height or 0,
                              background=_hex_rgb(window.get("BackgroundColor")), items=items))
    return screens


def detect(path, head: bytes) -> bool:
    suffix = path.suffix.lower()
    return (suffix == ".nbp" and b"<NBProject" in head) or (suffix == ".whe" and head.lstrip().startswith(b"<?xml"))


def read(path) -> Project:
    path = Path(path)
    if path.suffix.lower() == ".whe":
        return Project(backend="omron-nb", source=str(path), screens=_screens(path))
    project = ET.parse(path).getroot()
    screens, notes, missing = [], [], []
    for hmi in project.iter("HMI"):
        url = hmi.get("URL")
        if not url:
            continue
        whe = (path.parent / Path(*PureWindowsPath(url).parts)).resolve()
        if path.parent.resolve() not in whe.parents:
            notes.append(f"skipped screen file outside the project folder: {url}")
            missing.append(url)
            continue
        if not whe.is_file():
            notes.append(f"screen file not found: {url}")
            missing.append(url)
            continue
        screens.extend(_screens(whe))
    return Project(backend="omron-nb", source=str(path), screens=screens, notes=notes, missing_screens=missing)
