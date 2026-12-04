"""Smoke test the integration's sign and flat control without requiring MoGe."""
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from normal_detail import normal_detail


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


if __name__ == '__main__':
    unittest.main()
