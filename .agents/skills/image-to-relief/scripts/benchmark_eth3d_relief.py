"""ETH3D independent scan control for a real carved panel (not a shallow-groove gate)."""
import argparse
import hashlib

from PIL import Image, ImageDraw
from pathlib import Path
import json
import numpy as np

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("release", type=Path, help="Extract original RGB, projected depth, and JPG calibration")
parser.add_argument("output", type=Path, help="New report path")
parser.add_argument("--write-rgb", type=Path, help="Save the unwarped RGB crop as an array for infer.py")
parser.add_argument("--prediction", type=Path, help="Single-input Depth Anything disparity array on the crop")
parser.add_argument("--weights", type=Path, help="Model checkpoint for report provenance")
args = parser.parse_args()
if (args.prediction is None) != (args.weights is None):
    parser.error("--prediction and --weights are required together")
d = args.release
def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()

photo=d/'relief/images/dslr_images/DSC_0436.JPG'
raw=d/'relief/ground_truth_depth/dslr_images/DSC_0436.JPG'
cam=d/'relief/dslr_calibration_jpg/cameras.txt'
poses=d/'relief/dslr_calibration_jpg/images.txt'
record=poses.read_text().split(' dslr_images/DSC_0436.JPG')[0].splitlines()[-1].split()
camid,model,w,h,*par=list(line.split() for line in cam.read_text().splitlines() if line and not line.startswith('#') and line.split()[0]==record[8])[0]
if model != 'THIN_PRISM_FISHEYE':
    raise ValueError('Expected original distorted camera calibration')
w,h=int(w),int(h)
fx,fy,cx,cy,k1,k2,p1,p2,k3,k4,sx,sy=map(float,par)
x0,y0,x1,y1=[round(v*5.76) for v in [410,333,690,479]]
with Image.open(photo) as im:
    if im.size != (w,h) or im.getexif().get(274,1) != 1 or raw.stat().st_size != 4*w*h:
        raise ValueError("RGB orientation/dimensions do not match projected depth")
    crop = im.crop((x0,y0,x1,y1)).convert("RGB")
    crop.thumbnail((960,960),Image.Resampling.LANCZOS)
if args.write_rgb:
    with args.write_rgb.open("xb") as stream:
        np.save(stream,np.asarray(crop),allow_pickle=False)
depth=np.memmap(raw,dtype='<f4',mode='r',shape=(h,w))[y0:y1,x0:x1]
valid=np.isfinite(depth)&(depth>0)
xp,yp=np.meshgrid((np.arange(x0,x1)+.5-cx)/fx,(np.arange(y0,y1)+.5-cy)/fy)
u,v=xp.copy(),yp.copy()
def distort(u,v):
 t=u*u+v*v; radial=1+t*(k1+t*(k2+t*(k3+t*k4)))
 return u*radial+2*p1*u*v+p2*(t+2*u*u)+sx*t, v*radial+2*p2*u*v+p1*(t+2*v*v)+sy*t
for _ in range(15):
 du,dv=distort(u,v);u+=xp-du;v+=yp-dv
du,dv=distort(u,v)
err=np.max(np.hypot(fx*(xp-du),fy*(yp-dv)))
if not err < .001:
    raise ValueError(f'Pixel unprojection round trip failed: {err}')
r=np.hypot(u,v);factor=np.divide(np.tan(r),r,out=np.ones_like(r),where=r!=0)
dd=np.where(valid,depth,0)
world=np.stack([dd*factor*u,dd*factor*v,dd],axis=-1)
# Coordinates declared on a 960 px crop of the original image, before viewing any prediction.
s=960/(x1-x0)
patches=[(310,230,340,264),(351,217,382,244),(381,259,406,289),(335,270,369,295)]
def points(box):
 a,b,c,e=[round(x/s) for x in box];return world[b:e,a:c][valid[b:e,a:c]]
# Independent reference checks: leave each designated visually flat patch out.
def plane(p):
 ctr=np.mean(p,axis=0);_,vec=np.linalg.eigh((p-ctr).T@(p-ctr)/len(p)); n=vec[:,0]
 if n[2]>0:n=-n
 return n,ctr
