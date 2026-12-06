"""Structural regression checks for the frozen-prior detail experiment."""
import sys
import unittest
from pathlib import Path

import numpy as np
import torch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from benchmark_prior_scale import split, support
from train_gated_detail import GatedDetail, profile


class GatedDetailTest(unittest.TestCase):
    def test_zero_residual_leaves_frozen_prior_unchanged(self):
        m=GatedDetail().eval()
        with torch.no_grad():
            for p in m.head.parameters():
                p.zero_()
            prior=torch.rand(2,1,36,52)
            out, trust=m(torch.rand(2,3,36,52),prior)
        self.assertTrue(torch.equal(out,prior))
        self.assertEqual(trust.shape,prior.shape)

    def test_profile_preserves_sign(self):
        z=torch.tensor([[[[-.2,0.]]]])
        c=torch.tensor([[[[1.,0.]]]])
        self.assertAlmostEqual(float(profile(z,c,1-c)),-.2,places=6)

    def test_spatial_bands_recombine_and_physical_support_is_stable(self):
        for n in (72,448):
            k=support("physical-3.4mm",n,40)
            self.assertLessEqual(abs((k-1)*40/(n-1)-3.4),40/(n-1))
        d=np.random.default_rng(7).random((30,48),dtype=np.float32)
        self.assertTrue(np.allclose(split(d,"physical-3.4mm",20).sum(-1),d))


if __name__=="__main__":
    unittest.main()
