"""Score the delivered binary STL against the independent Blender calibration truth."""
import argparse
import json
from pathlib import Path
import numpy as np

RECORDS=np.dtype([('normal','<f4',(3,)),('vertex','<f4',(3,3)),('attr','<u2')])
LABELS=('blank','paint_only','groove','painted_groove')


def score(stl,truth):
    with np.load(truth,allow_pickle=False) as t:
        y,m=t['detail_mm'],t['focus_labels']
        w,base=float(t['board_width_mm']),float(t['nominal_base_mm'])
    if y.ndim!=2 or y.shape!=m.shape or not np.isfinite(y).all():
        raise ValueError('Invalid calibration truth')
    vertices=np.fromfile(stl,dtype=RECORDS,offset=84)['vertex'].reshape(-1,3)
    top=vertices[vertices[:,2]>0]
    i,j=np.rint(top[:,:2]*np.array([y.shape[1]-1,y.shape[0]-1])/w).astype(int).T
    out=np.full(y.shape,-np.inf)
    np.maximum.at(out,(y.shape[0]-1-j,i),top[:,2]-base)
    if not np.isfinite(out).all():
        raise ValueError('Expected one complete upper grid matching truth resolution')
    r={}
    for k,label in enumerate(LABELS,1):
        mask=m==k
        a,b=out[mask],y[mask]
        r[label]={'pixels':int(mask.sum()), 'truth_mean_mm':float(b.mean()),
                  'prediction_mean_mm':float(a.mean()),
                  'p95_abs_mm':float(np.quantile(abs(a),.95)),
                  'fraction_recess_over_0_03':float(np.mean(a<-.03)),
                  'mae_mm':float(np.abs(a-b).mean())}
    return r


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('stl',type=Path)
    p.add_argument('truth',type=Path)
    a=p.parse_args()
    print(json.dumps(score(a.stl,a.truth),indent=2))
