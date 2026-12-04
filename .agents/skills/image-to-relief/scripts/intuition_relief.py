"""Two-pass, single-image relief model with inspectable geometric outputs."""
import argparse
import json
from pathlib import Path

import numpy as np
import io
import os
import subprocess
import torch
from torch import nn
from torch.nn import functional as F
from safetensors import safe_open
from safetensors.torch import load_file
from train_single import SCALE, SIZE

ARCH = 'intuition-relief-v1'

def low(z):
    return F.avg_pool2d(z, 7, stride=1, padding=3, count_include_pad=False)

def conv(a,b,d=1):
    return nn.Sequential(nn.Conv2d(a,b,3,padding=d,dilation=d),nn.SiLU())

class IntuitionNet(nn.Module):
    def __init__(self):
        super().__init__()
        self.look = nn.Sequential(conv(3,20),conv(20,24),conv(24,24,2),conv(24,24,3))
        self.prior = nn.Sequential(conv(48,20),nn.Conv2d(20,1,1))
        self.inspect = nn.Sequential(conv(3,16),conv(16,16))
        self.refine = nn.Sequential(conv(41,24),conv(24,24,2),conv(24,16),nn.Conv2d(16,2,1))

    def forward(self, rgb):
        h,w=rgb.shape[-2:]
        small=F.adaptive_avg_pool2d(rgb,(max(4,(h+3)//4),max(4,(w+3)//4)))
        scene=self.look(small)
        global_context=scene.mean((-2,-1),keepdim=True).expand_as(scene)
        rough=self.prior(torch.cat((scene,global_context),1))
        up=lambda z: F.interpolate(z,size=(h,w),mode='bilinear',align_corners=False)
        coarse=up(rough)
        local=self.inspect(rgb)
        detail,risk=self.refine(torch.cat((local,up(scene),coarse),1)).chunk(2,1)
        # High-pass parameterization lets fine detail revise slopes, not shift the whole piece.
        delta=.65*(torch.tanh(detail)-low(torch.tanh(detail)))
        return coarse[:,0],delta[:,0],(coarse+delta)[:,0],F.softplus(risk[:,0])

def load_model(weights, device='cpu'):
    with safe_open(weights,framework='pt',device='cpu') as handle:
        if (handle.metadata() or {}).get('architecture') != ARCH:
            raise ValueError('Not an intuition-relief checkpoint')
    net=IntuitionNet().to(device).eval()
    net.load_state_dict(load_file(weights))
    return net

def input_rgb(image, samples=SIZE):
    # Pillow may be installed only in the geometry environment.
    decoder = """
import io
import sys
import numpy as np
from PIL import Image, ImageOps
with Image.open(sys.argv[1]) as raw:
    im=ImageOps.exif_transpose(raw).convert('RGB')
    factor=int(sys.argv[2])/max(im.size)
    shape=tuple(max(8,round(d*factor)) for d in im.size)
    rgb=im.resize(shape,Image.Resampling.LANCZOS)
    out=io.BytesIO()
    np.save(out,np.asarray(rgb),allow_pickle=False)
    sys.stdout.buffer.write(out.getvalue())
"""
    data=subprocess.check_output([os.environ.get('RELIEF_IMAGE_PYTHON','python3'),
                                  '-c',decoder,str(image),str(samples)])
    return np.load(io.BytesIO(data),allow_pickle=False).transpose(2,0,1).astype(np.float32)/255

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('image',type=Path)
    p.add_argument('output',type=Path)
    p.add_argument('--weights',type=Path,required=True)
    p.add_argument('--samples',type=int,default=SIZE,help='Native training grid is 72 px; larger sizes are experimental')
    a=p.parse_args()
    if not (24<=a.samples<=384 and a.output.suffix=='.npz'): p.error('Use .npz and 24..384 samples')
    x=input_rgb(a.image,a.samples)
    torch.set_num_threads(4)
    with torch.inference_mode():
        coarse,delta,z,risk=load_model(str(a.weights))(torch.from_numpy(x)[None])
    a.output.parent.mkdir(parents=True,exist_ok=True)
    with a.output.open('xb') as out:
        np.savez_compressed(out,rgb=x,coarse=coarse[0].numpy(),correction=delta[0].numpy(),
                            height=z[0].numpy(),error_hint=risk[0].numpy(),
                            units='relative; no physical calibration from single image',
                            architecture=ARCH)
    print(json.dumps({'output':str(a.output),'grid_xy':x.shape[:0:-1],'architecture':ARCH},ensure_ascii=False))

if __name__=='__main__':
    main()
