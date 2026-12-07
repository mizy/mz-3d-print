"""Oracle-only capacity test, fits depth coefficients, not network weights."""
from pathlib import Path
import argparse
import json
import hashlib
import torch
from torch.nn import functional as F
import numpy as np

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("height_npz", type=Path)
parser.add_argument("roi_spec", type=Path)
args = parser.parse_args()
torch.set_num_threads(4)
spec = json.loads(args.roi_spec.read_text())
truth = args.height_npz
if hashlib.sha256(truth.read_bytes()).hexdigest() != spec["height_sha256"]:
    parser.error("Height fixture does not match the registered ROI spec.")
with np.load(truth,allow_pickle=False) as a:
    h=torch.as_tensor(a['height_mm'],dtype=torch.float64)
    valid=torch.as_tensor(a['valid']).bool() & h.isfinite()
hw=tuple(h.shape)
if list(hw) != spec["shape_yx"] or not valid.any():
    parser.error("Expected registered geometry with valid pixels.")
target=h[valid]-h[valid].mean()
def resize(x,shape,mode='bilinear'):
    return F.interpolate(x,size=shape,mode=mode,align_corners=False if mode=='bilinear' else None)

def score(y):
    err=y[valid]-y[valid].mean()-target
    out={'centered_mae_mm':err.abs().mean().item(),'centered_rmse_mm':err.square().mean().sqrt().item()}
    for label,(x0,y0,x1,y1) in spec['regions_xyxy'].items():
        yy=y[y0:y1,x0:x1][valid[y0:y1,x0:x1]]
        out[label]=float(torch.diff(torch.quantile(yy,torch.tensor([.1,.9],dtype=torch.float64)))[0])
    return out

out = {
    "scope": "Known-depth representation test, not image inference or a held-out model score.",
    "height_sha256": spec["height_sha256"],
    "roi_sha256": hashlib.sha256(args.roi_spec.read_bytes()).hexdigest(),
    "truth": score(h),
    "valid_fraction": valid.double().mean().item(),
    "control": {},
}
for edge in (72,144):
    cap=tuple(max(8,round(x*edge/max(hw))) for x in hw)
    lattice=tuple(max(4,(x+3)//4) for x in cap)
    for label,size in (('external',cap),('internal',lattice)):
        def forward(x):
            return resize(resize(x,cap),hw) if label=='internal' else resize(x,hw)
        num=resize(resize(torch.where(valid,h-h[valid].mean(),0.)[None,None],cap,'area'),size,'area')
        den=resize(resize(valid.double()[None,None],cap,'area'),size,'area')
        y=forward(num/den.clamp_min(1e-10))[0,0]
        out['control'][f'{edge}_{label}']={'cap':cap,'lattice':size,'area':score(y)}
        if label=='internal':
            # Separate the two separable interpolators and apply the same exact two upsampling stages.
            def weights(i,m,n):
                a=torch.eye(i,dtype=torch.float64)[:,None,:,None]
                return resize(resize(a,(m,1)),(n,1))[:,0,:,0].T.contiguous()
            ay=weights(size[0],cap[0],hw[0]); ax=weights(size[1],cap[1],hw[1])
            indices=valid.nonzero()
            A=(ay[indices[:,0],:,None]*ax[indices[:,1],None,:]).reshape(len(indices),-1)
            # Solve normal equations via eigendecomposition, discarding numerically zero modes.
            eig,v=torch.linalg.eigh(A.T@A)
            keep=eig>eig[-1]*1e-10
            coeff=v[:,keep]@((v[:,keep].T@(A.T@target))/eig[keep])
            fit=forward(coeff.reshape(1,1,*size))[0,0]
            torch.testing.assert_close(A@coeff, fit[valid], atol=1e-10, rtol=1e-10)
            out['control'][f'{edge}_{label}']['least_squares_valid_only']=score(fit)
            del A
print(json.dumps(out,indent=2))
