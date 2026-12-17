import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from hmi_agent.server import PROTOCOL, TOOLS
from hmi_agent.weintek import MACRO
from hmi_agent.weintek_writer import plan, verify_lamp, clean_counts


SPEC = dict(labels=['11', '12', '13', '14', '15', '16'], lb_start=120, period_ms=800, trips=3)


def session(*flags, spec=SPEC, operations=('preview', 'write', 'write')):
    requests = [('initialize', {'protocolVersion': PROTOCOL}), ('notifications/initialized', {}),
                ('tools/list', {})] + [('tools/call', {'name': 'weintek_' + op, 'arguments': spec})
                                       for op in operations]
    lines = [json.dumps({'jsonrpc': '2.0', 'method': m, 'params': p, **({} if i == 1 else {'id': i})})
             for i, (m, p) in enumerate(requests)]
    run = subprocess.run([sys.executable, '-m', 'hmi_agent.weintek_writer', *flags], check=True,
                         text=True, capture_output=True, input='\n'.join(lines) + '\n', timeout=10)
    return [json.loads(line) for line in run.stdout.splitlines()]


class WriterTests(unittest.TestCase):
    def test_no_authority_by_default(self):
        init, listing, preview, denied, _ = session()
        self.assertEqual(init['result']['protocolVersion'], PROTOCOL)
        self.assertNotIn('weintek_write', [t['name'] for t in TOOLS + listing['result']['tools']])
        self.assertEqual(denied['error']['code'], -32602)
        data = preview['result']['structuredContent']
        self.assertEqual(data['lamps'][5], {'address': 'LB125', 'labels': ['16', '16']})
        self.assertIn('tick >= 7 and tick <= 37', data['macro'])
        self.assertIn('LB, 120, 6', data['macro'])

    def test_process_preview_without_authority(self):
        _, listing, preview, denied = session('--process',spec={},operations=('preview_process','create_process'))
        self.assertNotIn('weintek_create_process',[t['name'] for t in listing['result']['tools']])
        self.assertEqual(preview['result']['structuredContent']['recipes'],[20,50,80])
        self.assertEqual(denied['error']['code'],-32602)

    def test_invalid_process_preview_revokes_previous_preview(self):
        from argparse import Namespace
        from hmi_agent.weintek_writer import Writer
        with tempfile.TemporaryDirectory() as root:
            writer = Writer(Namespace(process=True,project_copy=None,allow_write=True,root=Path(root),
                                      new_panel=False,industrial=False,simulate=True,cp2e_source=None))
            writer.handle(dict(id=1,method='initialize',jsonrpc='2.0',params={}))
            writer.handle(dict(method='notifications/initialized',jsonrpc='2.0'))
            def call(name,args):
                return writer.handle(dict(id=2,jsonrpc='2.0',method='tools/call',
                                          params=dict(name='weintek_'+name,arguments=args)))['result']
            self.assertTrue(call('preview_process',{})['structuredContent']['offline_simulation'])
            self.assertTrue(call('preview_process',{'target':'PLC'})['isError'])
            self.assertIn('matching panel preview',call('create_process',{})['structuredContent']['error'])
            self.assertFalse(list(Path(root).iterdir()))

    def test_wrong_pin_spends_authority_without_copying(self):
        with tempfile.TemporaryDirectory() as tmp:
            # Windows may supply TEMP using a short path that fails the workspace guard.
            root = Path(tmp).resolve(strict=True)
            path = root / 'SixLamp.cmtp'
            path.write_bytes(b'wrong')
            _, listing, _, first, second = session('--allow-write', '--root', str(root), '--template', str(path))
            self.assertFalse(listing['result']['tools'][1]['annotations']['readOnlyHint'])
            self.assertIn('fingerprint', first['result']['structuredContent']['error'])
            self.assertIn('spent', second['result']['structuredContent']['error'])
            self.assertEqual(list(root.iterdir()), [path])

    def test_rejects_injection_and_out_of_range(self):
        for key, values in [('path', ['x']), ('macro', ['x']), ('lb_start', [99, 501, 110.0]),
                            ('period_ms', [499, 550, 3100]), ('trips', [0, True, 21]),
                            ('labels', [['11'] * 6, ['11'], '123456', *[[*SPEC['labels'][:5], bad]
                             for bad in ['１１', '10\n', '1', 16, None]]])]:
            for value in values:
                with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                    plan({**SPEC, key: value})
        with self.assertRaises(ValueError):
            plan({})

    def test_limits_and_original(self):
        self.assertEqual(plan(dict(SPEC, lb_start=100, period_ms=1000, trips=5))['macro'], MACRO)
        self.assertIn('tick <= 202', plan(dict(SPEC, lb_start=500, period_ms=3000, trips=20))['macro'])
        self.assertIn('tick <= 20', plan(dict(SPEC, period_ms=500, trips=1))['macro'])

    def test_new_project_is_a_separate_authority(self):
        spec = {'lamps': [{'label': '11', 'lb': 120, 'x': 100, 'y': 240},
                          {'label': '16', 'lb': 125, 'x': 350, 'y': 80}]}
        ops = ('preview_lamps', 'create_lamps', 'write')
        _, listing, preview, denied, old = session('--new-project', spec=spec, operations=ops)
        self.assertEqual([t['name'] for t in listing['result']['tools']], ['weintek_preview_lamps'])
        self.assertEqual(denied['error']['code'], -32602)
        self.assertEqual(old['error']['code'], -32602)
        wanted = preview['result']['structuredContent']
        self.assertEqual(wanted['lamps'][1], {'address': 'LB125', 'labels': ['16', '16'],
                                              'x': 350, 'y': 80, 'width': 68, 'height': 69})
        self.assertNotIn('macro', wanted)
        with tempfile.TemporaryDirectory() as root:
            _, listing, first, second, old = session('--new-project', '--allow-write', '--root',
                str(Path(root) / 'missing'), spec=spec, operations=('create_lamps', 'create_lamps', 'write'))
            self.assertEqual(listing['result']['tools'][1]['name'], 'weintek_create_lamps')
            self.assertTrue(first['result']['isError'])
            self.assertIn('spent', second['result']['structuredContent']['error'])
            self.assertEqual(old['error']['code'], -32602)
            self.assertEqual(list(Path(root).iterdir()), [])

    def test_lamp_layout_guards(self):
        from hmi_agent.weintek_writer import plan_lamps
        lamp = dict(label='11', lb=120, x=100, y=240)
        other = dict(label='12', lb=121, x=206, y=240)
        self.assertEqual(plan_lamps({'lamps': [lamp]})['lamps'][0]['address'], 'LB120')
        for bad in [dict(other, x=110), dict(other, y=479), dict(other, x=-1), dict(other, x=790),
                    dict(other, x=True), dict(other, y=77.5), dict(other, label='11'), dict(other, label='１２'),
                    dict(other, lb=120), dict(other, lb=506), dict(other, device='PLC'), dict(other, width=5)]:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                plan_lamps({'lamps': [lamp, bad]})
        for invalid in [None, {}, {'lamps': []}, {'lamps': ['x']}, {'lamps': [lamp] * 13},
                        {'lamps': [lamp], 'path': 'other.cmtp'}]:
            with self.assertRaises(ValueError):
                plan_lamps(invalid)
        with self.assertRaises(ValueError):
            verify_lamp(plan_lamps({'lamps': [lamp]})['lamps'][0],
                        plan_lamps({'lamps': [dict(lamp, y=241)]})['lamps'][0])

    def test_both_states_and_explicit_counts_required(self):
        wanted = plan(SPEC)['lamps'][0]
        for wrong in [dict(wanted, address='LW120'), dict(wanted, labels=['11', '01'])]:
            with self.assertRaises(ValueError):
                verify_lamp(wanted, wrong)
        for lines in [[], ['succeeded'], ['10 error(s), 0 warning(s)'], ['0 error(s) 1 warning(s)'],
                      ['1 error(s), 0 warning(s)', '0 error(s), 0 warning(s)']]:
            with self.assertRaises(ValueError):
                clean_counts(lines)
