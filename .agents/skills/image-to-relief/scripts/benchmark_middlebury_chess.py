"""Score raised and same-board pattern controls under separately photographed light."""
import argparse,hashlib,json,re
from pathlib import Path
import numpy as np
from PIL import Image
def digest(path):
    with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()

p=argparse.ArgumentParser(description=__doc__)
p.add_argument('data',type=Path);p.add_argument('report',type=Path);p.add_argument('--verify-geometry-only',action='store_true')
p.add_argument('--exposure-series',action='store_true',help='Five real exposures at fixed Middlebury ambient L0 lighting')
args=p.parse_args();D=args.data
expected={
 'im0.png':'51648f7690101567605d564832380268c80faa630313ee9d2f43fd905bae997d',
 'disp0.pfm':'bbb83aadad141cc05231b5d4ca02c5f83a785e8822a5caa99da81440b764ef38',
 'calib.txt':'9027051848cc40daf6ba0048b64cdf9a01a2e3035d71dcbff5bfcfe8ee02d7d1',
 'im0e0.png':'33cb18397b1246627718eef83c8e038bb189d729e2015702ec7bfcbe573532c7',
}
if args.exposure_series:
 expected.update({f'l0-e{i}.png':h for i,h in enumerate((
     '99caa18f20c2725ca4f8d9845beaa61ea771f8944d210130f6767536b8346db5',
     '91a51188ae166c0d1065da8b990d959b1ec44ce93abe6b059efad276727c32b3',
     expected['im0.png'],
     '202c91f5234c378ac63db13c622ca80ca05814bdb7a56c6e990d429e629ace61',
     '2ae71d89711b04b3008160cedcdaac99d8d88fd3b9889a0433a5a876b1eb896b',
 ))})
if any(digest(D/k)!=v for k,v in expected.items()):raise ValueError('Unexpected original data.')
root=Path(__file__).resolve().parents[1]
with (D/'disp0.pfm').open('rb') as f:
 assert f.readline().strip()==b'Pf'
 w,h=map(int,f.readline().split())
 assert float(f.readline().strip())<0
 disp=np.frombuffer(f.read(),'<f4').reshape(h,w)[::-1]
c=(D/'calib.txt').read_text()
f,_,cx,_,_,cy,*_=map(float,re.search(r'cam0=\[([^\]]+)\]',c)[1].replace(';',' ').split())
base=float(re.search('baseline=(.*)',c)[1]);off=float(re.search('doffs=(.*)',c)[1])
y,x=np.indices(disp.shape)
ok=np.isfinite(disp)&(disp>0)
def circle(cx,cy,r):return (x-cx)**2+(y-cy)**2<=r*r
planes=[(770,535,10),(913,652,11),(1225,577,10),(1190,544,9),(754,557,8)]
roi={'dark':(820,594,10),'light':(868,652,10),'raised':(866,520,8)}
# Fit calibrated 3D points; the held controls are never used in the fit.
def xyz(m):
 z=f*base/(disp[m]+off)
 return np.c_[(x[m]-cx)*z/f,(y[m]-cy)*z/f,z]
s=np.logical_or.reduce([circle(*p) for p in planes]);P=xyz(s&ok)
keep=np.ones(len(P),bool)
for _ in range(5):
 mean=P[keep].mean(0); Q=P[keep]-mean; n=np.linalg.svd(Q,full_matrices=False)[2][-1]
 if n[2]>0:n=-n
 d=(P-mean)@n; keep=np.abs(d)<2.4
 assert keep.mean()>.60
def stats(a):return np.percentile(a,[5,50,95]).round(4).tolist()
controls={}
for key,p in roi.items():
 m=circle(*p);controls[key]={'coverage':float((ok&m).sum()/m.sum()),'height_mm':stats((xyz(ok&m)-mean)@n)}
meta={'source':'https://vision.middlebury.edu/stereo/data/scenes2021/data/chess1/',
      'input_sha256':expected,'fixture':'Middlebury Mobile 2021 chess1; one scene, two separate photo inputs',
      'plane_fit_regions':planes,'held_regions':roi,'plane_fit_kept_fraction':float(keep.mean()),'measured_controls':controls}
