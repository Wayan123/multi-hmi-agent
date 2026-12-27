"""Layout checks over the neutral model. Pure functions, standard library only.

Errors make the verdict "fail"; warnings are advice. Every issue carries a
concrete `fix`, so an agent can apply it and check again.
"""

from __future__ import annotations

from collections import Counter, defaultdict

from .model import Item, Screen

THRESHOLDS = {
    "min_touch": 40,      # px, shorter side of a control the operator presses
    "min_field": 24,      # px, height of a value field
    "min_contrast": 3.0,  # WCAG ratio for text
    "min_font": 12,       # px
    "min_overlap": 2,     # px on both axes before two controls count as overlapping
}

INTERACTIVE = {"button", "field"}
NEEDS_BINDING = {"field", "display", "lamp"}
# Decorations and captions may sit on top of other items by design.
LAYERED = {"text", "shape", "other"}


def _issue(check: str, items: list[str], detail: str, fix: str) -> dict:
    return {"check": check, "items": items, "detail": detail, "fix": fix}


def _luminance(rgb) -> float:
    def channel(value):
        c = value / 255
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4

    r, g, b = (channel(v) for v in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast_ratio(a, b) -> float:
    light, dark = sorted((_luminance(a), _luminance(b)), reverse=True)
    return (light + 0.05) / (dark + 0.05)


def _overlap(a: Item, b: Item) -> tuple[float, float]:
    return (min(a.right, b.right) - max(a.left, b.left),
            min(a.bottom, b.bottom) - max(a.top, b.top))


def _backdrop(index: int, items: list[Item], screen: Screen):
    """Colour behind an item: its own, else the nearest filled item under its centre, else the screen.

    The centre point, not full containment: vendor text boxes routinely poke a
    pixel or two past the bar they sit on.
    """
    item = items[index]
    if item.back_color is not None:
        return item.back_color
    cx, cy = item.left + item.width / 2, item.top + item.height / 2
    for below in reversed(items[:index]):
        if (below.measured and below.back_color is not None
                and below.left <= cx <= below.right and below.top <= cy <= below.bottom):
            return below.back_color
    return screen.background


def check_screen(screen: Screen, thresholds: dict | None = None) -> dict:
    t = {**THRESHOLDS, **(thresholds or {})}
    errors: list[dict] = []
    warnings: list[dict] = []
    items = screen.items
    measured = [i for i, item in enumerate(items) if items[i].measured]

    for i, item in enumerate(items):
        if (item.role in NEEDS_BINDING or item.writes) and not item.binding:
            use = "write" if item.writes else "show"
            warnings.append(_issue(
                "unbound", [item.name], f"{item.role} {item.name} has no tag or address",
                f"bind it to the tag it should {use}, or delete it",
            ))
        if not item.measured:
            continue

        if (item.left < 0 or item.top < 0
                or item.right > screen.width + 0.5 or item.bottom > screen.height + 0.5):
            errors.append(_issue(
                "out_of_bounds", [item.name],
                f"{item.name} spans ({item.left:.0f},{item.top:.0f})-({item.right:.0f},{item.bottom:.0f}) "
                f"on a {screen.width}x{screen.height} screen",
                f"move or shrink it: keep left>=0, top>=0, left+width<={screen.width}, "
                f"top+height<={screen.height}",
            ))

        if item.role in INTERACTIVE:
            shortest = min(item.width, item.height)
            if item.role == "button" and shortest < t["min_touch"]:
                errors.append(_issue(
                    "touch_target", [item.name],
                    f"{item.name} is {item.width:.0f}x{item.height:.0f} px",
                    f"make both sides at least {t['min_touch']} px",
                ))
            elif item.role == "field" and item.height < t["min_field"]:
                warnings.append(_issue(
                    "small_field", [item.name],
                    f"{item.name} is {item.height:.0f} px high",
                    f"use at least {t['min_field']} px height, {t['min_touch']} px if the operator types into it",
                ))

        if item.text and item.fore_color is not None:
            backdrop = _backdrop(i, items, screen)
            if backdrop is not None:
                ratio = contrast_ratio(item.fore_color, backdrop)
                if ratio < t["min_contrast"]:
                    warnings.append(_issue(
                        "contrast", [item.name], f"text contrast {ratio:.1f}:1",
                        f"darken the text or lighten its background to reach {t['min_contrast']}:1",
                    ))

        if item.text and item.font_px is not None and 0 < item.font_px < t["min_font"]:
            warnings.append(_issue(
                "small_font", [item.name], f"font {item.font_px:g} px",
                f"use at least {t['min_font']} px",
            ))

    for pos, i in enumerate(measured):
        a = items[i]
        for j in measured[pos + 1:]:
            b = items[j]
            if a.role in LAYERED or b.role in LAYERED:
                continue
            if (a.left, a.top, a.width, a.height) == (b.left, b.top, b.width, b.height):
                errors.append(_issue(
                    "coincident", [a.name, b.name], f"{a.name} and {b.name} occupy the same rectangle",
                    f"delete the duplicate or move {b.name}",
                ))
                continue
            dx, dy = _overlap(a, b)
            if dx >= t["min_overlap"] and dy >= t["min_overlap"]:
                errors.append(_issue(
                    "overlap", [a.name, b.name], f"{a.name} and {b.name} overlap by {dx:.0f}x{dy:.0f} px",
                    f"move {b.name} so the two do not share area",
                ))

    for name, count in Counter(item.name for item in items).items():
        if name and count > 1:
            warnings.append(_issue(
                "duplicate_name", [name], f"{count} items are named {name}",
                "give each item a unique name",
            ))

    return {
        "screen": screen.name,
        "size": [screen.width, screen.height],
        "item_count": len(items),
        "unmeasured_items": [item.name for item in items if not item.measured],
        # No touch-target, overlap or binding rule applies to a type the reader does not know.
        "unclassified_items": [{"name": item.name, "vendor_type": item.vendor_type}
                               for item in items if item.role == "other"],
        "verdict": "fail" if errors else "pass",
        "errors": errors,
        "warnings": warnings,
    }


def _shared_bindings(screens: list[Screen]) -> list[dict]:
    """Tags written by several buttons. Usually intended (START on every screen), so information only."""
    buttons = defaultdict(list)
    for screen in screens:
        for item in screen.items:
            if item.writes and item.binding:
                buttons[item.binding].append({"screen": screen.name, "name": item.name})
    return [{"binding": tag, "buttons": users} for tag, users in buttons.items() if len(users) > 1]


def check_project(screens: list[Screen], thresholds: dict | None = None, missing: list[str] | None = None) -> dict:
    """`missing` names screen files the project refers to but the reader could not read."""
    reports = [check_screen(s, thresholds) for s in screens]
    failing = [r["screen"] for r in reports if r["verdict"] == "fail"]
    errors = [_issue("missing_screen", [name], f"screen file {name} was not read, so it was not checked",
                     "restore the file inside the project folder or remove its reference")
              for name in missing or []]
    if not screens and not errors:
        errors.append(_issue("no_screens", [], "the project has no screens, so nothing was checked",
                             "check the path, or add or export a screen in the vendor editor"))

    actions = [issue["fix"] for issue in errors[:1]]
    if failing:
        actions.append(f"fix the errors on {', '.join(failing)} in the vendor editor")
    if actions:
        next_action = "; ".join(actions) + ", then check again"
    else:
        next_action = "all screens pass; warnings are advice"
        partial = sum(len(r["unmeasured_items"]) + len(r["unclassified_items"]) for r in reports)
        if partial:
            next_action += "; some items were not fully checked, see unmeasured_items and unclassified_items"
    return {
        "verdict": "fail" if actions else "pass",
        "screen_count": len(reports),
        "error_count": len(errors) + sum(len(r["errors"]) for r in reports),
        "warning_count": sum(len(r["warnings"]) for r in reports),
        "next_action": next_action,
        "errors": errors,
        "shared_bindings": _shared_bindings(screens),
        "screens": reports,
    }
