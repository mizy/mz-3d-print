"""Smoke test the integration's sign and flat control without requiring MoGe."""
import sys
import unittest
import tempfile
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from normal_detail import fit_normal_relief, normal_detail
from relief import STL, write_stl


class NormalsTest(unittest.TestCase):
    def test_groove_and_ridge_sign(self):
        x, y = np.linspace(-10, 10, 241), np.linspace(-8, 8, 193)
        xx, yy = np.meshgrid(x, y)
        groove = -.22 * np.exp(-xx**2 / .36 - yy**6 / 22000)
        gy, gx = np.gradient(groove, y[1] - y[0], x[1] - x[0])
        normal = np.stack((-gx, -gy, -np.ones_like(xx), np.ones_like(xx)), axis=-1)
        z = normal_detail(normal, 20, 16)
        self.assertLess(z[96, 120], -.07)
        self.assertLess(abs(z[96, 35]), .01)
        normal[..., :2] *= -1
        np.testing.assert_allclose(normal_detail(normal, 20, 16), -z)
        normal[..., :2] = 0
        self.assertFalse(normal_detail(normal, 20, 16).any())


    def test_signed_detail_at_floor_middle_and_ceiling(self):
        residual = np.array([[0, -.06, .03]])
        for level in (1.6, 2.2, 2.8):
            with self.subTest(level=level):
                z, fit = fit_normal_relief(np.full_like(residual, level), residual, 1.6, 1.2)
                self.assertEqual(fit["scale"], 1.)
                self.assertGreaterEqual(float(z.min()), 1.6)
                self.assertLessEqual(float(z.max()), 2.8)
                np.testing.assert_allclose(z - z[0, 0], residual, atol=1e-13)
                if level == 2.2:
                    self.assertEqual(fit["affine_offset_mm"], 0.)

    def test_full_budget_affine_fit_keeps_groove_in_stl(self):
        coarse = np.tile([1.6, 1.6, 2.2, 2.8], (3, 1))
        residual = np.tile([0., -.06, 0., .03], (3, 1))
        z, fit = fit_normal_relief(coarse, residual, 1.6, 1.2)
        self.assertLess(fit["scale"], 1.)
        self.assertGreater(fit["scale"], .92)
        self.assertAlmostEqual(z[1, 1] - z[1, 0], -.06 * fit["scale"])
        with tempfile.TemporaryDirectory() as td:
            target = Path(td) / "fit.stl"
            self.assertTrue(write_stl(target, z, 3., 2.)["closed_oriented_mesh"])
            points = np.fromfile(target, dtype=STL, offset=84)["vertex"].reshape(-1, 3)
            top = lambda x: points[(points[:, 0] == x) & (points[:, 1] == 1), 2].max()
            self.assertAlmostEqual(float(top(1) - top(0)), -.06 * fit["scale"], places=6)
            self.assertEqual(float(points[:, 2].min()), 0.)
        flat, _ = fit_normal_relief(coarse, np.zeros_like(coarse), 1.6, 1.2)
        np.testing.assert_allclose(flat, coarse, atol=1e-13)


if __name__ == '__main__':
    unittest.main()
