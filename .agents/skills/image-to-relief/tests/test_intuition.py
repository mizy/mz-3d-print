import sys
from pathlib import Path
from unittest import TestCase

import torch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from intuition_relief import IntuitionNet

class ModelTest(TestCase):
    def test_rectangular_signed_reconstruction_and_finite_gradients(self):
        torch.manual_seed(10)
        model=IntuitionNet()
        rgb=torch.rand(2,3,37,71)
        c,d,y,e=model(rgb)
        for t in (c,d,y,e):
            self.assertEqual(tuple(t.shape),(2,37,71))
            self.assertTrue(torch.isfinite(t).all())
        self.assertTrue(torch.allclose(c+d,y,atol=1e-6))
        self.assertTrue((e>0).all())
        (c.square().mean()+y.square().mean()+e.mean()).backward()
        self.assertTrue(all(p.grad is not None and torch.isfinite(p.grad).all() for p in model.parameters()))

    def test_coarse_branch_cannot_read_fine_checkerboard(self):
        model=IntuitionNet()
        x=torch.full((1,3,72,72),.5)
        s=(torch.arange(72)%2)*2-1
        perturb=(s[:,None]*s[None,:])*.2
        c,d,*_=model(x)
        c2,d2,*_=model(x+perturb)
        torch.testing.assert_close(c,c2,atol=1e-6,rtol=0)
        self.assertGreater(float((d-d2).detach().abs().mean()),1e-6)
