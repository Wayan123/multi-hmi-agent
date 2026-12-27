"""Haiwell SCADA .hwExport reader (HaiwellScada3 3.50.1.19, Windows/Versions=3).

Each window carries its screen as SVG. A symbol is a <g sym-type=...> whose
transform is `matrix(a,0,0,d,e,f)`: its content is drawn in a local box (the
first sized child, 100x100 for most controls) that the matrix scales and
places. So the on-screen box is (e, f, a*w, d*h). Rotated or skewed symbols
(b or c non-zero) are reported unmeasured instead of approximated.
"""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET

from ..model import Item, Project, Screen, parse_hex_rgb

SVG = "{http://www.w3.org/2000/svg}"
_MATRIX = re.compile(r"matrix\(([^)]*)\)")
_VAR_ATTR = re.compile(r"^[A-Za-z]*Var$")

ROLE = {
    "BitSw": "button", "WordSw": "button", "MutiSw": "button", "FunBtn": "button",
    "WinOpBtn": "button", "SlideSwitch": "button",
    "NumShowIput": "field", "TxtShowIput": "field",
    "HwRuntimeComboBox": "field", "HwRuntimeComboBoxNew": "field",
    "BitLamp": "lamp", "WordLamp": "lamp",
    "TxtBlock": "text",
    "Shape": "shape",
}
# Switch -> the attribute that names the tag it writes. WinOpBtn and FunBtn can work without a tag.
WRITES = {"BitSw": "WrtVar", "WordSw": "WrtVar", "SlideSwitch": "WrtVar", "MutiSw": "StVar"}
SHAPE_TAGS = {"rect": "Rectangle", "ellipse": "Ellipse", "line": "Line", "polygon": "Polygon"}


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _matrix(transform: str | None):
    if not transform:
        return (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)
    m = _MATRIX.search(transform)
    if not m:
        return None
    try:
        values = tuple(float(v) for v in m.group(1).replace(",", " ").split())
    except ValueError:
        return None
    return values if len(values) == 6 else None


IDENTITY = (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)


def _compose(outer, inner):
    """outer then inner, both SVG matrix(a,b,c,d,e,f); None if either is unknown."""
    if outer is None or inner is None:
        return None
    a1, b1, c1, d1, e1, f1 = outer
    a2, b2, c2, d2, e2, f2 = inner
    return (a1 * a2 + c1 * b2, b1 * a2 + d1 * b2,
            a1 * c2 + c1 * d2, b1 * c2 + d1 * d2,
            a1 * e2 + c1 * f2 + e1, b1 * e2 + d1 * f2 + f1)


def _float(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _symbol(g: ET.Element, parent=IDENTITY) -> Item:
    sym = g.get("sym-type")
    name = g.get("hwkey") or g.get("id") or sym
    # A switch can also name a lock tag; only the tag it writes is its binding.
    bindings = [v for k, v in g.attrib.items()
                if (k == WRITES[sym] if sym in WRITES else _VAR_ATTR.match(k)) and v.startswith("$")]
    text = g.get("Txt") or ""
    fore = parse_hex_rgb(g.get("TxtColor"))
    back = parse_hex_rgb(g.get("HWBackColor")) if g.get("HWBackOpacity", "0") not in ("0", "") else None

    box = None
    for child in g.iter():
        if child is g:
            continue
        w, h = _float(child.get("width")), _float(child.get("height"))
        if w and h:
            box = (_float(child.get("x")) or 0.0, _float(child.get("y")) or 0.0, w, h)
            if fore is None:
                fore = parse_hex_rgb(child.get("text-color"))
            # The drawn element is what the runtime paints: a zero fill-opacity
            # means no background even when HWBackColor is configured.
            if child.get("fill-opacity") == "0" or child.get("fill") == "none":
                back = None
            break

    m = _compose(parent, _matrix(g.get("transform")))
    left = top = width = height = None
    if box and m and m[1] == 0 and m[2] == 0:
        a, _, _, d, e, f = m
        x, y, w, h = box
        left, top, width, height = e + a * x, f + d * y, a * w, d * h

    return Item(name=name, vendor_type=sym, role=ROLE.get(sym, "other"),
                left=left, top=top, width=width, height=height,
                text=text, binding=bindings[0] if bindings else None,
                fore_color=fore, back_color=back,
                # font-size is in the symbol's local units and its relation to
                # screen pixels is not established; do not feed the font check.
                font_px=None,
                # How a direct address is stored is not established; do not call it unbound.
                writes=sym in WRITES and g.get(f"{WRITES[sym]}-UseAddr") != "true")


def _shape(el: ET.Element, parent=IDENTITY) -> Item:
    tag = _local(el.tag)
    name = el.get("hwkey") or el.get("id") or tag
    left = top = width = height = None
    m = _compose(parent, _matrix(el.get("transform")))
    if m and m[1] == 0 and m[2] == 0:
        a, _, _, d, e, f = m
        if tag == "rect":
            x, y, w, h = (_float(el.get(k)) for k in ("x", "y", "width", "height"))
            if None not in (x, y, w, h):
                left, top, width, height = e + a * x, f + d * y, a * w, d * h
        elif tag == "ellipse":
            cx, cy, rx, ry = (_float(el.get(k)) for k in ("cx", "cy", "rx", "ry"))
            if None not in (cx, cy, rx, ry):
                left, top, width, height = e + a * (cx - rx), f + d * (cy - ry), 2 * a * rx, 2 * d * ry
    return Item(name=name, vendor_type=SHAPE_TAGS[tag], role="shape",
                left=left, top=top, width=width, height=height,
                back_color=parse_hex_rgb(el.get("fill")))


def _collect(node: ET.Element, parent, items: list[Item]) -> None:
    for child in node:
        tag = _local(child.tag)
        if tag == "g" and child.get("sym-type"):
            items.append(_symbol(child, parent))
        elif tag == "g" and (child.get("id") or "").startswith("Grp_"):
            # Editor group: its matrix applies to every member.
            _collect(child, _compose(parent, _matrix(child.get("transform"))), items)
        elif tag == "g" and child.get("transform") is None and child.get("sign") is None:
            _collect(child, parent, items)  # plain wrapper inside a group
        elif tag in SHAPE_TAGS:
            items.append(_shape(child, parent))


def _items(document: str) -> list[Item]:
    items: list[Item] = []
    _collect(ET.fromstring(document.encode("utf-8")), IDENTITY, items)
    return items


def _dict_entries(element):
    if element is None:
        return
    for entry in element.findall("SerializableDictionary"):
        value = entry.find("value")
        if value is not None:
            yield value


def detect(path, head: bytes) -> bool:
    return path.suffix.lower() == ".hwexport" and b"<HwExportModel" in head


def read(path) -> Project:
    root = ET.parse(path).getroot()
    if root.tag != "HwExportModel":
        raise ValueError(f"{path}: not an HwExportModel")
    screens = []
    for value in _dict_entries(root.find("Windows/DicWinAndDoc")):
        model = value.find("WindowAndDocumentModel")
        window = model.find("Window")
        document = model.findtext("WindowDocument/Document") or ""
        screens.append(Screen(
            name=window.findtext("Name") or "",
            width=int(window.findtext("Width")),
            height=int(window.findtext("Height")),
            background=parse_hex_rgb(window.findtext("CanvasColor")),
            items=_items(document) if document.strip() else [],
        ))
    return Project(backend="haiwell", source=str(path), screens=screens,
                   notes=["Haiwell font sizes are in symbol-local units; font check skipped."])
