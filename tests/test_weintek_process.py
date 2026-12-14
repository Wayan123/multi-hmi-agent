import unittest

from hmi_agent.weintek_process import plan_process, verify_process


class ProcessTrainerTests(unittest.TestCase):
    def test_one_local_signal_for_all_pages(self):
        plan = plan_process({})
        self.assertEqual(plan['windows'], [10, 11, 12, 13])
        self.assertEqual(plan['routes'], [[10, 11], [10, 12], [10, 13], [11, 10], [12, 10], [13, 10]])
        self.assertEqual(plan['level'], 'LW410')
        self.assertEqual(plan['recipes'], [20, 50, 80])
        self.assertEqual(plan['threshold'], 70)
        self.assertEqual(plan['interval_ms'], 1000)
        for arg in (None, [], {'level': 'PLC'}, {'threshold': 0}, {'macro': 'custom'}, {'history': 'USB'}):
            with self.subTest(arg=arg), self.assertRaises(ValueError):
                plan_process(arg)

    def test_confirm_is_not_recovery_and_selection_is_not_apply(self):
        evidence = dict(routes=[[10, 11], [11, 10], [10, 12], [12, 10], [10, 13], [13, 10]],
                        transfers=[[0, 0, 0, 20], [1, 20, 20, 50], [2, 50, 50, 80]],
                        alarms=[[70, 'normal'], [80, 'active'], [80, 'acknowledged'], [20, 'recovered']],
                        trend=[[0, 20], [2, 50], [4, 80]], returns=[[20, 20], [50, 50], [80, 80]])
        self.assertTrue(verify_process(evidence))
        for key, value in [('routes', evidence['routes'][:-1]), ('returns', [[80, 0]]),
                           ('alarms', [[80, 'active'], [80, 'recovered']]),
                           ('trend', [[0, 20], [1, 20], [2, 20]]), ('trend', [[0, 20], [0, 50], [0, 80]]),
                           ('transfers', [[0, 0, 20, 20], *evidence['transfers'][1:]])]:
            with self.subTest(key=key), self.assertRaises(ValueError):
                verify_process(dict(evidence, **{key: value}))
