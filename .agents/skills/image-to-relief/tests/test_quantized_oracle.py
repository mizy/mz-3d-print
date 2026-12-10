"""Unit checks for a known-height positive control, not a photo prediction."""
import unittest

import numpy as np

from benchmark_quantized_oracle import fixed_mm_bands


class FixedBandOracleTest(unittest.TestCase):
    def test_reserves_valley_without_rescaling_and_keeps_flat(self):
        field = np.array([[-.26, -.21, -.08], [0, 0, .41]])
        bands, zero = fixed_mm_bands(field)
        np.testing.assert_equal(bands, [[1, 1, 2], [2, 2, 4]])
        self.assertAlmostEqual(zero, 2.0)
        self.assertAlmostEqual(1.6 + bands[0, 1] * .2 - zero, -.2)

    def test_rejects_outside_calibrated_range(self):
        with self.assertRaisesRegex(ValueError, "does not fit"):
            fixed_mm_bands(np.array([[-.26, 1.4]]))

    def test_exact_negative_level_is_not_rounded_up(self):
        bands, zero = fixed_mm_bands(np.array([[-.2, 0.]]))
        np.testing.assert_equal(bands, [[0, 1]])
        self.assertAlmostEqual(zero, 1.8)


if __name__ == "__main__":
    unittest.main()
