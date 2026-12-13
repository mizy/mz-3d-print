"""Review independently chosen source-image regions, not used as generation masks."""
import json
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw,ImageFont
from scipy.ndimage import gaussian_filter,distance_transform_edt
z=np.asarray(json.loads(Path('step-height.json').read_text()))
z1=np.asarray(json.loads(Path('../step-height.json').read_text()))
p=Image.open('source.png').convert('RGB')
I=np.array(p.convert('L'),dtype=float)
h,w=z.shape
assert z.shape==z1.shape==I.shape
areas={'outer ears / hair':(195,7,510,75),'X hairclip':(362,35,400,64),'near eye':(389,78,421,98),
       'near lens lower rim':(378,96,444,118),'far lens':(447,109,474,134),'mouth corner':(419,118,449,137),
       'front shop':(40,33,166,148),'rear shop':(520,32,645,160)}
def ge(a,s=.92):return np.hypot(*np.gradient(gaussian_filter(a,s)))
def edge(m,a,perc=.80):return (a>=np.quantile(a[m],perc))&m
R={}
for label,(x0,y0,x1,y1) in areas.items():
 m=np.zeros_like(I,bool);m[y0:y1,x0:x1]=True
 es=edge(m,ge(I))
 sd=distance_transform_edt(~es)
 R[label]={}
 for name,f in [('first_automatic_step',z1),('shape_priority_step',z)]:
  eg=edge(m,ge(f))
  gd=distance_transform_edt(~eg)
  R[label][name]={'source_within_3px':float(np.mean(gd[es]<=3)),'candidate_within_3px':float(np.mean(sd[eg]<=3))}
def shade(f):
 y,x=np.gradient(f,.3401,.3401)
 n=np.stack([-x,y,np.ones_like(x)],-1);n/=np.linalg.norm(n,axis=-1,keepdims=True)
 l=np.array([-.52,.61,.598])
 return Image.fromarray(np.uint8(np.clip(.25+.72*(n@l),.10,1)**.78*255)).convert('RGB')
m3=shade(z);m1=shade(z1)
f=ImageFont.truetype('/System/Library/Fonts/Supplemental/Arial.ttf',18)
f2=ImageFont.truetype('/System/Library/Fonts/Supplemental/Arial.ttf',16)
b=Image.new('RGB',(1240,920),'#f7f6f2');c=ImageDraw.Draw(b)
for i,(name,img) in enumerate([('Source / approved design',p),('STEP / first fully automatic',m1),('STEP / shape-priority',m3)]):
 x=24+i*410;c.text((x,20),name,font=f,fill='#27312f')
 b.paste(img.resize((376,105),Image.Resampling.LANCZOS),(x,55))
 b.paste(img.crop((305,31,510,176)).resize((376,266),Image.Resampling.LANCZOS),(x,175))
for j,key in enumerate(['near eye','near lens lower rim','far lens','mouth corner']):
 x0,y0,x1,y1=areas[key]
 c.text((31,470+j*101),key,font=f2,fill='#27312f')
 for i,img in enumerate((p,m1,m3)):
  b.paste(img.crop((x0-4,y0-4,x1+4,y1+4)).resize((193,66),Image.Resampling.LANCZOS),(200+i*327,464+j*101))
b.save('self-review.jpg',quality=94,optimize=True)
Path('self-review.json').write_text(json.dumps({'definition':'Within 3 source pixels (~1.02 mm) compares edge density matched by region, not eye semantics; visual check still required. All coordinates are evaluation-only.', 'features':R},indent=2)+'\n')
for key,r in R.items():
 print(key,{k:tuple(round(a,2) for a in v.values()) for k,v in r.items()})
