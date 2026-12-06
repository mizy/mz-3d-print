"""The known geometry control never mistakes missing labels or DC for local detail."""
import sys
from pathlib import Path
import unittest

import numpy as np
import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from benchmark_coarse_oracle import coarse_oracle


class CoarseOracleTest(unittest.TestCase):
    def test_invalid_samples_do_not_make_a_hole_in_flat_truth(self):
        z = np.full((112, 152), .8)
        z[32:61, 36:79] = np.nan
        expected = torch.full((1, 1, *z.shape), .125)
        torch.testing.assert_close(coarse_oracle(z, expected), expected)

    def test_subpixel_geometry_is_reduced_by_the_coarse_operator(self):
        z = np.broadcast_to(np.arange(144) % 2, (144, 144)).astype(np.float32)
        out = coarse_oracle(z, torch.zeros((1, 1, 144, 144)))
        self.assertLess(float(out.abs().max()), 1e-7)

    def test_unregistered_or_invalid_is_rejected(self):
        with self.assertRaises(ValueError):
            coarse_oracle(np.full((72, 72), np.nan), torch.zeros((1, 1, 72, 72)))
        with self.assertRaises(ValueError):
            coarse_oracle(np.ones((64, 64)), torch.zeros((1, 1, 72, 72)))


if __name__ == "__main__":
    unittest.main()
