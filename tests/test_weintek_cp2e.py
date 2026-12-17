from argparse import Namespace
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

from hmi_agent.weintek import lamp_bindings
from hmi_agent.weintek_cp2e import compare_viewer, read_contract
from hmi_agent.weintek_writer import Writer


SOURCE = os.environ.get('CP2E_EXAMPLE')
MASKS = [0, 1] + [2, 4, 8, 16, 32, 16, 8, 4, 2, 1] * 5 + [0]


def samples():
    return [[i / 5, MASKS[min(i // 5, len(MASKS) - 1)]] for i in range(276)]


def session(folder, calls, *flags):
    messages = [{'method': 'initialize', 'id': 1}, {'method': 'notifications/initialized'},
                {'method': 'tools/list', 'id': 2}]
    for i, (name, args) in enumerate(calls, 3):
        messages.append({'method': 'tools/call', 'id': i, 'params': {'name': name, 'arguments': args}})
    wire = ''.join(json.dumps(dict(m, jsonrpc='2.0')) + '\n' for m in messages)
    run = subprocess.run([sys.executable, '-m', 'hmi_agent.weintek_writer', '--cp2e-source', str(folder), *flags],
                         input=wire, text=True, capture_output=True, check=True, timeout=10)
    return [json.loads(line) for line in run.stdout.splitlines()][1:]


class TraceTests(unittest.TestCase):
    def test_order_including_reverse_and_dark_endpoints(self):
        result = compare_viewer(MASKS, lamp_bindings(), samples())
        self.assertEqual(result['active_steps'], 51)
        self.assertEqual(result['final_dark_seconds'], 3)
        changed = MASKS.copy()
        changed[7] = 4
        with self.assertRaisesRegex(ValueError, 'transition 7'):
            compare_viewer(changed, lamp_bindings(), samples())
        lamps = lamp_bindings()
        lamps[0], lamps[1] = lamps[1], lamps[0]
        with self.assertRaisesRegex(ValueError, 'lamp'):
            compare_viewer(MASKS, lamps, samples())

    def test_cannot_hide_overlap_missing_frames_or_partial_run(self):
        for index, value in [(12, 3), (16, None), (9, False), (262, 1)]:
            trace = samples()
            trace[index][1] = value
            with self.subTest(index=index), self.assertRaises(ValueError):
                compare_viewer(MASKS, lamp_bindings(), trace)
        for trace in (samples()[5:], samples()[:-10], samples()[:4]+samples()[5:]):
            with self.assertRaises(ValueError):
                compare_viewer(MASKS, lamp_bindings(), trace)

    def test_missing_source_does_not_grant_write_or_accept_inline_settings(self):
        with tempfile.TemporaryDirectory() as tmp:
            listing, invalid, missing, denied = session(Path(tmp).resolve(), [
                ('weintek_preview_cp2e', {'access': 'write'}), ('weintek_preview_cp2e', {}),
                ('weintek_create_cp2e', {})])
            self.assertNotIn('weintek_create_cp2e', [t['name'] for t in listing['result']['tools']])
            self.assertIn('arguments', invalid['result']['structuredContent']['error'])
            self.assertTrue(missing['result']['isError'])
            self.assertEqual(denied['error']['code'], -32602)


@unittest.skipUnless(SOURCE, 'Set CP2E_EXAMPLE to the reviewed PLC example directory')
class SourceTests(unittest.TestCase):
    def test_preview_reads_actual_coils_and_only_targets_local_bit_lamps(self):
        _, reply = session(SOURCE, [('weintek_preview_cp2e', {})])
        preview = reply['result']['structuredContent']
        self.assertEqual(preview['cp2e']['model'], 'CP2E-E20DR-A')
        self.assertFalse(preview['offline_simulation'])
        self.assertNotIn('controls', preview)
        self.assertEqual([(r['signal_id'], r['cio'], r['type'], r['access'], r['local'])
                          for r in preview['cp2e']['bindings']],
                         [(f'lamp_{i+1:02}', f'100.{i:02}', 'BOOL', 'read', f'LB{100+i}') for i in range(6)])
        self.assertEqual([(l['labels'], l['address'], l['x'], l['y']) for l in preview['lamps']],
                         [([f'{i+1:02}'] * 2, f'LB{100+i}', 100+106*i, 240) for i in range(6)])
        self.assertEqual(preview['cp2e']['model_masks'], MASKS)
        self.assertIn('"Local HMI", LB, 100, 6', preview['macro'])

    def test_no_create_before_matching_preview(self):
        with tempfile.TemporaryDirectory() as tmp:
            _, reply = session(SOURCE, [('weintek_create_cp2e', {})], '--allow-write', '--root', tmp)
            self.assertIn('matching panel preview', reply['result']['structuredContent']['error'])
            self.assertFalse(list(Path(tmp).iterdir()))

    def test_changed_ladder_after_preview_blocks_and_consumes_authorization(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            folder = root / 'source'
            shutil.copytree(SOURCE, folder)
            writer = Writer(Namespace(cp2e_source=folder, process=False, industrial=False, project_copy=None,
                                      new_panel=False, allow_write=True, root=root / 'absent', simulate=False,
                                      template=None))
            writer.handle(dict(jsonrpc='2.0', method='initialize', id=1))
            writer.handle(dict(jsonrpc='2.0', method='notifications/initialized'))

            def call(name):
                return writer.handle(dict(jsonrpc='2.0', method='tools/call', id=2,
                                          params=dict(name=name, arguments={})))['result']['structuredContent']

            self.assertEqual(call('weintek_preview_cp2e')['trips'], 5)
            program = folder / 'program.json'
            original = program.read_bytes()
            program.write_bytes(original.replace(b'#0005', b'#0004'))
            self.assertIn('hash mismatch', call('weintek_create_cp2e')['error'])
            program.write_bytes(original)
            self.assertIn('spent', call('weintek_create_cp2e')['error'])

    def test_rejects_source_changes_even_if_local_manifest_is_rehashed(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            for filename in ('program.json', 'signals.csv', 'verification.json', 'CP2E_Six_Lamps_Ping_Pong.cxp', 'hmi-contract.json'):
                shutil.copyfile(Path(SOURCE) / filename, root / filename)
            read_contract(root)
            for name, before, after in [('program.json', b'100.00', b'100.05'), ('signals.csv', b'100.02', b'100.03'),
                                        ('signals.csv', b',read,', b',write,'), ('signals.csv', b'BOOL', b'INT'),
                                        ('verification.json', b'CP2E-E', b'CP2E-N'),
                                        ('CP2E_Six_Lamps_Ping_Pong.cxp', b'', b'changed')]:
                path = root / name
                original = path.read_bytes()
                path.write_bytes(original.replace(before, after, 1))
                with self.subTest(name=name, after=after), self.assertRaisesRegex(ValueError, 'hash'):
                    read_contract(root)
                path.write_bytes(original)
            manifest = root / 'hmi-contract.json'
            data = json.loads(manifest.read_bytes())
            program = root / 'program.json'
            program.write_bytes(program.read_bytes().replace(b'100.01', b'100.04'))
            data['sha256']['program.json'] = sha256(program.read_bytes()).hexdigest()
            manifest.write_text(json.dumps(data), encoding='utf-8')
            with self.assertRaisesRegex(ValueError, 'pin'):
                read_contract(root)
