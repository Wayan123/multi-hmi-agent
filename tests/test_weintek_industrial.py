import unittest
from hmi_agent.weintek_industrial import plan_industrial, edit_plan, profile_result


class IndustrialTests(unittest.TestCase):
    def test_aliases_and_storage(self):
        p = plan_industrial({'description': 'Buat panel industri'})
        self.assertEqual(p, plan_industrial({'description': 'Create industrial panel'}))
        self.assertEqual(p, plan_industrial({'objects': p['objects']}))
        self.assertIn('19279', p['macro'])
        for obj in p['objects']:
            if obj['kind'] in ('bar', 'meter', 'slider'):
                self.assertEqual(obj['address'], 'LW310')
        for key, change in [('motion', {'x': 700}), ('ascii', {'address': 'LW322'}),
                            ('meter', {'x': 40}), ('slider', {'x': True}), ('clock', {'macro': 'other'}),
                            ('function', {'x': 300, 'y': 12}), ('word', {'y': 105})]:
            with self.subTest(key=key), self.assertRaises(ValueError):
                plan_industrial({'objects': [{**o, **change} if o['kind'] == key else o for o in p['objects']]})

    def test_edits_do_not_retarget_or_overwrite(self):
        item = dict(id='SP_0', x=30, y=60, width=80, height=80, pinned=False)
        old = dict(source_sha256='a'*64, objects=[item])
        changes = [dict(op='duplicate', id='SP_0', x=200, y=60), dict(op='move', id='SP_0', x=20, y=40),
                   dict(op='resize', id='SP_0', width=55, height=55), dict(op='delete', id='SP_1')]
        result = edit_plan({'changes': changes}, old)
        self.assertEqual(result['objects'], [dict(item, x=20, y=40, width=55, height=55)])
        self.assertEqual(item['x'], 30)
        for change in [dict(op='duplicate', id='SP_0', x=80, y=80), dict(op='move', id='SP_0', x=798, y=60),
                       dict(op='delete', id='SP_3'), dict(op='delete', id='SP_0', force=True)]:
            with self.subTest(change=change), self.assertRaises(ValueError):
                edit_plan({'changes': [change]}, old)
        with self.assertRaises(ValueError):
            edit_plan({'changes': changes}, dict(old, objects=[dict(item, pinned=True)]))

    def test_delete_compacts_native_ids_without_retargeting_later_actions(self):
        original = dict(id='SP_0', x=10, y=30, width=40, height=15, pinned=False)
        other = dict(original, id='TX_0', x=300)
        inventory = dict(source_sha256='a'*64, objects=[original, other])
        changes = [dict(op='duplicate', id='SP_0', x=200, y=60), dict(op='delete', id='SP_0')]
        result = edit_plan({'changes': changes}, inventory)
        self.assertEqual(result['objects'], [other, dict(original, x=200, y=60)])
        self.assertEqual(result['actions'][-1]['renamed'], {'SP_1':'SP_0'})
        with self.assertRaisesRegex(ValueError, 'Delete must be last'):
            edit_plan({'changes': changes + [dict(op='move', id='SP_0', x=90, y=30)]}, inventory)

    def test_profile_mismatch_blocks_action(self):
        self.assertTrue(profile_result('6.10.01', 1920, 1080, 96)['compatible'])
        for values in [('6.10.02', 1920, 1080, 96), ('6.10.01', 1920, 1080, 120), ('6.10.01', 1366, 768, 96)]:
            self.assertFalse(profile_result(*values)['compatible'])
