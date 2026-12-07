from pathlib import Path
import sys
import unittest

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from benchmark_diligent102_details import score, slopes


class Diligent102DetailTest(unittest.TestCase):
    def test_signed_gain_and_flat_control(self):
        truth = np.array([[2., 3.], [-1., 1.]])
        for gain, error in [(1, 0), (0, 1), (-1, 2)]:
            result, positive = score(gain * truth, truth)
            self.assertEqual(result["relative_error"], error)
            self.assertEqual(result["signed_gain"], gain)
            self.assertEqual(bool(positive.all()), gain > 0)

    def test_constant_plane_is_not_detail(self):
        normal = np.broadcast_to([.24, .16, .95], (100, 120, 3))
        actual = slopes(normal, np.ones(normal.shape[:2], dtype=bool))
        np.testing.assert_allclose(actual, 0., atol=1e-12)
