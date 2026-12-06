"""Score the delivered binary STL itself against the signed calibration geometry."""
import argparse
import json
from pathlib import Path
import struct

import numpy as np
import trimesh

from mesh_relief_labels import rasterize
from relief import STL, sha


def region_profiles(z, mask):
    """Fixed central vs nearby shoulder distances in reference-grid pixels."""
    yy, xx = np.ogrid[-11:12, -11:12]
    r = np.maximum(abs(yy),abs(xx))
    offsets = np.argwhere((r>0)&(r<=11))-11
    near = offsets[np.max(abs(offsets),axis=1)<=5]
    profiles={}
    for i,name in enumerate(("blank","paint","groove","painted_groove"),1):
        center=mask==i
        points=np.argwhere(center)
        if not len(points):
            raise ValueError("Missing calibration region")
        expand=lambda steps: np.unique(
            np.maximum(0,np.minimum(np.array(mask.shape)-1,points[:,None,:]+steps[None,:,:])).reshape(-1,2),axis=0)
        outside=np.zeros(mask.shape,bool)
        rim=expand(offsets)
        outside[rim[:,0],rim[:,1]]=True
        inner=expand(near)
        outside[inner[:,0],inner[:,1]]=False
        outside &= mask==0
        if not outside.any():
            raise ValueError("Missing local shoulder")
        profiles[name]=float(z[center].mean()-z[outside].mean())
    return profiles


def evaluate(stl, receipt, truth, minimum):
    with stl.open("rb") as f:
        f.seek(80)
        raw=f.read(4)
        if len(raw)!=4:
            raise ValueError("Expected a complete binary STL header")
        count=struct.unpack("<I",raw)[0]
    if not 0<count<=3_000_000 or stl.stat().st_size!=84+count*STL.itemsize:
        raise ValueError("Unexpected binary STL triangle count")
    q=json.loads(receipt.read_text())
    if q["sha256"]!=sha(stl) or q["triangles"]!=count:
        raise ValueError("STL differs from the recorded export")
    records=np.fromfile(stl,dtype=STL,offset=84)
    tri=records["vertex"]
    if not np.isfinite(tri).all():
        raise ValueError("Invalid vertex coordinates")
    m=trimesh.load_mesh(stl)
    if not m.is_watertight or not m.is_winding_consistent or m.volume<=0 or len(m.split())!=1:
        raise ValueError("Expected a single closed outward-wound solid")
    xmin,ymin,zmin=m.bounds[0]
    xmax,ymax,zmax=m.bounds[1]
    if abs(zmin)>1e-5:
        raise ValueError("The printable back is not at Z=0")
    base_faces=np.isclose(tri[:,:,2],zmin,atol=1e-6).all(1)
    if not base_faces.any() or abs(m.area_faces[base_faces].sum()-(xmax-xmin)*(ymax-ymin))>.001:
        raise ValueError("The planar back does not cover the rectangular footprint")
    with np.load(truth,allow_pickle=False) as f:
        depth, labels, span=f["detail_mm"],f["focus_labels"],float(f["board_width_mm"])
    if depth.ndim!=2 or depth.shape!=labels.shape or min(depth.shape)<32 or not np.isfinite(depth).all():
        raise ValueError("Invalid registered reference board")
    if abs(xmax-xmin-span)>.002 or abs(ymax-ymin-span*depth.shape[0]/depth.shape[1])>.002:
        raise ValueError("Export must use the calibrated board width and preserve aspect")
    z=rasterize(tri,(xmin,ymin,xmax,ymax),depth.shape)
    if not np.isfinite(z).all():
        raise ValueError("STL upper geometry has incomplete coverage")
    if z.min()+1e-5 < minimum:
        raise ValueError("Relief breaches the specified minimum plate thickness")
    p=region_profiles(z,labels)
    t=region_profiles(depth,labels)
    return dict(file_sha256=q["sha256"], truth_sha256=sha(truth), triangles=count,
                dimension_xyz_mm=m.extents.tolist(), flat_back=True,
                closed_single_solid=True, min_plate_thickness_mm=float(z.min()),
                signed_profiles_mm={k:{"truth":t[k],"stl":p[k]} for k in t},
                groove_below_minus_0_03_mm=all(p[k]<=-.03 for k in ("groove","painted_groove")),
                paint_abs_below_0_02_mm=abs(p["paint"])<=.02)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for key in ("stl","receipt","truth","output"):
        p.add_argument(key,type=Path)
    p.add_argument("--minimum",type=float,default=1.6)
    a=p.parse_args()
    if not np.isfinite(a.minimum) or a.minimum<=0:
        p.error("Expected a positive minimum thickness")
    report=evaluate(a.stl,a.receipt,a.truth,a.minimum)
    with a.output.open("x") as f:
        f.write(json.dumps(report,indent=2)+"\n")
    print(json.dumps(report,indent=2))


if __name__=="__main__":
    main()
