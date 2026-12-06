"""Geometry contract for the experimental signed backend, without weights."""
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from relief import STL, signed_height_field, write_stl


class NativePlateTest(unittest.TestCase):
    def test_keeps_recess_and_ridge_in_a_flat_back_solid(self):
        raw = np.array([[0, 0, 0], [0, -.2, 0], [0, .3, 0]], np.float32)
        z, qa = signed_height_field(raw, raw.shape, False, 1.6, 1.2)
        plane = qa["nominal_plane_z_mm"]
        self.assertAlmostEqual(float(z[1, 1])-plane, -.2, places=6)
        self.assertAlmostEqual(float(z[0, 1])-plane, .3, places=6)
        self.assertEqual(qa["export_scale"], 1)
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "plate.stl"
            report = write_stl(path, z, 60, 40)
            self.assertAlmostEqual(report["bounds_mm"][2], 2.1, places=5)
            faces = np.fromfile(path, dtype=STL, offset=84)["vertex"]
            floor = faces[np.all(faces[:, :, 2] == 0, axis=1)]
            self.assertEqual(len(floor), 8)
            self.assertTrue(report["closed_oriented_mesh"])

    def test_compresses_whole_signed_range_when_over_limit(self):
        raw = np.array([[-1, 0], [0, 1]], np.float32)
        z, qa = signed_height_field(raw, raw.shape, False, 1.6, .5)
        self.assertAlmostEqual(qa["export_scale"], .25)
        self.assertAlmostEqual(float(z.min()), 1.6, places=6)
        self.assertAlmostEqual(float(z.max()), 2.1, places=6)

    def test_rejects_nan(self):
        with self.assertRaises(ValueError):
            signed_height_field(np.full((3, 3), np.nan), (3, 3), False, 1.6, 1.2)


if __name__ == "__main__":
    unittest.main()
