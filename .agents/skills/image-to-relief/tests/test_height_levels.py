"""Check the eight printable Z targets independently of neural inference."""
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from relief import STL, quantize_height_field, write_stl


class HeightLevelsTest(unittest.TestCase):
    def test_eight_exported_targets_and_flat_back(self):
        z = np.tile(np.repeat(np.arange(8), 4), (7, 1)) * .018 + 1.6
        out, info = quantize_height_field(z, 1.6, 1.4, 8, 1.6 + 3*.018)
        np.testing.assert_allclose(np.unique(out), np.linspace(1.6, 3, 8))
        self.assertEqual(info["samples_per_level"], [28]*8)
        self.assertAlmostEqual(info["reference_z_mm"], 2.2)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "relief.stl"
            qa = write_stl(path, out, 85, 35)
            self.assertEqual(qa["bounds_mm"], [85, 35, 3])
            faces = np.fromfile(path, dtype=STL, offset=84)
            np.testing.assert_allclose(np.unique(faces["vertex"][:, :, 2]),
                                       [0, *np.linspace(1.6, 3, 8)], atol=2e-7)
            self.assertTrue(np.any(np.all(faces["vertex"][:, :, 2] == 0, axis=1)))
            self.assertTrue(qa["closed_oriented_mesh"])

    def test_flat_input_stays_flat_instead_of_faking_detail(self):
        out, q = quantize_height_field(np.full((10, 10), 1.7), 1.6, 1.2, 8, 1.7)
        np.testing.assert_array_equal(out, np.full((10, 10), 1.6))
        self.assertEqual(q["samples_per_level"], [100, 0, 0, 0, 0, 0, 0, 0])

    def test_sparse_cut_and_raised_mark_keep_sign(self):
        z = np.full((20, 20), 1.8)
        z[3, 3], z[6, 6] = 1.6, 1.94
        out, q = quantize_height_field(z, 1.6, 1.2, 8, 1.8)
        self.assertLess(out[3, 3], q["reference_z_mm"])
        self.assertGreater(out[6, 6], q["reference_z_mm"])
        self.assertEqual(sum(count > 0 for count in q["samples_per_level"]), 3)


if __name__ == "__main__":
    unittest.main()
