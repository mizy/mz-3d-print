import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from benchmark_cast_shadow import measure, shadow_masks


class CastShadowTest(unittest.TestCase):
    def test_fixed_geometry_scores_only_nonconstant_change(self):
        clear = np.ones((3, 80, 80), dtype=np.float32)
        shaded = clear.copy()
        shaded[:, 25:39, 26:37] = .8
        shadow, reference = shadow_masks(clear, shaded)
        z = np.zeros(shadow.shape)
        self.assertEqual(shadow.sum(), 154)
        self.assertEqual(measure(z, z + .02, shadow, reference)["shadow_abs_delta_p95_mm"], 0)
        fake = z - .03 * shadow
        self.assertEqual(measure(z, fake, shadow, reference)["artificial_groove_fraction"], 1)
        self.assertEqual(measure(z, -fake, shadow, reference)["artificial_ridge_fraction"], 1)
        with self.assertRaises(ValueError):
            shadow_masks(clear, clear)


if __name__ == "__main__":
    unittest.main()
