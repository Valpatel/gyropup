"""Keep the same-platform comparison honest without invoking a CAD kernel."""
import copy
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_carrier_collection as trial


class CompareControls(unittest.TestCase):
    def setUp(self):
        self.before = dict(frame='home', runtime={'a': 1}, configuration={}, datums={},
                           mount_reference={}, module_reference={}, module_origins={},
                           native_geometry={'machine': 'x86_64'}, runtime_package_origins={},
                           collector_sha256='unchanged',
                           native_libraries=[dict(name=n, sha256=n) for n in ('a', 'b', 'b')],
                           inputs=dict.fromkeys(trial.INPUTS | {'other'}, 'old'),
                           producer_inputs={'tools/site/assembly/collect_robot_parts.py': 'old',
                                            'other.py': 'fixed'})
        self.after = copy.deepcopy(self.before)
        self.after['native_libraries'].reverse()
        self.after['producer_inputs']['tools/site/assembly/collect_robot_parts.py'] = 'new'
        for k in trial.INPUTS:
            self.after['inputs'][k] = 'new'
        self.old = {k: dict(file=k, color=1, visible=True, source_group=k, compound=False,
                            native_geometry=dict(matrix=[1], file=k, sha256='old'),
                            bounds_mm=[0], sha256='old')
                    for k in trial.FASTENERS | {'body'}}
        self.fresh = copy.deepcopy(self.old)
        for k in trial.FASTENERS:
            self.fresh[k].update(bounds_mm=[1], sha256='new')
            self.fresh[k]['native_geometry'].update(sha256='new')

    def compare(self):
        return trial.compare(self.before, self.after, self.old, self.fresh)

    def test_order_is_irrelevant_but_native_differences_are_reported(self):
        self.assertEqual(self.compare(), sorted(trial.FASTENERS))
        self.fresh['body']['native_geometry']['sha256'] = 'changed tolerance'
        self.assertEqual(self.compare(), sorted(trial.FASTENERS | {'body'}))

    def test_reject_missing_or_replaced_library_even_with_same_names(self):
        libs = self.after['native_libraries']
        one = libs.pop(0)
        with self.assertRaises(AssertionError):
            self.compare()
        libs.append({**one, 'sha256': 'replaced'})
        with self.assertRaises(AssertionError):
            self.compare()

    def test_no_silent_reframing_or_unrelated_edits(self):
        for obj, key, value in [
            (self.after, 'datums', {'shift': 1}),
            (self.after['native_geometry'], 'machine', 'aarch64'),
            (self.after['inputs'], 'other', 'different'),
            (self.after['producer_inputs'], 'other.py', 'different'),
            (self.fresh['body']['native_geometry'], 'matrix', [2]),
            (self.fresh['body'], 'source_group', 'different'),
            (self.fresh['body'], 'sha256', 'changed'),
            (self.fresh['body'], 'bounds_mm', [1]),
            (self.fresh['R.screws_wheel'], 'sha256', 'old'),
            (self.fresh['L.washers_wheel'], 'bounds_mm', [0]),
        ]:
            with self.subTest(field=key):
                prev = obj[key]
                try:
                    obj[key] = value
                    with self.assertRaises(AssertionError):
                        self.compare()
                finally:
                    obj[key] = prev


if __name__ == '__main__':
    unittest.main()
