"""Draw a screen of the neutral model as a wireframe PNG (Pillow) or SVG (no deps).

Vendor editors cannot be screenshotted through an API, so this redraw is how an
agent or a reviewer looks at a layout. It shows boxes, roles, captions and
check findings; it is not a pixel copy of the vendor runtime.
"""

from __future__ import annotations

from pathlib import Path
from xml.sax.saxutils import escape

from .model import Screen

ROLE_COLORS = {
    "button": (30, 136, 229), "field": (0, 150, 136), "display": (96, 125, 139),
    "lamp": (255, 160, 0), "text": (60, 60, 60), "shape": (189, 189, 189), "other": (156, 39, 176),
}
ERROR = (211, 47, 47)

# Captions are often CJK; Pillow's default bitmap font has no such glyphs.
FONT_CANDIDATES = (
    "C:/Windows/Fonts/msyh.ttc", "/mnt/c/Windows/Fonts/msyh.ttc",
    "C:/Windows/Fonts/arialuni.ttf", "/mnt/c/Windows/Fonts/arialuni.ttf",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
)


def _font(image_font):
    for candidate in FONT_CANDIDATES:
        if Path(candidate).is_file():
            try:
                return image_font.truetype(candidate, 12)
            except OSError:
                continue
    return image_font.load_default()


def _flagged(report: dict | None) -> set[str]:
    if not report:
        return set()
    return {name for issue in report.get("errors", []) for name in issue["items"]}


def _label(item) -> str:
    return item.text or item.binding or item.name


def render_png(screen: Screen, path: Path, report: dict | None = None) -> Path:
    from PIL import Image, ImageDraw, ImageFont  # imported lazily: optional dependency

    flagged = _flagged(report)
    image = Image.new("RGB", (max(screen.width, 1), max(screen.height, 1)), screen.background or (255, 255, 255))
    draw = ImageDraw.Draw(image)
    font = _font(ImageFont)
    for item in screen.items:
        if not item.measured:
            continue
        box = [item.left, item.top, item.right, item.bottom]
        colour = ERROR if item.name in flagged else ROLE_COLORS.get(item.role, ROLE_COLORS["other"])
        fill = item.back_color if item.role in ("shape", "text") and item.back_color else None
        draw.rectangle(box, fill=fill, outline=colour, width=3 if item.name in flagged else 1)
        draw.text((item.left + 3, item.top + 2), _label(item)[:40], fill=item.fore_color or colour, font=font)
    path.parent.mkdir(parents=True, exist_ok=True)
    image.save(path, format="PNG")
    return path


def render_svg(screen: Screen, path: Path, report: dict | None = None) -> Path:
    flagged = _flagged(report)

    def rgb(c):
        return f"rgb({c[0]},{c[1]},{c[2]})"

    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{screen.width}" height="{screen.height}">',
             f'<rect width="100%" height="100%" fill="{rgb(screen.background or (255, 255, 255))}"/>']
    for item in screen.items:
        if not item.measured:
            continue
        colour = ERROR if item.name in flagged else ROLE_COLORS.get(item.role, ROLE_COLORS["other"])
        fill = rgb(item.back_color) if item.role in ("shape", "text") and item.back_color else "none"
        width = 3 if item.name in flagged else 1
        parts.append(f'<rect x="{item.left:.1f}" y="{item.top:.1f}" width="{item.width:.1f}" '
                     f'height="{item.height:.1f}" fill="{fill}" stroke="{rgb(colour)}" stroke-width="{width}"/>')
        parts.append(f'<text x="{item.left + 3:.1f}" y="{item.top + 12:.1f}" font-size="11" '
                     f'fill="{rgb(item.fore_color or colour)}">{escape(_label(item)[:40])}</text>')
    parts.append("</svg>")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(parts), encoding="utf-8")
    return path


def render(screen: Screen, out_dir: Path, report: dict | None = None) -> Path:
    """PNG when Pillow is installed, otherwise SVG. Returns the written path."""
    stem = "".join(ch if ch.isalnum() else "_" for ch in screen.name) or "screen"
    try:
        import PIL  # noqa: F401
    except ImportError:
        return render_svg(screen, out_dir / f"{stem}.svg", report)
    return render_png(screen, out_dir / f"{stem}.png", report)
