import sys
from pathlib import Path
import unittest

import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from benchmark_gradient_guard import EPS, gradient_guard, guards, max_sign_violation


class GradientGuardTest(unittest.TestCase):
    def test_aligned_residual_is_not_modified(self):
        p=np.linspace(0,.18,21,dtype=np.float32)[None,:].repeat(16,0)
        candidate=2*p-.1
        z,fallback=gradient_guard(p,candidate)
        self.assertFalse(fallback)
        np.testing.assert_array_equal(z,candidate)

    def test_conflicting_edge_constraints_hold_for_even_and_odd_sizes(self):
        r=np.random.default_rng(35)
        for shape in [(8,9),(9,8),(12,12),(11,13)]:
            prior=r.normal(0,.04,shape).astype(np.float32)
            candidate=-prior+r.normal(0,.01,shape).astype(np.float32)
            original=candidate.copy()
            z,_=gradient_guard(prior,candidate)
            self.assertEqual(z.shape,shape)
            self.assertLessEqual(max_sign_violation(z,guards(prior)),EPS)
            np.testing.assert_array_equal(candidate,original)

    def test_flat_prior_does_not_create_confidence(self):
        a=np.zeros((6,7),np.float32);b=a.copy();b[3,4]=-.22
        z,fallback=gradient_guard(a,b)
        self.assertFalse(fallback)
        np.testing.assert_array_equal(z,b)


if __name__=="__main__":
    unittest.main()
