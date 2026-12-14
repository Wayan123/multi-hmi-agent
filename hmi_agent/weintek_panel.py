"""Deterministic cMT3071 panel grammar and offline viewer evidence."""
import math
import re

from .weintek import lamp_macro


SCHEMA = {'type': 'object', 'required': ['description'], 'additionalProperties': False,
          'properties': {'description': {'type': 'string', 'maxLength': 140,
                          'description': 'Panel "Title", 1x6 or 2x3, set on/off, 1–5 trips/putaran, 500–1500 ms'}}}
CLAUSES = {'layout': '1x6|2x3', 'action': 'set (?:on|off)', 'trips': '[1-5] (?:putaran|trips?)',
           'period': '(?:[5-9]00|1[0-5]00) ms'}


def plan_panel(args):
    if not isinstance(args, dict) or args.keys() != {'description'}:
        raise ValueError('Supply only description')
    s = args['description']
    if not isinstance(s, str) or len(s) > 140 or not s.isascii() or not s.isprintable():
        raise ValueError('Expected a short printable panel description')
    head, *clauses = (part.strip() for part in re.split(r',|(?<=") (?:with|dengan) ', s, flags=re.I))
    title = re.fullmatch(r'(?:buat |create )?panel "([A-Za-z0-9][A-Za-z0-9 -]{0,21})"', head, re.I)
    if not title or title[1].endswith(' '):
        raise ValueError('Start with Panel "Title" (1–22 letters, digits, spaces or hyphens)')
    values = {}
    for clause in clauses:
        clause = re.sub(r'^(?:layout |susunan )?([12]) *(?:x|by) *([36])$', r'\1x\2', clause, flags=re.I)
        clause = re.sub(r'^(?:button|tombol) (?=set )|^(?:every|setiap) (?=\d+ ms$)', '', clause, flags=re.I)
        key = next((k for k, pattern in CLAUSES.items() if re.fullmatch(pattern, clause, re.I)), None)
        if not key or key in values:
            raise ValueError('Unknown or repeated clause; use 1x6/2x3, set on/off, 1–5 trips, 500–1500 ms')
        values[key] = clause.lower()
    grid = values.get('layout') == '2x3'
    action = 'Set ON' if values.get('action') == 'set on' else 'Set OFF'
    ms = int(values.get('period', '1000').split()[0])
    trips = int(values.get('trips', '5')[0])
    lamps = []
    for i in range(6):
        x, y = (150 + 216 * (i % 3), 74 + 108 * (i // 3)) if grid else (100 + 106 * i, 134)
        lamps.append(dict(address=f'LB{120+i}', labels=[str(11+i)] * 2, x=x, y=y, width=68, height=69))
    controls = [dict(mode='Toggle', address='LB130', x=75, y=342, width=56, height=106),
                dict(mode=action, address='LB130', x=222, y=362, width=143, height=64),
                dict(mode='Input', address='LW210', x=440, y=374, width=112, height=40),
                dict(mode='Display', address='LW210', x=624, y=374, width=112, height=40)]
    texts = [dict(content=title[1], x=40, y=12, size=24)]
    for x, label in [(70, 'Toggle'), (256, action), (474, 'Input'), (640, 'Display')]:
        texts.append(dict(content=label, x=x, y=302, size=16))
    shape = dict(x=40, y=276, width=720, height=10)
    # Text is auto-sized in the editor. Reserve one full em per character plus padding.
    boxes = lamps + controls + [shape] + [dict(x=t['x'], y=t['y'], width=len(t['content']) * t['size'] * 4 // 3 + 6,
                                                height=t['size'] * 2) for t in texts]
    for i, a in enumerate(boxes):
        if a['x'] + a['width'] > 800 or a['y'] + a['height'] > 480:
            raise ValueError('Panel exceeds window 10')
        for b in boxes[:i]:
            if all(a[p] < b[p] + b[d] and b[p] < a[p] + a[d] for p, d in [('x', 'width'), ('y', 'height')]):
                raise ValueError('Overlapping objects')
    return dict(lamps=lamps, controls=controls, texts=texts, shape=shape, period_ms=ms, trips=trips,
                macro=lamp_macro(120, ms, trips))


def transitions(raw, period):
    changes = []
    previous = None
    for seconds, mask in raw:
        if (type(seconds) not in (float, int) or not math.isfinite(seconds) or not 0 <= seconds <= 120
                or type(mask) is not int or mask not in (0, 1, 2, 4, 8, 16, 32)):
            raise ValueError('Unknown frame, invalid timestamp or simultaneous lights')
        if previous is not None and not 0 < seconds - previous <= min(.3, period / 2):
            raise ValueError('Non-monotone time or excessive observation gap')
        previous = seconds
        if not changes or changes[-1][1] != mask:
            changes.append((seconds, mask))
    if len(changes) < 3 or changes[0][1] != 0 or changes[-1][1] != 0:
        raise ValueError('Expected a dark start, active steps and a dark finish')
    if changes[1][0] - changes[0][0] < .5 or previous - changes[-1][0] < 2.5:
        raise ValueError('Insufficient visible dark endpoints')
    for index, (t, _) in enumerate(changes[1:]):
        if abs(t - changes[1][0] - index * period) > min(.3, period / 2):
            raise ValueError(f'Unexpected timing at transition {index + 1}')
    return changes


def simulation_status(viewer_exit, editor_exit, runtime_exit):
    exits = viewer_exit, editor_exit, runtime_exit
    if all(type(code) is int for code in exits):
        if exits == (0, 0, 0):
            return {}
        if exits in ((0, 10, 0), (0, 10, 62097)):
            return {'warning': f'Simulation-copy editor exited with code 10; viewer 0, '
                               f'com_c30 {runtime_exit}. Vendor meaning unknown.'}
    raise ValueError(f'Unexpected shutdown: viewer={viewer_exit}, simulation editor={editor_exit}, '
                     f'com_c30={runtime_exit}')


def verify_trace(raw, period_ms, trips):
    changes = transitions(raw, period_ms / 1000)
    expected = [0, 1] + [2, 4, 8, 16, 32, 16, 8, 4, 2, 1] * trips + [0]
    if [mask for _, mask in changes] != expected:
        raise ValueError('Viewer sequence does not match the requested round trips')
    return dict(active_steps=len(changes) - 2, samples=len(raw), final_dark_seconds=round(raw[-1][0] - changes[-1][0], 3))
