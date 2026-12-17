"""Check an extracted SixLamp bundle locally, without loading vendor code."""

import argparse
import hashlib
import json
from pathlib import Path

from hmi_agent.weintek import MACRO, check_trace, inspect_lamps
from hmi_agent.weintek_cp2e import compare_viewer, read_contract
from hmi_agent.weintek_panel import transitions

REFERENCE_RECEIPT = 'f655bac02eade0918967f33fed2ddf663c4225b5883cab6db3d5f7a59f192e41'


def sample_trace(raw):
    """Reduce actual time/mask pairs, keeping every state transition."""
    changes = transitions(raw, 1)
    if len(changes) != 53:
        raise ValueError('Expected 51 active steps')
    end = changes[-1][0]
    samples = [mask for _, mask in changes]
    for offset in (1, 2):
        samples.append(next(mask for t, mask in raw if t >= end + offset))
    return samples


def digest(path):
    sha = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            sha.update(chunk)
    return sha.hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    parser.add_argument('--cp2e-source', type=Path, help='Compare the reviewed SixLamp archive to the CP2E example')
    args = parser.parse_args()
    folder = args.folder
    try:
        raw = (folder / 'evidence.json').read_bytes()
        if args.cp2e_source and hashlib.sha256(raw).hexdigest() != REFERENCE_RECEIPT:
            raise ValueError('Unreviewed reference simulator receipt')
        receipt = json.loads(raw)
        for name in ('SixLamp.cmtp', 'SixLamp.cxob'):
            if digest(folder / name) != receipt['sha256'][name]:
                raise ValueError(f'{name} differs from the archived build')
        if (folder / 'LampCycle.txt').read_text(encoding='utf-8').strip() != MACRO:
            raise ValueError('Macro differs from the trainer source')
        if args.cp2e_source:
            source = read_contract(args.cp2e_source)
            result = compare_viewer(source['model_masks'], receipt['lamps'], receipt['time_mask'])
            print(json.dumps({'cp2e': source, 'trace': result, 'evidence': 'archived_offline_simulation',
                              'receipt_sha256': REFERENCE_RECEIPT, 'autosave': receipt['autosave']}))
            return 0
        observations = sample_trace(receipt['time_mask'])
        report = {'bindings': inspect_lamps(receipt['lamps']), 'trace': check_trace(observations)}
        print(json.dumps(report))
        return int(any(r['verdict'] != 'pass' for r in report.values()))
    except (OSError, ValueError, KeyError, TypeError) as exc:
        parser.error(str(exc))


if __name__ == '__main__':
    raise SystemExit(main())
