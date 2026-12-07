"""The slope score must distinguish exact normal directions, inversions and flatness."""
import sys
import unittest
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from benchmark_evalflash import relative_slope_errors, score_case, signed_direction


class EvalFlashMetricsTest(unittest.TestCase):
    def test_direction_controls(self):
        a = np.array([[1., 0.], [2., 1.]])
        front = np.ones(2, bool)
        np.testing.assert_allclose(signed_direction(a, a, front), [1, 1])
        np.testing.assert_allclose(signed_direction(-a, a, front), [-1, -1])
        np.testing.assert_allclose(signed_direction(a * 0, a, front), [0, 0])
        np.testing.assert_allclose(signed_direction(a, a, np.zeros(2, bool)), [0, 0])

    def test_magnitude_controls(self):
        edges = np.zeros((11, 13), bool)
        edges[3:8, 4:9] = True
        rng = np.random.default_rng(1)
        exact = rng.normal(size=(11, 13, 2))
        self.assertAlmostEqual(relative_slope_errors(exact, exact, edges)[0], 0)
        self.assertAlmostEqual(relative_slope_errors(exact * .01, exact, edges)[0], .99)
        self.assertAlmostEqual(relative_slope_errors(exact * 0, exact, edges)[0], 1)
        self.assertAlmostEqual(relative_slope_errors(-exact, exact, edges)[0], 2)
        shifted = np.zeros_like(exact)
        shifted[:, 1:] = exact[:, :-1]
        error = relative_slope_errors(shifted, exact, edges)
        self.assertGreater(error[0], .1)
        self.assertAlmostEqual(min(error), 0)
        edges[0, 0] = True
        with self.assertRaisesRegex(ValueError, "interior"):
            relative_slope_errors(exact, exact, edges)

    def test_worst_light_and_fine_controls(self):
        rows, cols = np.indices((96, 96))
        z = np.ones((96, 96))
        slope = .2 * np.sin(cols * .5)
        a = np.stack((slope, slope * 0, z), axis=-1)
        b = np.stack((-slope, slope * 0, z), axis=-1)
        r = score_case(a, z.astype(bool), {"no_flash": a, "flash": b},
                       {"test": [16, 16, 80, 80]})
        self.assertLess(r["whole_mask_mae_deg"]["no_flash"], .01)
        self.assertGreater(r["worst_light_mae_deg"], 10)
        self.assertGreater(r["rois"]["test"]["scores"]["no_flash"]["fine_signed_cosine"], .99)
        self.assertLess(r["rois"]["test"]["worst_signed_cosine"], -.99)


if __name__ == "__main__":
    unittest.main()
