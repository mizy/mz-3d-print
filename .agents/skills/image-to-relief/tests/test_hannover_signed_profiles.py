from pathlib import Path
import sys
import unittest

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from benchmark_hannover_signed_profiles import compare

FIXTURE = dict(shape=[5, 30], rows=[0, 4], center_x_at_y_zero=15,
               center_delta_per_y=0, windows=[[-10, -6], [-2, 2], [6, 10]])


class SignedProfileTest(unittest.TestCase):
    def setUp(self):
        y,x = np.indices(FIXTURE["shape"])
        self.core = abs(x-15)<=2
        self.scan = .1 + .002*x + .001*y - .03*self.core
        self.trend = 300. + 20.*x
        self.rgb = np.full((*x.shape,3), 128, dtype=np.uint8)

    def test_large_unrelated_tilt_does_not_hide_inverted_profile(self):
        report = compare(FIXTURE, self.scan, self.trend+5*self.core, self.rgb)
        self.assertAlmostEqual(report["scan_core_median_mm"], -.03)
        self.assertEqual(report["scored_profiles"],5)
        self.assertEqual(report["readouts"]["disparity"]["mean_within_profile_auc"],0.)
        self.assertEqual(report["readouts"]["negative_disparity"]["mean_within_profile_auc"],1.)
        self.assertEqual(report["readouts"]["negative_disparity"]["correct_negative_core_count"],5)

    def test_scan_dropout_excludes_entire_profile(self):
        self.scan[0,13:18] = 0.
        report = compare(FIXTURE, self.scan, self.trend-5*self.core, self.rgb)
        self.assertEqual(report["scored_profiles"],4)
        self.assertEqual(report["readouts"]["disparity"]["correct_negative_core_count"],4)

    def test_no_real_depression_does_not_report_success(self):
        with self.assertRaisesRegex(ValueError,"no profiles"):
            compare(FIXTURE,self.scan+.03*self.core,self.trend,self.rgb)
