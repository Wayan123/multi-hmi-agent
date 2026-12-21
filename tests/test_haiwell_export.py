"""Run the package-only MCP against the reviewed sibling PLC example when supplied."""
import csv
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET

from hmi_agent.backends import read_project
from hmi_agent.server import TOOLS

SOURCE = os.environ.get('CP2E_EXAMPLE')
PREVIEW = 'haiwell_preview_cp2e'
EXPORT = 'haiwell_export_cp2e'


def session(source, *calls, root=None, pc=False):
    args = [sys.executable, '-m', 'hmi_agent.haiwell_writer', '--cp2e-source', str(source)]
    if pc:
        args.append('--pc-display')
    if root is not None:
        args += ['--allow-write', '--root', str(root)]
    messages = [dict(id=0, method='tools/list'),
                dict(id=1, method='initialize', params={'protocolVersion': '2025-06-18', 'capabilities': {},
                                                       'clientInfo': {'name': 'test', 'version': '1'}}),
                dict(method='notifications/initialized'), dict(id=2, method='tools/list')]
    for i, (name, arguments) in enumerate(calls, 3):
        messages.append(dict(id=i, method='tools/call', params=dict(name=name, arguments=arguments)))
    wire = ''.join(json.dumps(dict(m, jsonrpc='2.0')) + '\n' for m in messages)
    proc = subprocess.run(args, input=wire, capture_output=True, text=True, check=True, timeout=10)
    replies = [json.loads(line) for line in proc.stdout.splitlines()]
    assert [m['id'] for m in replies] == list(range(len(calls) + 3))
    return replies