pts=[points(b) for b in patches]
if min(map(len,pts)) < 100:
    raise ValueError("Insufficient independent depth in the plane references")
reports=[]
for i,p in enumerate(pts):
 n,c=plane(np.concatenate([q for j,q in enumerate(pts) if i!=j]))
 z=1000*((p-c)@n);reports.append(dict(pixels=len(p),bias_mm=float(np.median(z)),mae_mm=float(np.mean(abs(z))),p90_mm=float(np.quantile(abs(z),.9))))
n,c=plane(np.concatenate(pts))
z=1000*((world-c)@n)
mesh=np.asarray([[95,148],[882,113],[920,416],[205,431]])
maskim=Image.new('L',(depth.shape[1],depth.shape[0])); ImageDraw.Draw(maskim).polygon([tuple(row/s) for row in mesh],fill=255); roi=np.array(maskim)>0
usable=roi&valid
out={'patches':patches,'panel_polygon':mesh.tolist(),'region':[x0,y0,x1,y1],'coverage':float(valid[roi].mean()),'calibration_max_reprojection_error_px':float(err),'leave_one_patch_out':reports,'height_mm_p10_p50_p90':np.quantile(z[usable],[.1,.5,.9]).tolist(),'orientation_to_camera_xyz':n.tolist()}
out.update(
    geometry="ETH3D independent laser scan, local signed height along substrate normal",
    license="CC BY-NC-SA 4.0",
    source="https://www.eth3d.net/datasets",
    dataset_paper="https://www.eth3d.net/data/schoeps2017cvpr.pdf",
    group="ETH3D-relief", image_id="DSC_0436", not_used_for_training=True,
    photo_sha256=sha(photo), depth_sha256=sha(raw), cameras_sha256=sha(cam), images_sha256=sha(poses),
    usable_panel_pixels=int(usable.sum()), crop_input_size=list(crop.size),
)
if max(r["p90_mm"] for r in reports) > 2.0 or usable.sum()<5000:
    raise ValueError("Independent substrate consistency or scan coverage is insufficient")
if args.prediction:
    values = np.load(args.prediction,allow_pickle=False)
    if values.shape!=crop.size[::-1] or not np.isfinite(values).all():
        raise ValueError("Prediction shape or finite values do not match the provided crop")
    disparity = np.asarray(Image.fromarray(values.astype(np.float32)).resize(
        (x1-x0,y1-y0), Image.Resampling.BILINEAR))
    # Plane is affine in calibrated ray coordinates in inverse-depth space.
    # Only fit a disparity offset/ramp on flat reference pixels, never relief scale.
    field = np.stack([factor*u,factor*v,np.ones_like(u)],axis=-1)
    background = np.zeros_like(valid)
    for a,b,c,e in patches:
        a,b,c,e = (round(q/s) for q in (a,b,c,e))
        background[b:e,a:c]=True
    background &= valid
    coef = np.linalg.lstsq(field[background],disparity[background],rcond=None)[0]
    residual = disparity-field@coef
    ref = z[usable]
    pred = residual[usable]
    protrusion, depression = ref >= 10, ref <= -10
    correct_raised = float(np.mean(pred[protrusion] > 0))
    correct_recessed = float(np.mean(pred[depression] < 0)) if depression.sum() >= 100 else None
    out["frozen_depth_anything"] = dict(
        checkpoint_sha256=sha(args.weights), prediction_array_sha256=sha(args.prediction),
        pearson_after_background_subtraction=float(np.corrcoef(ref,pred)[0,1]),
        signed_agreement_at_abs_height_ge_10mm=float(np.mean(
            np.sign(ref[abs(ref)>=10])==np.sign(pred[abs(ref)>=10]))),
        true_raised=int(protrusion.sum()), true_recessed=int(depression.sum()),
        always_raised_agreement=float(protrusion.sum()/(protrusion|depression).sum()),
        raised_recall=correct_raised, recessed_recall=correct_recessed,
        balanced_signed_accuracy=None if correct_recessed is None else (correct_raised+correct_recessed)/2,
        sign_metric_scope="Broad-height direction only; not metric disparity or an STL accuracy score",
    )
with args.output.open("x") as stream:
    stream.write(json.dumps(out,indent=2)+"\n")
print(json.dumps(out,indent=2))
