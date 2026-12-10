import sys
import unittest
from pathlib import Path
import numpy as np
import torch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from frequency_height import bands, FrequencyHeight
from height_layer_net import combine_layers
from train_frequency_height import controlled_examples


class FrequencyHeightTest(unittest.TestCase):
    def test_bands_reconstruct_rgb_but_constant_has_no_detail(self):
        torch.set_num_threads(2)
        rgb=torch.rand(1,3,37,53)
        splits=bands(rgb)
        torch.testing.assert_close(sum(splits),rgb)
        _,med,high=bands(torch.full_like(rgb,.4))
        self.assertLess(float(med.abs().max()),1e-6)
        self.assertLess(float(high.abs().max()),1e-6)

    def test_frequency_separation_on_known_spatial_scales(self):
        n=96
        x=torch.arange(n)*2*torch.pi/n
        rms=lambda v:float(v.square().mean().sqrt())
        def signal(k):return torch.sin(k*x)[None,None,None,:].expand(1,1,n,n)
        for k,major in ((1,0),(8,1),(30,2)):
            rms_by_band=[rms(t) for t in bands(signal(k))]
            self.assertEqual(rms_by_band.index(max(rms_by_band)),major)

    def test_controlled_training_pairs_have_unchanged_geometry(self):
        rows=list(controlled_examples(np.random.default_rng(731)))
        for a,b in ((0,1),(2,3),(4,5)):
            np.testing.assert_array_equal(rows[a][1],rows[b][1])
            self.assertGreater(float(np.max(np.abs(rows[a][0]-rows[b][0]))),.05)
        self.assertGreater(float(rows[2][1].max()),float(rows[0][1].max()))
        self.assertLess(float(rows[4][1].min()),float(rows[0][1].min()))

    def test_height_maps_receive_gradient_from_final_eight_bands(self):
        model=FrequencyHeight()
        logits,three=model(torch.rand(1,3,33,47))
        self.assertEqual(logits.shape,(1,8,33,47))
        self.assertEqual(three.shape,(1,3,33,47))
        b,m,_=combine_layers(logits)
        self.assertTrue(torch.equal(b,m.sum(1)-1))
        logits.square().mean().backward()
        for layer in ('lift','form','detail'):
            self.assertGreater(float(getattr(model,layer).weight.grad.abs().sum()),0.)


if __name__=='__main__':
    unittest.main()