class HaiwellTests(unittest.TestCase):
    @unittest.skipUnless(SOURCE, 'Set CP2E_EXAMPLE to the reviewed example')
    def test_pc_display_has_six_indicators_without_replay_or_write_paths(self):
        from hmi_agent.haiwell_export import verify
        with tempfile.TemporaryDirectory() as tmp:
            *_, preview, result = session(SOURCE, (PREVIEW, {}), (EXPORT, {}), root=tmp, pc=True)
            wanted = preview['result']['structuredContent']
            receipt = result['result']['structuredContent']
            self.assertFalse(result['result']['isError'], receipt)
            self.assertIsNone(receipt['task_period_ms'])
            folder = Path(receipt['folder'])
            self.assertEqual(set(receipt['sha256']), {'Main_display.hwExport', 'tags.csv', 'preview-lamp03.svg'})
            path = folder / 'Main_display.hwExport'
            screen, = read_project(path).screens
            self.assertEqual((screen.name, screen.width, screen.height), ('Main_display', 1920, 1080))
            expected = [f'$Sim.Lamp{i:02}' for i in range(1, 7)]
            self.assertEqual([i.binding for i in sorted(screen.items, key=lambda i: i.left)
                              if i.role == 'lamp'], expected)
            self.assertEqual(receipt['readback'], expected)
            self.assertFalse(receipt['native_verified'])
            self.assertEqual(len(ET.parse(path).findall('.//variable')), 6)
            raw = path.read_bytes()
            for old, new in [(b'<Width>1920', b'<Width>1024'), (b'RvrsSt="false"', b'RvrsSt="true"'),
                             (b'<ListEventModel />', b'<ListEventModel><Event /></ListEventModel>'),
                             (b'RdVar-UseAddr="false"', b'RdVar-UseAddr="true"'),
                             (b'"VariableID": 700', b'"VariableID": 701'),
                             (b'<Hwkey>BitLamp_1_1', b'<Hwkey>BitLamp_2_2')]:
                with self.subTest(change=new), self.assertRaises(ValueError):
                    path.write_bytes(raw.replace(old, new, 1))
                    verify(path, wanted)

    def test_preview_only_never_grants_write_or_accepts_overrides(self):
        with tempfile.TemporaryDirectory() as tmp:
            before, init, listing, invalid, missing, denied = session(
                Path(tmp).resolve(), (PREVIEW, {'port': 'COM1'}), (PREVIEW, {}), (EXPORT, {}))
            self.assertIn('error', before)
            self.assertEqual(init['result']['protocolVersion'], '2025-06-18')
            self.assertNotIn(EXPORT, [t['name'] for t in listing['result']['tools'] + TOOLS])
            self.assertIn('arguments', invalid['result']['structuredContent']['error'])
            self.assertTrue(missing['result']['isError'])
            self.assertEqual(denied['error']['code'], -32602)
            self.assertFalse(list(Path(tmp).iterdir()))

    def test_offline_readback_rejects_wrong_ids_writable_lamps_and_embedded_tasks(self):
        from hmi_agent.haiwell_export import SCREEN, TASK, export_bundle, verify
        wanted = dict(model='CP2E-E20DR-A', screen=SCREEN, width=1024, height=480,
                      bindings=[dict(cio=f'100.{i:02}', local=f'$Sim.Lamp{i+1:02}') for i in range(6)],
                      tags={**{f'Lamp{i:02}': 'BOOL' for i in range(1, 7)}, 'Done': 'BOOL', 'Tick': 'USHORT'},
                      contract_sha256='local-test', task_sha256=sha256(TASK.read_bytes()).hexdigest(),
                      task_period_ms=100)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            receipt = export_bundle(root, wanted)
            path, = Path(receipt['folder']).glob('*.hwExport')
            original = path.read_bytes()
            for before, after in [(b'RdVar-id=\"700\"', b'RdVar-id=\"701\"'),
                                  (b'RdVar=\"', b'WrtVar=\"$Sim.Tick\" RdVar=\"'),
                                  (b'<ListTask />', b'<ListTask><Task /></ListTask>'),
                                  (b'<DevId>0', b'<DevId>1'), (b'<VariableID>700', b'<VariableID>701')]:
                with self.subTest(change=after), self.assertRaises(ValueError):
                    path.write_bytes(original.replace(before, after, 1))
                    verify(path, wanted)

    @unittest.skipUnless(SOURCE, 'Set CP2E_EXAMPLE to the reviewed example')
    def test_fresh_bundle_with_only_read_indicators_and_no_embedded_task(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            *_, preview, created, retry = session(SOURCE, (PREVIEW, {}), (EXPORT, {}), (EXPORT, {}), root=root)
            plan = preview['result']['structuredContent']
            receipt = created['result']['structuredContent']
            self.assertFalse(created['result']['isError'], receipt)
            self.assertIn('spent', retry['result']['structuredContent']['error'])
            folder, = root.iterdir()
            self.assertEqual(Path(receipt['folder']), folder)
            self.assertEqual(receipt['sha256'], {p.name: sha256(p.read_bytes()).hexdigest() for p in folder.iterdir()})
            self.assertEqual(plan['bindings'][5]['cio'], '100.05')
            self.assertEqual(plan['bindings'][5]['local'], '$Sim.Lamp06')
            export, = folder.glob('*.hwExport')
            xml = ET.parse(export)
            self.assertFalse(xml.findall('Tasks/ListTask/*'))
            self.assertFalse(xml.findall('.//Device'))
            self.assertEqual([v.findtext('DevId') for v in xml.findall('.//variable')], ['0'] * 8)
            screen, = read_project(export).screens
            lamps = sorted((i for i in screen.items if i.role == 'lamp'), key=lambda i: (i.top, i.left))
            expected = [f'Lamp{i:02}' for i in range(1, 7)] + ['Done']
            self.assertEqual([i.binding for i in lamps], ['$Sim.' + name for name in expected])
            self.assertFalse(any(i.role in ('button', 'field') for i in screen.items))
            with (folder / 'tags.csv').open(encoding='utf8', newline='') as f:
                tags = list(csv.DictReader(f))
            self.assertEqual([(t['name'], t['type']) for t in tags],
                             [(n, 'BOOL') for n in expected] + [('Tick', 'USHORT')])
            self.assertEqual((folder / 'replay.task.js').read_bytes(),
                             (Path(__file__).parents[1] / 'hmi_agent' / 'replay.task.js').read_bytes())
            self.assertEqual(receipt['layout'], 'pass')
            self.assertFalse(receipt['native_verified'])

    @unittest.skipUnless(SOURCE, 'Set CP2E_EXAMPLE to the reviewed example')
    def test_failed_preview_invalidates_permission_and_no_output_override(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            for calls in [[(EXPORT, {})], [(PREVIEW, {}), (PREVIEW, {'path': '../'}), (EXPORT, {})],
                          [(PREVIEW, {}), (EXPORT, {'root': '../'})]]:
                replies = session(SOURCE, *calls, (EXPORT, {}), root=root)
                self.assertTrue(replies[-2]['result']['isError'])
                self.assertIn('spent', replies[-1]['result']['structuredContent']['error'])
                self.assertFalse(list(root.iterdir()))

    @unittest.skipUnless(SOURCE, 'Set CP2E_EXAMPLE to the reviewed example')
    def test_reject_changed_source_after_preview(self):
        from hmi_agent.haiwell_writer import HaiwellWriter
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            source = root / 'source'
            shutil.copytree(SOURCE, source)
            writer = HaiwellWriter(source, root)
            writer.handle(dict(id=1, jsonrpc='2.0', method='initialize'))
            writer.handle(dict(jsonrpc='2.0', method='notifications/initialized'))
            def call(name):
                return writer.handle(dict(id=2, jsonrpc='2.0', method='tools/call', params={'name': name}))['result']
            self.assertFalse(call(PREVIEW)['isError'])
            (source / 'signals.csv').write_text('wrong')
            self.assertIn('hash', call(EXPORT)['structuredContent']['error'])
            self.assertEqual(list(root.iterdir()), [source])
