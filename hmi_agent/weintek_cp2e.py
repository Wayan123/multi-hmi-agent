"""Reviewed CP2E output commands versus local cMT3071 indicators. No PLC transport."""
from . import cp2e
from .weintek import inspect_lamps, lamp_bindings
from .weintek_panel import transitions


def read_contract(folder):
    return cp2e.read_contract(folder, (lamp['address'] for lamp in lamp_bindings()))


def compare_viewer(model_masks, lamps, raw):
    """Compare ordered states, not elapsed PLC scan time against viewer timestamps."""
    if inspect_lamps(lamps)['verdict'] != 'pass':
        raise ValueError('Local lamp readback differs from the reviewed order')
    changes = transitions(raw, 1)
    if len(changes) != len(model_masks):
        raise ValueError(f'Expected {len(model_masks)} transitions including dark endpoints, got {len(changes)}')
    for index, (expected, (_, observed)) in enumerate(zip(model_masks, changes)):
        if expected != observed:
            raise ValueError(f'CP2E transition {index}: expected mask {expected}, observed {observed}')
    return dict(verdict='pass', active_steps=len(changes)-2, samples=len(raw),
                final_dark_seconds=round(raw[-1][0]-changes[-1][0], 3),
                scope='Observed local display order versus PLC scan model; no live data or relay timing.')
