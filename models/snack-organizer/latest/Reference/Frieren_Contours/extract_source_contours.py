"""@entry Extract artwork edges from the approved orthographic image crops."""
from pathlib import Path
import json, sys
import numpy as np
from PIL import Image,ImageDraw,ImageFont
from scipy.ndimage import gaussian_filter,binary_dilation,label
from skimage.feature import canny
from skimage.morphology import skeletonize
from skimage.measure import approximate_polygon
out=Path(sys.argv[1]); src=Path(sys.argv[2]); im=Image.open(src).convert('RGB')
# Keep the true source pixel geometry. Do not warp the published concept.
S={'left':[(24,515,1410,790),[0.0135,0.031],(1.0,9)],
   'front':[(1450,515,1898,790),[0.012,0.030],(1.0,9)]}
parts={}
for key,(box,thresholds,(sig,minrun)) in S.items():
 a=im.crop(box); h,w=np.asarray(a).shape[:2]
 L=np.array(a.convert('L'))/255.
 high=L-gaussian_filter(L,13)
 light=.61*L+.68*high
 m=np.ones((h,w),dtype=bool);m[:24,:]=False;m[-11:,:]=False;m[:,:37]=False;m[:,-20:]=False
 if key=='front':m[:120]=False;m[:,:28]=False
 elif key=='left':m[14:24,628:827]=True
 e=canny(light,sigma=sig,low_threshold=thresholds[0],high_threshold=thresholds[1],mask=m)
 labs,n=label(e,structure=np.ones((3,3),int));sizes=np.bincount(labs.ravel()); sizes[0]=0
 e=sizes[labs]>=minrun
 # Remove the traced straight rim or sole when nearly horizontal and long.
 for i in range(1,n+1):
  if sizes[i]<minrun:continue
  ys,xs=np.where(labs==i)
  if xs.max()-xs.min()>w*.66 and (ys.max()-ys.min()<10 or (ys.min()<13 or ys.max()>h-12)):
   e[labs==i]=False
 # Keep long material boundaries; prune isolated shadow crumbs away from the face.
 ids,nn=label(e,structure=np.ones((3,3),int)); counts=np.bincount(ids.ravel()); counts[0]=0
 yy,xx=np.mgrid[:h,:w]
 face=(xx>634)&(xx<849)&(yy>60)&(yy<196) if key=='left' else np.zeros((h,w),bool)
 e=(counts[ids]>=16)|(e&face)
 e=skeletonize(e)
 parts[key]=(a,e,box,thresholds)
 png=np.where(e,20,np.where(binary_dilation(e,iterations=1),158,255)).astype('uint8')
 Image.fromarray(png).save(out/f'{key}_contour.png')
def make_paths(e):
 coords=set(zip(*np.where(e)))
 around=[(-1,0),(1,0),(0,-1),(0,1),(-1,-1),(-1,1),(1,-1),(1,1)]
 def neighbors(p):
  r,c=p; picks=[]
  for dr,dc in around:
   q=(r+dr,c+dc)
   if q not in coords:continue
   if dr and dc and ((r+dr,c) in coords or (r,c+dc) in coords):continue
   picks.append(q)
  return picks
 adj={p:neighbors(p) for p in coords}
 seen=set()
 def code(a,b):return (a,b) if a<b else (b,a)
 def run(a,b):
  seq=[a,b];seen.add(code(a,b))
  while len(adj[b])==2:
   nxt=next(x for x in adj[b] if x!=a)
   if code(b,nxt) in seen:break
   seen.add(code(b,nxt));seq.append(nxt);a,b=b,nxt
  return seq
 traces=[]
 for p in sorted(adj,key=lambda p:(len(adj[p])==2,p)):
  for v in adj[p]:
   if code(p,v) not in seen:
    t=run(p,v)
    if len(t)>=3:traces.append(approximate_polygon(np.array(t,float)[:,::-1]+.5,tolerance=.47))
 return traces
for k,(a,e,box,threshold) in parts.items():
 paths=make_paths(e)
 flat=''.join('<path d="M'+' L'.join(f'{x:.2f} {y:.2f}' for x,y in l)+'"/>' for l in paths if len(l)>1)
 (out/f'Frieren_{k}_Extracted.svg').write_text(f'<svg xmlns="http://www.w3.org/2000/svg" width="{a.width}" height="{a.height}" viewBox="0 0 {a.width} {a.height}"><g fill="none" stroke="#191612" stroke-width="1.04" stroke-linecap="round" stroke-linejoin="round">{flat}</g></svg>\n')
def f(s):return ImageFont.truetype('/System/Library/Fonts/Hiragino Sans GB.ttc',s)
board=Image.new('RGB',(1540,1330),'#f6f2e8')
g=ImageDraw.Draw(board)
def txt(x,y,t,n=22):g.text((x,y),t,font=f(n),fill='#2a3533')
def overlay(a,e):
 ra=np.asarray(a).copy();b=binary_dilation(e,iterations=1);ra[b]=(.75*ra[b]+.25*np.array([62,122,113])).astype('uint8');ra[e]=(.12*ra[e]+.88*np.array([44,107,96])).astype('uint8')
 return Image.fromarray(ra)
txt(25,17,'从确认稿直接提取｜芙莉莲与花草',32)
a,e,*_=parts['left']; txt(25,73,'左侧：原图与提取轮廓叠加',23)
board.paste(overlay(a,e),(25,113))
txt(25,411,'左侧：轮廓线稿',23)
board.paste(Image.open(out/'left_contour.png').convert('RGB'),(25,448))
a,e,*_=parts['front'];txt(25,747,'正面：原图与轮廓叠加',23);txt(585,747,'正面：轮廓线稿',23)
board.paste(overlay(a,e),(25,786));board.paste(Image.open(out/'front_contour.png').convert('RGB'),(585,786))
a,e,*_=parts['left']; c=(640,65,850,192)
txt(1090,747,'五官原图叠线',23)
o=overlay(a,e).crop(c).resize((405,245));board.paste(o,(1090,786))
txt(25,1083,'按原图像素坐标提线，未改人物比例。光影边可能比真实轮廓多，尚未转成深度。',20)
txt(25,1118,'确认稿未显示右侧正视，因此未从其他视图推造右侧轮廓。',20)
board=board.crop((0,0,1540,1168));board.save(out/'Frieren_Extracted_Contours.png',optimize=True)
(out/'extraction.json').write_text(json.dumps({k:{'source_crop_xyxy_px':box,'canny_thresholds':th,'edge_pixels':int(e.sum())} for k,(a,e,box,th) in parts.items()},indent=2)+'\n')
