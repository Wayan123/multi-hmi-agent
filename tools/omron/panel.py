"""Original RGB artwork for NB bitmap import. The preview is not a runtime capture."""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

INK = '#112B39'
PAPER = '#F3F6F5'
MUTED = '#405965'
AMBER = '#FFCC66'
GREEN = '#83F5BB'


def _font(size, bold=False):
    if Path('C:/Windows/Fonts/arial.ttf').is_file():
        return ImageFont.truetype('arialbd.ttf' if bold else 'arial.ttf', size)
    return ImageFont.truetype('DejaVuSans-Bold.ttf' if bold else 'DejaVuSans.ttf', size)


def _indicator(size, on, fault=False):
    # Native bitmaps have opaque corners, matched to the panel behind each lamp.
    large = size == 80
    surface = INK if large else PAPER
    bg = (AMBER if fault else GREEN) if on else INK
    image = Image.new('RGB', (size * 3, size * 3), surface)
    draw = ImageDraw.Draw(image)
    edge = size * 3 - 2
    draw.ellipse((1, 1, edge, edge), fill=bg, outline='#AEBDC4' if large else INK, width=5)
    if large:
        draw.text((120, 120), 'ON' if on else 'OFF', fill=INK if on else PAPER,
                  font=_font(54, True), anchor='mm')
    elif on:
        if fault:
            draw.text((48, 47), '!', font=_font(63, True), anchor='mm', fill=INK)
        else:
            draw.line([(24, 47), (42, 65), (72, 30)], fill=INK, width=9)
    else:
        draw.line((27, 48, 69, 48), fill=PAPER, width=8)
    return image.resize((size, size), Image.Resampling.LANCZOS)


def export_graphics(out: Path, indicators: list[dict], preview_mask: int) -> None:
    panel = Image.new('RGB', (800, 480), PAPER)
    draw = ImageDraw.Draw(panel)
    draw.rectangle((0, 88, 799, 309), fill=INK)
    draw.text((36, 17), 'Six-lamp sequence', font=_font(29, True), fill=INK)
    draw.text((38, 55), 'CP2E-E20DR-A   /   Trainer', font=_font(16), fill=MUTED)
    draw.rectangle((590, 24, 762, 63), fill=AMBER)
    draw.text((676, 44), 'SIMULATION', font=_font(19, True), anchor='mm', fill=INK)
    for number, item in enumerate(indicators[:6], 1):
        x = item['x'] + 40
        draw.text((x, 126), f'{number:02}', font=_font(25, True), anchor='mm', fill=PAPER)
        draw.text((x, 272), item['read'], font=_font(16), anchor='mm', fill=PAPER)
    for item in indicators[6:]:
        label = {'Valid': 'Valid frame', 'Complete': 'Complete', 'Conflict': 'Conflict'}[item['name']]
        draw.text((item['x'] + 44, 365), label, font=_font(19, True), anchor='lm', fill=INK)
    draw.line((38, 413, 762, 413), fill='#A3B2B6', width=2)
    draw.text((38, 436), 'Local replay only', font=_font(16, True), fill=MUTED)
    draw.text((762, 436), '5 round trips   /   1 second per step', font=_font(16), anchor='ra', fill=MUTED)
    panel.save(out / 'background.png')
    states = {'lamp_off': _indicator(80, False), 'lamp_on': _indicator(80, True),
              'status_off': _indicator(32, False), 'status_on': _indicator(32, True),
              'conflict_on': _indicator(32, True, True)}
    for name, image in states.items():
        image.save(out / f'{name}.png')
    for i, item in enumerate(indicators):
        if i < 6:
            name = 'lamp_on' if preview_mask & (1 << i) else 'lamp_off'
        else:
            name = 'status_on' if item['name'] == 'Valid' else 'status_off'
        panel.paste(states[name], (item['x'], item['y']))
    panel.save(out / 'preview.png')
