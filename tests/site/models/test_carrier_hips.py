"""Keep the candidate print diagnostic separate from accepted guide evidence."""
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import measure_carrier_hips as check


class FrameControls(unittest.TestCase):
    def test_either_side_returns_to_the_same_print_point(self):
        for side, sign in [('L', 1), ('R', -1)]:
            with self.subTest(side=side):
                p = check.print_point(side, (sign * 17, sign * (102.5498 + 3.25), 7))
                self.assertEqual(p, (154, 88.5, -4.25))
        with self.assertRaisesRegex(ValueError, 'Unknown hip'):
            check.print_point('X', (0, 0, 0))

    def setUp(self):
        self.triangles = [((0., 0., 0.), (1., 0., 0.), (0., 1., 0.))]

    def test_shift_must_fail_after_the_real_mesh_matches(self):
        result = check.measure_side(self.triangles, self.triangles)
        self.assertEqual(result['rejected_shift_mm'], 3)
        self.assertEqual(result['limit_mm'], .3011)
        for key in ('a_to_b', 'b_to_a'):
            self.assertEqual(result[key]['samples'], 4)
            self.assertLess(result[key]['max_distance_mm'], 1e-12)
        wrong = [tuple((x, y + 3, z) for x, y, z in self.triangles[0])]
        with self.assertRaisesRegex(ValueError, 'exceeds bound'):
            check.measure_side(self.triangles, wrong)

    def test_accepting_both_placements_is_an_error(self):
        with patch.object(check.sampler, 'correspondence', return_value={}):
            with self.assertRaisesRegex(ValueError, 'frame error'):
                check.measure_side(self.triangles, self.triangles)

    def test_unrelated_sampler_error_cannot_be_a_negative_control(self):
        failure = ValueError('Degenerate comparison triangle')
        with patch.object(check.sampler, 'correspondence', side_effect=[{}, failure]):
            with self.assertRaisesRegex(ValueError, 'Degenerate'):
                check.measure_side(self.triangles, self.triangles)

    def test_retained_reader_identity_checked_before_the_candidate(self):
        with patch.object(check, 'FRAME', '0' * 64):
            with self.assertRaisesRegex(ValueError, 'Unexpected comparison code'):
                check.check_inputs(None)
