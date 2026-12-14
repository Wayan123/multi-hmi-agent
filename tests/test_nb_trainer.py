import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from tools.omron import nb_trainer as nb


# One observation per timer tick, including two seconds after the last return.
RUN = [0, 1] + [2, 4, 8, 16, 32, 16, 8, 4, 2, 1] * 5 + [0, 0, 0]


class TrainerTests(unittest.TestCase):
    def test_timing_and_turnarounds(self):
        self.assertEqual(nb.verify_trace(RUN)['lit_intervals'], 51)
        for bad in [RUN[1:], RUN[:7] + RUN[6:], RUN[:-3] + [0], RUN[:-1] + [1],
                    RUN[:42] + [0] * 13, RUN[:10] + RUN[11:]]:
            with self.subTest(trace=bad), self.assertRaises(ValueError):
                nb.verify_trace(bad)

    def test_bad_samples_are_not_dark(self):
        for value, reason in [(None, 'unavailable'), (3, 'conflict'), (64, 'invalid'),
                              (False, 'invalid'), (-1, 'invalid'), (0.0, 'invalid')]:
            with self.subTest(value=value), self.assertRaisesRegex(ValueError, reason):
                nb.verify_trace([value] + RUN[1:])

    def test_kit_is_fresh_and_not_a_native_project(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / 'kit'
            nb.prepare(out)
            self.assertEqual(json.loads((out / 'layout.json').read_text())['model'], 'NB7W-TW00B-V1')
            self.assertFalse(list(out.glob('*.nbp')))
            (out / 'replay.c').write_text('existing project')
            with self.assertRaises(FileExistsError):
                nb.prepare(out)
            self.assertEqual((out / 'replay.c').read_text(), 'existing project')

    def test_saved_readback_checks_positions_addresses_and_type(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            project = folder / 'Trainer.nbp'
            project.write_text('<NBProject><HMI URL=".\\Screen.whe"/></NBProject>')
            screen = folder / 'Screen.whe'
            def write(parts):
                screen.write_text('<HMI><Window Name="SIMULATION"><Position><Width>800</Width>'
                                  '<Height>480</Height></Position><Parts>' + ''.join(parts) +
                                  '</Parts></Window></HMI>')
            def part(name, address, left, top, size):
                return (f'<Part Type="Bit Lamp" Name="{name}"><Position><Left>{left}</Left>'
                        f'<Top>{top}</Top><Width>{size}</Width><Height>{size}</Height></Position>'
                        '<Address><RegAddr><AddressType>LB</AddressType>'
                        f'<AddressValue>{address}</AddressValue></RegAddr></Address></Part>')
            lamps = [part(f'Lamp{i+1:02}', 100+i, 50+124*i, 160, 80) for i in range(6)]
            write(lamps[:1])
            self.assertEqual(nb.verify_project(project, probe=True)['bindings'], {'Lamp01': 'LB 100'})
            lamps.extend([part('Complete', 106, 301, 349, 32), part('Valid', 107, 40, 349, 32),
                          part('Conflict', 108, 558, 349, 32)])
            write(lamps)
            self.assertEqual(nb.verify_project(project)['bindings']['Lamp06'], 'LB 105')
            for bad in [lamps[1:], lamps + [lamps[0]],
                        [lamps[0].replace('100', '101'), lamps[1].replace('101', '100')] + lamps[2:],
                        [lamps[0].replace('>50<', '>174<')] + lamps[1:],
                        [lamps[0].replace('Bit Lamp', 'Set Bit')] + lamps[1:],
                        [lamps[0].replace('LB', 'CIO_bit')] + lamps[1:]]:
                write(bad)
                with self.subTest(parts=bad), self.assertRaises(ValueError):
                    nb.verify_project(project)
            screen.unlink()
            with self.assertRaises(ValueError):
                nb.verify_project(project)

    @unittest.skipUnless(shutil.which('cc'), 'host C compiler required')
    def test_macro_against_local_memory_contract(self):
        # Runs the actual generated entry point, not NB firmware or its compiler.
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / 'kit'
            nb.prepare(out)
            for file, expected in [('probe.c', [0, 1, 0, 0, 0]), ('replay.c', RUN)]:
                wrapper = Path(__file__).with_name('nb_memory.c')
                binary = Path(tmp) / 'trial'
                subprocess.run(['cc', '-std=c99', '-Wall', '-Werror', '-include', str(wrapper),
                                str(out / file), '-o', str(binary)], check=True)
                result = subprocess.run([str(binary), str(len(expected))], check=True,
                                        capture_output=True, text=True)
                self.assertEqual([int(v) for v in result.stdout.split()], expected)
