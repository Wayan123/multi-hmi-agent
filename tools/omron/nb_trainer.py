"""Prepare local NB macro inputs or check saved lamp geometry and replay samples.

This CLI neither opens an editor nor generates an NB project. Run from the
HMI-AI root with python -m tools.omron.nb_trainer.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from xml.etree.ElementTree import ParseError

from hmi_agent.backends import read_project
from hmi_agent.checks import check_screen

HERE = Path(__file__).resolve().parent
REFERENCE = HERE.parents[1] / 'examples/omron/nb-trainer/replay.json'
MODEL = 'NB7W-TW00B-V1'
# name, LB offset, x, y, side. Coordinates are pixels in the 800 x 480 base window.
INDICATORS = [
    *((f'Lamp{i+1:02}', 100+i, 50+124*i, 160, 80) for i in range(6)),
    ('Complete', 106, 301, 349, 32),
    ('Valid', 107, 40, 349, 32),
    ('Conflict', 108, 558, 349, 32),
]


def verify_trace(samples: list[int | None]) -> dict:
    """Check one mask per nominal second, not a list of transitions."""
    if not isinstance(samples, list):
        raise ValueError('expected a JSON array of six-bit masks')
    for tick, mask in enumerate(samples):
        if mask is None:
            raise ValueError(f'tick {tick}: unavailable sample')
        if type(mask) is not int or not 0 <= mask < 64:
            raise ValueError(f'tick {tick}: invalid mask {mask!r}')
        if mask.bit_count() > 1:
            raise ValueError(f'tick {tick}: conflict, multiple lamps on')
        expected = 0
        if 1 <= tick <= 51:
            phase = (tick - 1) % 10
            expected = 1 << min(phase, 10 - phase)
        if mask != expected:
            raise ValueError(f'tick {tick}: expected mask {expected}, got {mask}')
    if len(samples) < 55:
        raise ValueError('need startup, 51 lit intervals and at least three final dark samples')
    return {'lit_intervals': 51, 'round_trips': 5, 'final_dark_samples': len(samples) - 52}


def verify_project(path: Path, *, probe: bool = False) -> dict:
    """Check the project-linked window, never the generator's own layout JSON."""
    if path.suffix.lower() != '.nbp':
        raise ValueError('select a saved .nbp project, not a detached screen')
    project = read_project(path)
    if project.backend != 'omron-nb' or project.notes:
        raise ValueError(f'incomplete NB project: {project.notes}')
    screens = [s for s in project.screens if s.name == 'SIMULATION']
    if len(screens) != 1 or (screens[0].width, screens[0].height) != (800, 480):
        raise ValueError('expected exactly one 800 x 480 SIMULATION window')
    screen = screens[0]
    wanted = INDICATORS[:1] if probe else INDICATORS
    lamps = [i for i in screen.items if i.role == 'lamp']
    if len(lamps) != len(wanted):
        raise ValueError(f'expected {len(wanted)} indicators, found {len(lamps)}')
    bindings = {}
    for name, lb, x, y, size in wanted:
        matches = [i for i in screen.items if i.name == name]
        if len(matches) != 1 or matches[0].vendor_type != 'Bit Lamp':
            raise ValueError(f'{name}: expected one Bit Lamp')
        item = matches[0]
        if item.binding != f'LB {lb}':
            raise ValueError(f'{name}: expected LB {lb}, found {item.binding}')
        if (item.left, item.top, item.width, item.height) != (x, y, size, size):
            raise ValueError(f'{name}: expected ({x}, {y}) at {size} x {size}')
        bindings[name] = item.binding
    report = check_screen(screen)
    if report['errors']:
        raise ValueError(f'layout: {report["errors"]}')
    return {'scope': 'saved lamp type, geometry and basic address only',
            'bindings': bindings, 'layout_warnings': report['warnings']}


def prepare(out: Path) -> dict:
    from .panel import export_graphics

    reference = json.loads(REFERENCE.read_text(encoding='utf-8'))
    masks = reference['samples']
    verify_trace(masks)
    template = (HERE / 'macro.c.in').read_text(encoding='ascii')
    layout = {'model': MODEL, 'window': 'SIMULATION', 'size': [800, 480],
              'timer': {'mode': 'Always', 'cycle_100ms': 10, 'repeat_count': 0},
              'cursor': 'LW 200', 'indicators': [
                  dict(name=name, type='Bit Lamp', read=f'LB {lb}', x=x, y=y, w=size, h=size)
                  for name, lb, x, y, size in INDICATORS]}
    out.mkdir(exist_ok=False)
    for name, sequence in [('probe', [0, 1, 0]), ('replay', masks[:53])]:
        code = template.replace('@MASKS@', ', '.join(map(str, sequence)))
        (out / f'{name}.c').write_text(code, encoding='ascii')
    (out / 'layout.json').write_text(json.dumps(layout, indent=2) + '\n', encoding='ascii')
    (out / 'replay.json').write_bytes(REFERENCE.read_bytes())
    export_graphics(out, layout['indicators'], masks[3])
    return {'created': str(out), 'kind': 'NB source kit, not a compiled project',
            'source_sha256': reference['program_sha256']}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(dest='action', required=True)
    for action in ('prepare', 'verify-project', 'verify-trace'):
        cmd = actions.add_parser(action)
        cmd.add_argument('path', type=Path)
        if action == 'verify-project':
            cmd.add_argument('--probe', action='store_true')
    args = parser.parse_args()
    try:
        if args.action == 'prepare':
            result = prepare(args.path)
        elif args.action == 'verify-project':
            result = verify_project(args.path, probe=args.probe)
        else:
            result = verify_trace(json.loads(args.path.read_text(encoding='utf-8')))
    except (ValueError, OSError, ParseError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