assert max(abs(controls[k]['height_mm'][1]) for k in ('dark','light'))<2.0
assert min(controls[k]['coverage'] for k in controls)>=.90
assert controls['raised']['height_mm'][0]>10
if args.exposure_series:
 tags=tuple(f'l0-e{i}' for i in range(5))
 meta['fixture']='Middlebury Mobile 2021 chess1; five real exposures, same ambient L0 and left camera; one scene'
 meta['exposures_source']=meta['source']+'ambient/L0/'
 meta['default_equals_e2']=expected['im0.png']==expected['l0-e2.png']
 meta['photometric_checks']={}
 def rgb(tag):
  a=np.asarray(Image.open(D/(tag+'.png')).convert('RGB'))
  if a.shape!=(h,w,3):raise ValueError(f'Wrong image size: {tag}')
  return a
 reference=rgb('l0-e2').mean(2)
 anchors=[(820,594),(868,652),(866,520),(1190,544),(754,557)]
 def edge(image):
  dy,dx=np.gradient(image)
  return np.hypot(dx,dy)
 ref_edge=edge(reference)
 for tag in tags:
  a=rgb(tag);gray=a.mean(2); e=edge(gray)
  shifts=[]
  for px,py in anchors:
   def patch(arr,dx=0,dy=0):return arr[py+dy-18:py+dy+18,px+dx-18:px+dx+18].ravel()
   aa=patch(ref_edge)
   score,dx,dy=max((np.corrcoef(aa,patch(e,dx,dy))[0,1],dx,dy)
                  for dx in range(-3,4) for dy in range(-3,4))
   if not np.isfinite(score) or score<.45 or max(abs(dx),abs(dy))>1:
    raise ValueError(f'Exposure registration failed: {tag} {px},{py} {score,dx,dy}')
   shifts.append([dx,dy,round(float(score),4)])
  meta['photometric_checks'][tag]={
   'registration_dx_dy_gradient_ncc':shifts,
   'region_luma_and_clip_fraction':{
    key:{'median_rgb_mean':round(float(np.median(gray[circle(*p)])),2),
         'all_black':round(float(np.mean(np.all(a[circle(*p)]==0,axis=1))),4),
         'any_white_channel':round(float(np.mean(np.any(a[circle(*p)]==255,axis=1))),4)}
    for key,p in roi.items()}}
else:
 tags=('im0','im0e0')
if args.verify_geometry_only:
 args.report.write_text(json.dumps(meta,indent=2)+'\n')
 raise SystemExit
meta['models']={k:digest(root/'checkpoints'/f'native-{k}.safetensors') for k in ('coarse','detail')}
meta['model_scope']='Frozen Intuition Native; independent 1400-pixel RGB inference per photo; residuals are relative, not print millimeters.'
# Inverse depth is locally affine on a single perspective plane. Native height
# is not metric; use the same image-domain affine detrending independently.
A=np.stack((np.ones_like(x),(x-cx)/f,(y-cy)/f),-1)
fit=s&ok; res={}
for tag in tags:
 with np.load(D/(tag+'.npz')) as pred:
  out={}
  for name in ('coarse','correction','height'):
   p=np.array(Image.fromarray(pred[name]).resize((w,h),Image.Resampling.BILINEAR))
   b=np.linalg.lstsq(A[fit],p[fit],rcond=None)[0]
   resid=p-A@b
   med={k:stats(resid[circle(*r)&ok]) for k,r in roi.items()}
   out[name]={'relative_residual_p05_median_p95':med,'dark_minus_light':med['dark'][1]-med['light'][1],
    'raised_over_both':med['raised'][1]-max(med['dark'][1],med['light'][1])}
  res[tag]=out
meta['frozen_native_comparison']=res
args.report.write_text(json.dumps(meta,indent=2,allow_nan=False)+'\n')
