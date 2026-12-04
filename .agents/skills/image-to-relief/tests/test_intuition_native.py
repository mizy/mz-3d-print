import sys
from pathlib import Path
from unittest import TestCase
import torch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from intuition_native import Local, tiled, global_stage
from intuition_relief import IntuitionNet

class ModelTest(TestCase):
    def test_halo_matches_full_image(self):
        torch.set_num_threads(2)
        torch.manual_seed(19)
        x=torch.rand((1,3,85,129))
        c=torch.rand((1,1,85,129))
        n=Local().eval()
        with torch.inference_mode():
            torch.testing.assert_close(tiled(n,x,c,tile=43),n(x,c,x.mean((-2,-1))),atol=2e-6,rtol=0)

    def test_coarse_agrees_at_native_resolution(self):
        torch.manual_seed(20)
        n=IntuitionNet().eval()
        low=torch.rand((1,3,40,72))
        native=low.repeat_interleave(3,-2).repeat_interleave(3,-1)
        with torch.inference_mode():
            c=global_stage(n,native)
            expected=torch.nn.functional.interpolate(n(low)[0][:,None],
                size=native.shape[-2:],mode='bilinear',align_corners=False)
            torch.testing.assert_close(c,expected,atol=1e-6,rtol=0)
