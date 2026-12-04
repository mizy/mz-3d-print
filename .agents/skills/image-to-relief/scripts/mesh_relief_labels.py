"""Orthographic triangle rasterizer for the +Z side of curated, oriented STL meshes."""
import hashlib
import json
from pathlib import Path
import sys

import numpy as np
import trimesh


def rasterize(tris,rect,shape):
    xmin,ymin,xmax,ymax=rect
    ny,nx=shape
    t=tris.copy()
    t[:,:,0]=(t[:,:,0]-xmin)*(nx-1)/(xmax-xmin)
    t[:,:,1]=(ymax-t[:,:,1])*(ny-1)/(ymax-ymin)
    frame=np.full(ny*nx,-np.inf,np.float32)
    for start in range(0,len(t),8192):
        a=t[start:start+8192]
        low=np.maximum(np.ceil(a[:,:,:2].min(1)-1e-7),(0,0)).astype(np.int32)
        hi=np.minimum(np.floor(a[:,:,:2].max(1)+1e-7),(nx-1,ny-1)).astype(np.int32)
        ab,ac=a[:,1]-a[:,0],a[:,2]-a[:,0]
        do=ab[:,0]*ac[:,1]-ab[:,1]*ac[:,0]
        ok=(np.abs(do)>1e-9)&np.all(hi>=low,axis=1)
        a,ab,ac,do,low,hi=[x[ok] for x in (a,ab,ac,do,low,hi)]
        w=(hi[:,0]-low[:,0]+1)
        counts=w*(hi[:,1]-low[:,1]+1)
        base=np.cumsum(counts)-counts
        ii=np.repeat(np.arange(len(a)),counts)
        off=np.arange(len(ii))-base[ii]
        x=low[ii,0]+off%w[ii]; y=low[ii,1]+off//w[ii]
        dx,dy=x-a[ii,0,0],y-a[ii,0,1]
        u=(dx*ac[ii,1]-dy*ac[ii,0])/do[ii]
        v=(ab[ii,0]*dy-ab[ii,1]*dx)/do[ii]
        keep=(u>=-1e-7)&(v>=-1e-7)&(u+v<=1+1e-7)
        z=a[ii,0,2]+u*ab[ii,2]+v*ac[ii,2]
        np.maximum.at(frame,(y*nx+x)[keep],z[keep])
    return frame.reshape(shape)


def main():
    manifest, output = map(Path,sys.argv[1:])
    output.mkdir(parents=True,exist_ok=True)
    rows = json.loads(manifest.read_text())
    seen = {}
    for row in rows:
        source = Path(row['mesh'])
        digest = hashlib.file_digest(source.open('rb'),'sha256').hexdigest()
        if digest in seen and row['split'] != seen[digest]:
            raise ValueError('Duplicate mesh across train/validation')
        seen[digest] = row['split']
        if source.suffix.lower() != '.stl':
            raise ValueError('Orient the mesh and export STL first')
        mesh = trimesh.load_mesh(source, process=False)
        (xmin,ymin,_),(xmax,ymax,_) = mesh.bounds
        if 'xy_rect_mm' in row:
            xmin,ymin,xmax,ymax=row['xy_rect_mm']
        nx = max(72,round(448*(xmax-xmin)/max(xmax-xmin,ymax-ymin)))
        ny = max(72,round(448*(ymax-ymin)/max(xmax-xmin,ymax-ymin)))
        field=rasterize(mesh.triangles,(xmin,ymin,xmax,ymax),(ny,nx))
        mask=np.isfinite(field)
        if not mask.any():
            raise ValueError(f'Empty projection: {source}')
        ref = float(row.get('reference_z',np.percentile(field[mask],6)))
        field = np.where(mask,field-ref,0).astype('float32')
        # Convert each display-scale CAD surface to one documented shallow amplitude.
        # Use only this scaled field as renderer geometry and as the label.
        peak=float(np.percentile(np.abs(field[mask]),99.5))
        if peak<=0:
            raise ValueError(f'Flat projection: {source}')
        gain=float(row.get('height_range_mm',.50))/peak
        label=np.clip(field*gain,-.64,.64)
        np.savez_compressed(output/(row['name']+'.npz'),height_mm=label,hit_mask=mask,
                            source_sha256=digest, group=row['group'], split=row['split'],
                            category=row['category'], norm_gain=gain,reference_z=ref)
        print(json.dumps({'name':row['name'],'shape':[ny,nx],'coverage':float(mask.mean()),
                          'range':list(map(float,(label.min(),label.max()))),'source_sha256':digest}),flush=True)


if __name__=='__main__':
    main()
