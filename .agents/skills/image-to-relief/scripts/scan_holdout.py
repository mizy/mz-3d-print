"""Generate held-out single-image benchmarks from a real 3D surface scan."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
from PIL import Image
import trimesh
from mesh_relief_labels import rasterize


def sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def orient(vertices, facing):
    axis = 'xyz'.index(facing[1])
    if axis == 1:  # Keep Z vertical when a flat object was stored as X/Z.
        xyz = vertices[..., [0,2,1]].copy()
        xyz[...,0] *= -1
    else:
        u, v = (axis+1)%3, (axis+2)%3
        xyz = vertices[..., [u,v,axis]].copy()
    if facing.startswith('-'):
        xyz[..., [0,2]] *= -1
    return xyz


def light_image(depth, valid, azimuth, width_mm, ambient=.36):
    # The input is a one-light synthetic render of measured geometry, never a photograph.
    _, w = depth.shape
    padded=np.where(valid, depth, np.percentile(depth[valid],5))
    dy,dx=np.gradient(padded,width_mm/(w-1))
    el=.52
    lx,ly,lz=np.cos(azimuth)*np.cos(el),np.sin(azimuth)*np.cos(el),np.sin(el)
    lambert=np.maximum((lz-lx*dx-ly*dy)/np.sqrt(1+dx*dx+dy*dy), 0)
    light=np.where(valid,(ambient+(1-ambient)*lambert)**(1/2.2),.93)
    return np.uint8(np.clip(light[...,None]*[214,203,187],0,255))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('scan',type=Path)
    p.add_argument('output',type=Path)
    p.add_argument('--object-id',required=True)
    p.add_argument('--group',required=True,help='Group related scans together; never train or tune on the holdout')
    p.add_argument('--source-url',required=True)
    p.add_argument('--facing',choices=['+x','-x','+y','-y','+z','-z'],required=True)
    p.add_argument('--crop',type=float,nargs=4,metavar=('U0','V0','U1','V1'),default=[.05,.05,.95,.95],
                   help='Fractional oriented scan bounds, not an image crop')
    p.add_argument('--samples',type=int,default=448)
    p.add_argument('--width-mm',type=float,default=100.)
    p.add_argument('--relief-range-mm',type=float,default=1.2)
    a=p.parse_args()
    u0,v0,u1,v1=a.crop
    if not (0<=u0<u1<=1 and 0<=v0<v1<=1 and 96<=a.samples<=768 and
            np.isfinite([a.width_mm,a.relief_range_mm]).all() and
            10<=a.width_mm<=250 and .2<=a.relief_range_mm<=6):
        p.error('Invalid crop or output dimensions')
    mesh=trimesh.load_mesh(a.scan,process=False)
    tris=orient(mesh.triangles,a.facing)
    low,high=tris.reshape(-1,3).min(0),tris.reshape(-1,3).max(0)
    xmin,ymin=low[:2]+(high-low)[:2]*[u0,v0]
    xmax,ymax=low[:2]+(high-low)[:2]*[u1,v1]
    if xmin>=xmax or ymin>=ymax:
        p.error('Cannot rasterize a degenerate scan')
    aspect=(ymax-ymin)/(xmax-xmin)
    if not .2<=aspect<=4:
        p.error('Use the actual face of the scan or a less elongated crop')
    nx=max(64,round(a.samples/max(1.,aspect)))
    ny=max(64,round(nx*aspect))
    z=rasterize(tris,(xmin,ymin,xmax,ymax),(ny,nx))
    valid=np.isfinite(z)
    if valid.mean()<.65:
        p.error('Not enough scan coverage: choose the actual front and a valid crop')
    lo,hi=np.percentile(z[valid],[1,99])
    if not hi>lo:
        p.error('Scan surface has no depth variation')
    gain=float(a.relief_range_mm/(hi-lo))
    # Keep raw projected heights with source coordinate units and explicit shallow mapping.
    # Mask rather than invent samples outside the scan.
    depth=np.where(valid,(z-lo)*gain,0).astype(np.float32)
    a.output.mkdir(parents=True,exist_ok=False)
    np.savez_compressed(a.output/'height.npz',height_mm=depth,scan_z_native=z,valid=valid)
    for j,az in enumerate([.24,1.48,3.38,4.62]):
        Image.fromarray(light_image(depth,valid,az,a.width_mm)).save(a.output/f'lighting-{j}.png')
    report=dict(object_id=a.object_id,holdout_group=a.group,split='external_holdout',
                source_url=a.source_url,scan_sha256=sha(a.scan),input_kind='real_scan_synthetic_relighting',
                facing=a.facing,rect_native=list(map(float,[xmin,ymin,xmax,ymax])),
                reference_native=float(lo),height_gain_mm_per_native_unit=gain,
                bounds_native=[low.tolist(),high.tolist()],coverage=float(valid.mean()),
                grid_xy=[z.shape[1],z.shape[0]],width_mm=a.width_mm,p01_p99_relief_span_mm=a.relief_range_mm,
                lighting_azimuth_rad=[.24,1.48,3.38,4.62])
    (a.output/'manifest.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report,indent=2))


if __name__=='__main__':
    main()
