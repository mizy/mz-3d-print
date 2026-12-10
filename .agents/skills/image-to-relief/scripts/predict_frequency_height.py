"""Save the three frequency-derived height maps and eight nested printable masks."""
import argparse
from pathlib import Path

import numpy as np
import torch
from safetensors import safe_open
from safetensors.torch import load_file

from frequency_height import ARCH, FrequencyHeight
from height_layer_net import combine_layers
from intuition_relief import input_rgb


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('image','weights','output'):p.add_argument(name,type=Path)
    p.add_argument('--long-edge',type=int,default=224)
    a=p.parse_args()
    if a.output.suffix!='.npz' or not 32<=a.long_edge<=512:
        p.error('Expected new .npz and 32–512 samples')
    with safe_open(a.weights,framework='pt',device='cpu') as f:
        if (f.metadata() or {}).get('architecture')!=ARCH:
            p.error('Expected a frequency-to-eight-height checkpoint')
        split=f.metadata()['split']=='True'
    x=input_rgb(a.image,a.long_edge)
    model=FrequencyHeight(split).eval()
    model.load_state_dict(load_file(a.weights))
    torch.set_num_threads(4)
    with torch.inference_mode():
        logits,maps=model(torch.from_numpy(x)[None])
        labels,masks,prob=combine_layers(logits)
    maps=maps[0].numpy()
    with a.output.open('xb') as f:
        np.savez_compressed(f,rgb=x, height_coarse=maps[0],height_medium_signed=maps[1],
            height_fine_signed=maps[2], band=labels[0].numpy().astype(np.uint8),
            band_probability=prob[0].numpy(),support_masks=masks[0].numpy(),architecture=ARCH,
            units='relative geometry maps; band indices not measured depth')


if __name__=='__main__':
    main()
