"""Frozen global intuition plus overlap-safe detail at native input resolution."""
import argparse
import json
from pathlib import Path
import numpy as np
import torch
from torch import nn
from torch.nn import functional as F
from safetensors.torch import load_file
from intuition_relief import input_rgb, load_model, conv

ARCH='intuition-native-detail-v2'
HP=25
HALO=27  # local RF radius 12, then 12 pixels for the high-pass; round up

def up(x,hw):
    return F.interpolate(x,size=hw,mode='bilinear',align_corners=False)

def smooth(x):
    return F.avg_pool2d(x,HP,1,HP//2,count_include_pad=False)

class Local(nn.Module):
    def __init__(self):
        super().__init__()
        self.features=nn.Sequential(conv(7,20),conv(20,20),conv(20,20,2),conv(20,20,3),
                                    conv(20,16,4),conv(16,16),nn.Conv2d(16,1,1))
    def forward(self,x,c,illum):
        raw=self.features(torch.cat((x,c,illum[:,:,None,None].expand_as(x)),1)).tanh()*.72
        return raw-smooth(raw)

def global_stage(base,x):
    hw=x.shape[-2:]; factor=72/max(hw)
    small=F.interpolate(x,size=tuple(max(8,round(v*factor)) for v in hw),mode='area')
    return up(base(small)[0][:,None],hw)

@torch.inference_mode()
def tiled(net,x,c,tile=160):
    out=torch.empty_like(c)
    h,w=c.shape[-2:]
    illum=x.mean((-2,-1))
    for iy in range(0,h,tile):
        for ix in range(0,w,tile):
            j,k=min(iy+tile,h),min(ix+tile,w)
            a,b=max(iy-HALO,0),max(ix-HALO,0)
            s=(...,slice(a,min(j+HALO,h)),slice(b,min(k+HALO,w)))
            work=net(x[s],c[s],illum)
            out[...,iy:j,ix:k]=work[...,iy-a:j-a,ix-b:k-b]
    return out

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('image','output','coarse_weights','detail_weights'): p.add_argument(name,type=Path)
    p.add_argument('--max-edge',type=int,default=1400,help='Read original pixels up to this safety limit; never enlarge.')
    a=p.parse_args()
    if not 72<=a.max_edge<=3000 or a.output.suffix!='.npz':p.error('Use max-edge 72..3000 and NPZ')
    from safetensors import safe_open
    with safe_open(a.detail_weights,framework='pt',device='cpu') as f:
        if (f.metadata() or {}).get('architecture')!=ARCH: p.error('Need matching detail checkpoint')
        from hashlib import sha256
        if (f.metadata() or {}).get('coarse_sha256')!=sha256(a.coarse_weights.read_bytes()).hexdigest():
            p.error('Coarse weights do not match this detail checkpoint')
    # Shared decoder with inference v1, but an actual-size cap instead of a 72px input.
    import os, subprocess
    py=os.environ.get('RELIEF_IMAGE_PYTHON','python3')
    w,h=map(int,subprocess.check_output([py,'-c',
        'from PIL import Image, ImageOps; import sys; print(*ImageOps.exif_transpose(Image.open(sys.argv[1])).size)',
        str(a.image)]).split())
    x=torch.from_numpy(input_rgb(a.image,min(a.max_edge,max(w,h))))[None]
    torch.set_num_threads(4)
    base=load_model(str(a.coarse_weights)); detail=Local().eval()
    detail.load_state_dict(load_file(a.detail_weights))
    with torch.inference_mode():
        c=global_stage(base,x);d=tiled(detail,x,c);z=c+d
    a.output.parent.mkdir(parents=True,exist_ok=True)
    with a.output.open('xb') as f:
        np.savez_compressed(f,rgb=x[0].numpy(),coarse=c[0,0].numpy(),correction=d[0,0].numpy(),
                            height=z[0,0].numpy(),architecture=ARCH,units='relative height')
    print(json.dumps({'grid_xy':list(z.shape[:1:-1]),'source_xy':[w,h],'architecture':ARCH}))

if __name__=='__main__':
    main()
