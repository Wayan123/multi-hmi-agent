import unittest

from hmi_agent.weintek import check_trace, inspect_lamps
from tools.weintek.verify import sample_trace


TRACE = [0, 1] + [2, 4, 8, 16, 32, 16, 8, 4, 2, 1] * 5 + [0, 0, 0]


class WeintekTests(unittest.TestCase):
    def test_shared_endpoints_and_final_dark(self):
        self.assertEqual(check_trace(TRACE)['verdict'], 'pass')
        for index, mask in [(1, 3), (6, 16), (11, 2), (52, 1), (54, 2)]:
            with self.subTest(index=index):
                changed = TRACE.copy()
                changed[index] = mask
                self.assertEqual(check_trace(changed)['first_mismatch']['sample'], index)

    def test_incomplete_or_invalid_observation(self):
        for samples in (TRACE[:-1], TRACE + [1], [False] + TRACE[1:], [None] + TRACE[1:], [64] + TRACE[1:]):
            with self.assertRaises(ValueError):
                check_trace(samples)

    def test_timed_observations_cannot_hide_extra_transitions_or_gaps(self):
        raw = [[i / 5, TRACE[i // 5]] for i in range(275)]
        self.assertEqual(sample_trace(raw), TRACE)
        for row in ([1.4, 3], [1.4, 0], [1.4, False], [1.4, None], [1.2, 1]):
            with self.assertRaises(ValueError):
                sample_trace(raw[:7] + [row] + raw[8:])
        with self.assertRaises(ValueError):
            sample_trace(raw[:9] + raw[12:])
        with self.assertRaises(ValueError):
            sample_trace(raw[:-5])

    def test_same_addresses_wrong_order_device_or_role(self):
        lamps = [{'device': 'Local HMI', 'type': 'Bit Lamp', 'address': f'LB{i}'} for i in range(100, 106)]
        self.assertEqual(inspect_lamps(lamps)['verdict'], 'pass')
        for field, value in [('address', 'LB101'), ('device', 'PLC'), ('type', 'Toggle Switch')]:
            with self.subTest(field=field):
                self.assertEqual(inspect_lamps([{**lamps[0], field: value}, *lamps[1:]])['verdict'], 'fail')
        self.assertEqual(inspect_lamps(lamps[::-1])['verdict'], 'fail')
