"""Reviewed CP2E output commands versus local cMT3071 indicators. No PLC transport."""
import csv
from hashlib import sha256
import json

from .weintek import inspect_lamps, lamp_bindings
from .weintek_panel import transitions


# Pin the exact PLC-side export, not a hash supplied by the MCP caller.
CONTRACT_PIN = '0b763f4db4e66b29d9d87cba8e429ee0d8fa5aee78f6d2d36073307ff4a373c9'


def read_contract(folder):
    if not folder.is_absolute() or folder.drive.startswith('\\') or folder.resolve(strict=True) != folder:
        raise ValueError('Use an absolute canonical local CP2E example directory')

    def read(name):
        path = folder / name
        if path.resolve(strict=True).parent != folder or not path.is_file():
            raise ValueError(f'Expected a regular file inside the CP2E example: {name}')
        with path.open('rb') as stream:
            data = stream.read(65537)
        if len(data) > 65536:
            raise ValueError(f'File exceeds reviewed profile size: {name}')
        return data

    raw = read('hmi-contract.json')
    if sha256(raw).hexdigest() != CONTRACT_PIN:
        raise ValueError('Unreviewed CP2E contract pin')
    contract = json.loads(raw)
    # Only the reviewed manifest determines which files can be opened.
    def verified(name):
        data = read(name)
        if sha256(data).hexdigest() != contract['sha256'][name]:
            raise ValueError(f'CP2E source hash mismatch: {name}')
        return data

    for name in ('program.json', 'verification.json', 'CP2E_Six_Lamps_Ping_Pong.cxp'):
        verified(name)
    rows = csv.DictReader(verified('signals.csv').decode('utf-8').splitlines())
    bindings = []
    for row, lamp in zip(rows, lamp_bindings(), strict=True):
        if row['type'] != 'BOOL' or row['hmi_access'] != 'read':
            raise ValueError('Only read-only BOOL commands may be displayed')
        bindings.append(dict(signal_id=row['signal'], cio=row['address'], type=row['type'],
                             access=row['hmi_access'], local=lamp['address']))
    return dict(example_id=contract['example_id'], model=contract['model'], contract_sha256=CONTRACT_PIN,
                program_sha256=contract['sha256']['program.json'], bindings=bindings,
                model_masks=contract['model_masks'], period_ms=contract['period_ms'], trips=contract['trips'],
                scope='Local HMI replay of output commands, not electrical feedback or PLC communication.')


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
