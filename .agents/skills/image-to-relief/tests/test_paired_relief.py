import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from paired_relief import make_pair


def style(rng, lighting):
    return 1, 1, 1, 1, 1, 1


def render(z, pigment, rng, lighting):
    return np.stack([z, pigment, rng.random(z.shape)])


class CounterfactualTest(unittest.TestCase):
    def test_paint_only_changes_pigment_under_matched_conditions(self):
        x, y = np.meshgrid(*([np.linspace(-1, 1, 72)] * 2))
        for family in ('spline', 'wave', 'ring'):
            for i in range(8):
                g, r, p, b = make_pair(i, x, y, style, render, .32, family=family)
                np.testing.assert_array_equal(p[0][0], b[0][0])
                np.testing.assert_array_equal(p[1], b[1])
                np.testing.assert_array_equal(g[1], -r[1])
                np.testing.assert_array_equal(g[2], p[2])
                np.testing.assert_array_equal(g[0][2], p[0][2])
                self.assertTrue(np.any(p[0][1] < b[0][1]))
                self.assertTrue(np.all(g[0][0][g[2]] < p[0][0][p[2]]))


if __name__ == '__main__':
    unittest.main()
