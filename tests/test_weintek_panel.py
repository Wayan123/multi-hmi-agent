import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from hmi_agent.weintek_panel import plan_panel, simulation_status, verify_trace


DEFAULT = {'description': 'Buat panel "Lamp sequence", 1x6, set off, 5 putaran, 1000 ms'}
ALT = {'description': 'Create panel "Local test", 2x3, set on, 1 trip, 500 ms'}


class PanelTests(unittest.TestCase):
    def test_equivalent_descriptions_and_independent_controls(self):
        p = plan_panel(DEFAULT)
        self.assertEqual(p, plan_panel({'description': 'Panel "Lamp sequence"'}))
        self.assertEqual([l['address'] for l in p['lamps']], [f'LB{n}' for n in range(120, 126)])
        self.assertIn('LW, 200, 1', p['macro'])
        self.assertNotIn('LB, 130', p['macro'])
        self.assertNotIn('LW, 210', p['macro'])
        self.assertEqual([obj['address'] for obj in p['controls']], ['LB130', 'LB130', 'LW210', 'LW210'])
        self.assertEqual([obj['mode'] for obj in p['controls']], ['Toggle', 'Set OFF', 'Input', 'Display'])
        self.assertEqual(len(set(l['y'] for l in p['lamps'])), 1)

    def test_readable_variants_cannot_change_intent(self):
        for description in ('Buat panel "Local test" dengan susunan 2 x 3, tombol set on, 1 putaran, setiap 500 ms',
                            'Create panel "Local test" with layout 2 by 3, button set on, 1 trip, every 500 ms'):
            self.assertEqual(plan_panel({'description': description}), plan_panel(ALT))
        with self.assertRaises(ValueError):
            plan_panel({'description': 'Panel "Local test" with layout 2 by 3, 1x6'})

    def test_grid_and_timing(self):
        p = plan_panel(ALT)
        self.assertEqual(p['controls'][1]['mode'], 'Set ON')
        self.assertEqual(p['period_ms'], 500)
        self.assertIn('tick >= 10 and tick <= 20', p['macro'])
        self.assertEqual(len(set(l['y'] for l in p['lamps'])), 2)
        self.assertEqual(len(set(l['x'] for l in p['lamps'])), 3)
        for i, a in enumerate(p['lamps']):
            for b in p['lamps'][:i]:
                self.assertTrue(abs(a['x'] - b['x']) >= 68 or abs(a['y'] - b['y']) >= 69)
        self.assertEqual(plan_panel({'description': 'panel "A", 1500 ms'})['period_ms'], 1500)

    def test_ambiguous_and_unsafe_inputs(self):
        for bad in ['set on, set off', '2x3, 1x6', '1 trip, 3 putaran', '450 ms', '1600 ms',
                    '1000 ms, 500 ms', '6 trips', '0 trips', 'LB10', 'macro', 'PLC', '1x1', '']:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                plan_panel({'description': 'Panel "Test", ' + bad})
        for bad in [None, {'description': False}, {**DEFAULT, 'path': 'test'}, {'description': 'Panel "../PLC"'}]:
            with self.assertRaises(ValueError):
                plan_panel(bad)

    def test_only_observed_simulator_shutdown_is_a_warning(self):
        self.assertEqual(simulation_status(0, 0, 0), {})
        self.assertIn('code 10', simulation_status(0, 10, 0)['warning'])
        self.assertIn('62097', simulation_status(0, 10, 62097)['warning'])
        for exits in [(10, 0, 0), (1, 10, 62097), (0, 1, 0), (0, None, 0), (None, 0, 0),
                      (0, 0, None), (0, 10, None), (0, 0, 62097), (0, 10, 259), (0, 10, 1),
                      (0, 0xC0000409, 0), (0, 10, 0xC0000409), (False, 0, 0)]:
            with self.subTest(exits=exits), self.assertRaises(ValueError):
                simulation_status(*exits)

    def test_trace_needs_complete_visible_sequence(self):
        states = [0, 1, 2, 4, 8, 16, 32, 16, 8, 4, 2, 1] + [0] * 7
        raw = [[n / 10, states[n // 5]] for n in range(len(states) * 5)]
        self.assertEqual(verify_trace(raw, 500, 1)['active_steps'], 11)
        for wrong in (raw[:-20], raw[:12] + raw[16:], raw[:10] + [[1, None]] + raw[11:],
                      raw[:20] + [[2, 3]] + raw[21:], raw[:30] + [[3, 8]] + raw[31:]):
            with self.assertRaises(ValueError):
                verify_trace(wrong, 500, 1)

    def test_stdio_requires_matching_preview_and_consumes_failure(self):
        with tempfile.TemporaryDirectory() as temp:
            args = [sys.executable, '-m', 'hmi_agent.weintek_writer', '--new-panel', '--allow-write',
                    '--root', str(Path(temp) / 'missing')]
            calls = [('create', DEFAULT), ('preview', DEFAULT), ('create', ALT), ('create', DEFAULT), ('create', DEFAULT)]
            messages = [{'id': 0, 'method': 'initialize'}, {'method': 'notifications/initialized'},
                        {'id': 1, 'method': 'tools/list'}] + [
                {'method': 'tools/call', 'id': i, 'params': {'name': f'weintek_{op}_panel', 'arguments': params}}
                for i, (op, params) in enumerate(calls, 2)]
            data = ''.join(json.dumps(dict(m, jsonrpc='2.0')) + '\n' for m in messages)
            run = subprocess.run(args, input=data, capture_output=True, text=True, check=True, timeout=8)
            _, listing, missing, preview, mismatch, failed, spent = [json.loads(l)['result'] for l in run.stdout.splitlines()]
            self.assertEqual([t['name'] for t in listing['tools']], ['weintek_preview_panel', 'weintek_create_panel'])
            for denied in (missing, mismatch):
                self.assertIn('preview', denied['structuredContent']['error'])
            self.assertFalse(preview['isError'])
            self.assertEqual(failed['structuredContent']['stage'], 'workspace')
            self.assertIn('spent', spent['structuredContent']['error'])
