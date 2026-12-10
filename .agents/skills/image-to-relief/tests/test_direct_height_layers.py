"""Neural band head, supervised gradients and printable layer invariants."""
import sys
import unittest
from pathlib import Path

import torch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from height_layer_net import HeightLayerNet, combine_layers, layer_loss


class DirectHeightLayersTest(unittest.TestCase):
    def test_eight_spatial_maps_receive_gradients(self):
        torch.set_num_threads(2)
        net=HeightLayerNet()
        logits=net(torch.rand((2,3,17,29)))
        self.assertEqual(logits.shape,(2,8,17,29))
        labels=torch.arange(29)[None,None,:].expand(2,17,29)%8
        layer_loss(logits,labels).backward()
        grad=net.head.weight.grad.flatten(1).abs().sum(1)
        self.assertTrue(torch.all(torch.isfinite(grad)&(grad>0)))

    def test_nested_support_composes_back_to_exact_band(self):
        logits=torch.zeros(1,8,2,8)
        logits[0,:,0,:]=torch.eye(8)*9
        logits[0,:,1,:]=torch.eye(8).flip(1)*9
        level, masks, probs=combine_layers(logits)
        self.assertTrue(torch.equal(level,masks.sum(1)-1))
        self.assertTrue(torch.all(masks[:,1:]<=masks[:,:-1]))
        self.assertEqual(level.unique().tolist(),list(range(8)))
        torch.testing.assert_close(probs.sum(1),torch.ones_like(level,dtype=torch.float32))

    def test_ordinal_objective_penalizes_farther_error(self):
        exact=4
        labels=torch.tensor([[[exact]]])
        logits=torch.full((1,8,1,1),-10.)
        closer,farther=logits.clone(),logits.clone()
        closer[:,5]=farther[:,7]=10
        self.assertLess(layer_loss(closer,labels),layer_loss(farther,labels))


if __name__=='__main__':
    unittest.main()
