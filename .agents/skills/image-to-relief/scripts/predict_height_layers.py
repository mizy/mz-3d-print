"""Experimental RGB -> eight independent band probabilities and nested mask preview data."""
import argparse
from pathlib import Path

import numpy as np
import torch
from safetensors import safe_open
from safetensors.torch import load_file

from height_layer_net import ARCH, HeightLayerNet, combine_layers
from intuition_relief import input_rgb


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('image',type=Path)
    p.add_argument('weights',type=Path)
    p.add_argument('output',type=Path)
    p.add_argument('--long-edge',type=int,default=224)
    a=p.parse_args()
    if a.output.suffix!='.npz' or not 32<=a.long_edge<=512:
        p.error('Use a new .npz filename and 32–512 samples')
    with safe_open(a.weights,framework='pt',device='cpu') as f:
        if (f.metadata() or {}).get('architecture')!=ARCH:
            p.error('Weights do not belong to the direct eight-layer network')
    rgb=input_rgb(a.image,a.long_edge)
    torch.set_num_threads(4)
    net=HeightLayerNet().eval()
    net.load_state_dict(load_file(a.weights))
    with torch.inference_mode():
        ids,masks,prob=combine_layers(net(torch.from_numpy(rgb)[None]))
    # Stage 0 is the common minimum top-plane; each mask is a slice footprint.
    with a.output.open('xb') as f:
        np.savez_compressed(f, rgb=rgb, band=ids[0].numpy().astype(np.uint8),
            band_probability=prob[0].numpy(), support_masks=masks[0].numpy(),
            architecture=ARCH, units='index, not metric depth')


if __name__=='__main__':
    main()
