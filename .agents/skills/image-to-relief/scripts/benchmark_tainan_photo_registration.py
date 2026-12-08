"""Match the release's fixed reference to original photos before any ML scores."""
import argparse,csv,hashlib,json
from pathlib import Path
import numpy as np
from PIL import Image,ImageOps
from skimage.feature import SIFT, match_descriptors
from skimage.measure import ransac
from skimage.transform import ProjectiveTransform
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('release_root',type=Path,help='Root of extracted Zenodo 22047335 files')
parser.add_argument('out',type=Path,help='Report and optional contact sheets destination')
parser.add_argument('--contact-sheets',action='store_true')
args=parser.parse_args()
d=args.release_root
args.out.mkdir(parents=True,exist_ok=True)
rows=list(csv.reader((d/'checksums_sha256.csv').open()))
names=['annotations/repeatability_sessions/session_B/assets/rti_unmarked.png','data/rti_images/DSC04102.JPG','data/rti_images/DSC04147.JPG']
def photo(path):
 checksum=hashlib.sha256((d/path).read_bytes()).hexdigest()
 assert any(checksum in row and any(x.endswith(path) for x in row) for row in rows),path
 with Image.open(d/path) as im:
    original=ImageOps.exif_transpose(im).convert('RGB')
 scale=min(1,1350/max(original.size))
 im=original.resize(tuple(round(z*scale) for z in original.size),Image.Resampling.LANCZOS)
 return original,im,checksum
def feature(im):
 sift=SIFT(n_octaves=6,c_dog=.009)
 sift.detect_and_extract(np.asarray(im.convert('L'))/255.)
 return sift.keypoints[:,::-1].astype(float),sift.descriptors
ref_native,ref,rs=photo(names[0]); pts,desc=feature(ref)
print('reference',ref.size,len(pts),flush=True)
report={'reference':{'path':names[0],'sha256':rs,'size':list(ref.size)},'frames':{}}
for path in names[1:]:
 original,img,sha=photo(path);si=np.array(original.size)/img.size
 p2,d2=feature(img)
 pairs=match_descriptors(desc,d2,metric='euclidean',cross_check=True,max_ratio=.72)
 xy=pts[pairs[:,0]]; target=p2[pairs[:,1]]
 # Leave one checkerboard parity out of fit for a geometric reproducibility check.
 training=(xy.astype(int)//180).sum(1)%2==0
 model,inliers=ransac((xy[training],target[training]),ProjectiveTransform,min_samples=4,residual_threshold=2,max_trials=5000,rng=24)
 assert model is not None and inliers.sum()>=12
 e=np.linalg.norm(model(xy[~training])-target[~training],axis=1)
 corners=np.array([[0,0],[ref.width,0],[0,ref.height],[ref.width,ref.height]])
 mapped=model(corners)
 valid=e<=2
 hull=None
 if valid.sum()>=3:
  from scipy.spatial import ConvexHull
  hull=ConvexHull(xy[~training][valid]).volume/(ref.width*ref.height)
 key=Path(path).stem
 rec={'original_size':list(original.size),'comparison_size':list(img.size),'sha256':sha,'ref_to_original_oriented':(np.diag([*si,1])@model.params).tolist(),'reciprocal_matches':len(pairs),'fit_inliers':int(inliers.sum()),'heldout_matches':len(e),'heldout_within_2px':int(valid.sum()),'heldout_error_px_p50_p90_p95':np.quantile(e,[.5,.9,.95]).tolist(),'heldout_support_convex_hull_fraction':hull,'reference_corners_in_comparison_frame':mapped.tolist()}
 report['frames'][key]=rec;print(key,rec,flush=True)
 if not args.contact_sheets: continue
 # Pull original pixels onto the release reference for independent visual inspection.
 map8=(model.params/model.params[2,2]).ravel()[:8]
 warped=img.transform(ref.size,Image.Transform.PERSPECTIVE,map8,Image.Resampling.BILINEAR)
 overlay=Image.blend(ref,warped,.5)
 contact=Image.new('RGB',(ref.width*3,ref.height))
 for i,im in enumerate((ref,warped,overlay)):contact.paste(im,(i*ref.width,0))
 contact.thumbnail((1350,675));contact.save(args.out/f'{key}-photo-alignment.jpg',quality=88)
(args.out/'original-photo-registration.json').write_text(json.dumps(report,indent=2)+'\n')
