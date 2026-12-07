"""Rasterize Martine warrior_head scan at the exact documented MVS camera."""
import argparse,json,os,subprocess,hashlib
from pathlib import Path
import numpy as np
from PIL import Image
from scipy.ndimage import binary_erosion,gaussian_filter
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument("fixture",type=Path)
parser.add_argument("raster",type=Path)
parser.add_argument("--frame",choices=("003","069","072"),default="003")
args=parser.parse_args()
folder,raster=args.fixture.resolve(),args.raster.resolve()
tag=args.frame
os.chdir(folder)
with open("gt.ply","rb") as check:
 if hashlib.file_digest(check,"sha256").hexdigest()!="4c24ec550a4c271d5ce68e69e6634eaa4f5d496eed7f4b9a33950fd3ad549058":
  raise ValueError("expected pinned version 4 scan member")
data=json.loads(Path("mvs-d8-camera.json").read_text())
v=next(x for x in data["views"] if x["path"]==f"images/{tag}.exr")
i=next(x for x in data["intrinsics"] if x["intrinsicId"]==v["intrinsicId"])
tr=next(x["pose"]["transform"] for x in data["poses"] if x["poseId"]==v["poseId"])
R=np.array(tr["rotation"],dtype=float).reshape(3,3)
C=np.array(tr["center"],dtype=float)
w,h=int(v["width"]),int(v["height"])
f=float(i["focalLength"])*w/float(i["sensorWidth"])
c=np.array(i["principalPoint"],dtype=float)+[w*.5,h*.5]
nv,nf=9192475,18304152
with open("gt.ply","rb") as file:
 header=b""
 while not header.endswith(b"end_header\n"):
  row=file.readline()
  if not row or len(header)>2048:raise ValueError("header")
  header+=row
 offset=file.tell()
assert Path("gt.ply").stat().st_size==offset+nv*12+nf*13
vt=np.memmap("gt.ply",dtype="<f4",offset=offset,mode="r",shape=(nv,3))
with open("v-"+tag+".bin","wb") as out:
 for k in range(0,nv,250000):
  a=(vt[k:k+250000]*[1.,-1.,-1.]-C)@R
  assert np.isfinite(a).all() and (a[:,2]>0).all()
  np.asarray(np.column_stack((a[:,:2]/a[:,2:3]*f+c,1/a[:,2])),dtype="<f4").tofile(out)
with open("gt.ply","rb") as src, open("faces.bin","wb") as dest:
 src.seek(offset+nv*12)
 while b:=src.read(1048576):dest.write(b)
subprocess.run([str(raster),"v-"+tag+".bin","faces.bin",str(nv),str(nf),str(w),str(h),"z-"+tag+".bin"],check=True)
z=np.fromfile("z-"+tag+".bin",dtype="<f4").reshape(h,w)
pred=np.isfinite(z)
mask=np.asarray(Image.open("mask-"+tag+".png").convert("L"))>127
valid=pred&mask
iou=float((pred&mask).sum()/(pred|mask).sum())
if iou<.98:
 raise ValueError(f"scan/photo silhouette failed registration: {iou:.4f}")
print("iou",iou,"valid",valid.sum(),"range",float(z[valid].min()),float(z[valid].max()))
Path(f"registration-{tag}.json").write_text(json.dumps({"silhouette_iou":iou,"valid_pixels":int(valid.sum())})+"\n")
np.savez_compressed("exact-"+tag+".npz",depth_mm=z,valid=valid)
rgb=np.asarray(Image.open("rgb-"+tag+".png").convert("RGB"))
yy,xx=np.where(valid)
crop=np.s_[yy.min()-5:yy.max()+6,xx.min()-5:xx.max()+6]
fill=np.where(pred,z,np.nanmedian(z[valid]))
sy,sx=np.gradient(-gaussian_filter(fill,1.))
normal=np.dstack((-sx,-sy,np.ones(z.shape))); normal/=np.linalg.norm(normal,axis=2,keepdims=True)
lit=np.clip(.2+.72*(normal@np.array([-.6,-.4,.68])),.03,1)
ref=np.repeat((lit*255).astype(np.uint8)[...,None],3,axis=2);ref[~binary_erosion(pred,iterations=4)]=0
Image.fromarray(np.concatenate((rgb[crop],ref[crop]),axis=1)).save("landmarks-"+tag+".png")
