"""Evaluate registered source-edge coverage on the geometric height of the exported STEP."""
import json
from pathlib import Path
import numpy as np
from scipy.ndimage import gaussian_filter,distance_transform_edt,map_coordinates
from PIL import Image,ImageDraw,ImageFont
src=Image.open('source.png').convert('RGB')
I=np.asarray(src.convert('L'),dtype=float)
H,W=I.shape
new=np.asarray(json.loads(Path('step-height.json').read_text()))
old=json.loads(Path('../deep/maps.json').read_text())['left']
v=np.asarray(old['height']); rr,cc=np.meshgrid(np.linspace(0,v.shape[1]-1,H)[::-1],np.linspace(0,v.shape[0]-1,W),indexing='ij')
old=map_coordinates(v,[cc,rr],order=3)
def grad(a,blur=.90):return np.hypot(*np.gradient(gaussian_filter(a,blur)))
def marks(e,m,q=.87):
 return ((e>=np.quantile(e[m],q)) & m)
mask=np.zeros(I.shape,bool);mask[12:-12,14:-14]=True
face=np.zeros(I.shape,bool);face[27:158,337:505]=True # evaluation only; not used in field generation
stats={}
for k,m in [('whole_panel',mask),('face_detail',face)]:
 em=marks(grad(I),m); D=distance_transform_edt(~em)
 stats[k]={}
 for label,z in [('previous_poles_proxy',old),('reopened_step',new)]:
  gm=marks(grad(z),m); dg=distance_transform_edt(~gm)
  stats[k][label]={str(t):{'recall':round(float((dg[em]<=t).mean()),4),'precision':round(float((D[gm]<=t).mean()),4)} for t in (2,3,4)}
data=json.loads(Path('source-provenance.json').read_text());data['edge_registration_proxy']=stats
data['edge_metric_note']='Top 13% of smoothed gradients per region, tolerance in source pixels; checks image-feature positions only, not semantic or physical depth truth. Previous uses curve control field sampled as a proxy, not reopened prior STEP.'
Path('image-registration.json').write_text(json.dumps(data,indent=2)+'\n')
print(json.dumps(stats,indent=2),flush=True)
fy,fx=np.gradient(new,63.6/187,63.6/187)
normal=np.stack([-fx,fy,np.ones_like(fx)],-1);normal/=np.linalg.norm(normal,axis=-1,keepdims=True)
l=np.array([-.53,.62,.578]);shade=np.uint8(np.clip(.25+.73*(normal@l),.12,1)**.8*255)
im=Image.fromarray(shade).convert('RGB')
srce=marks(grad(I),mask); ext=marks(grad(new),mask)
canvas=np.array(im);canvas[srce]=np.array([231,74,64]);canvas[ext]=np.array([31,160,193]);canvas[srce&ext]=np.array([250,235,154])
board=Image.new('RGB',(1180,800),'#f8f7f4')
f=ImageFont.truetype('/System/Library/Fonts/Supplemental/Arial.ttf',18);d=ImageDraw.Draw(board)
for i,(label,p) in enumerate([('A / Approved source, unwarped crop',src),('B / Reopened STEP height rendered with a grazing light',im),('C / Contour overlay: red source, blue CAD, yellow overlap',Image.fromarray(canvas))]):
 y=44+i*250;d.text((25,y-27),label,font=f,fill='#233130')
 board.paste(p.resize((797,222),Image.Resampling.LANCZOS),(25,y))
 board.paste(p.crop((328,25,513,155)).resize((280,197),Image.Resampling.LANCZOS),(853,y+10))
board.save('exact-overlay.jpg',quality=94,optimize=True)
