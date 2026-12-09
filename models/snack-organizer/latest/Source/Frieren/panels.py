"""@entry Exact-panel comparison using orthographic projection of the CAD tessellation."""
from pathlib import Path
import sys,json
import numpy as np
from PIL import Image,ImageFont,ImageDraw,ImageOps
from scipy.ndimage import gaussian_filter
p=Path(sys.argv[1]); latest=Path(sys.argv[2])
sys.path.insert(0,str(latest/'Source'))
from subprocess import run
def draw_height(mesh,spec):
 v,t=mesh
 x,y,z=v[:,list(spec['axes'])].T; w,h=spec['size']; u0,u1=spec['u']; v0,v1=spec['v']
 pts=np.stack([(x-u0)*(w-1)/(u1-u0),(v1-y)*(h-1)/(v1-v0),z*spec['sign']],axis=-1).astype('<f8')
 header=np.array([w,h,len(pts),len(t)],dtype='<i4')
 r=run([str(Path(__file__).with_name('raster'))],input=header.tobytes()+pts.tobytes()+np.asarray(t,dtype='<i4').tobytes(),capture_output=True,check=True)
 return np.frombuffer(r.stdout,dtype='<f8').reshape(h,w)
old=Path(sys.argv[3])
def load(f):
 v,t=json.loads(f.read_text());return np.array(v,dtype=float),t
meshes=[load(old/'actual_mesh.json'),load(p/'review_mesh.json')]
specs={
'front':((0,2,1),(-50,50),-1,-.8,100),
'left':((1,2,0),(0,250),-1,49.2,250),
'right':((1,2,0),(0,250),1,49.2,250)}
Wpx=710; panelh=211
def project(mesh,k):
 ax,lim,sg,baseline,span=specs[k]
 size=round(span*8.8)+1,617
 z=draw_height(mesh,dict(axes=ax,sign=sg,u=lim,v=(0,70),size=size))
 if k=='left':z=z[:,::-1].copy()
 background=~np.isfinite(z)
 if k=='front':background|=z<-18
 depth=np.where(background,0,np.clip(z-baseline,0,1.34))
 # Don't shade the sole margin as if it were decoration.
 depth[-26:,:]=0
 ds=gaussian_filter(depth,.72)
 gy,gx=np.gradient(ds,70/(size[1]-1),span/(size[0]-1))
 L=(.62*gx+.76*gy+.49)/np.sqrt(1+gx*gx+gy*gy)
 ao=np.clip((gaussian_filter(ds,5.5)-ds)*.43,0,.24)
 color=(.78+.59*L-ao)[:,:,None]*np.array([217,205,175])
 color[background]=[236,231,220]
 q=Image.fromarray(np.clip(color,0,255).astype('uint8'))
 return q,depth
def font(s):return ImageFont.truetype('/System/Library/Fonts/Hiragino Sans GB.ttc',s)
bg='#f6f2e9'; fg='#2c3634'
def text(im,pos,s,sz=22):ImageDraw.Draw(im).text(pos,s,font=font(sz),fill=fg)
def put(im,x,y,q,span):
 width=round(2.72*span);height=round(2.72*70)
 pic=q.resize((width,height),Image.Resampling.LANCZOS)
 im.paste(pic,(x+(Wpx-width)//2,y))
out=Image.new('RGB',(2188,850),bg)
text(out,(20,14),'芙莉莲零食篮｜正面、左侧、右侧逐面对照',28)
for x,label in [(20,'参考纹样'),(744,'修改前 · 模型'),(1468,'修改后 · 模型')]:text(out,(x,59),label,20)
metrics={'note':'Binary coverage compared to old vector approximation; not ground truth and not a likeness score. Flower coverage on the front excludes the new mouth rim.'}
for n,(k,label) in enumerate([('front','正面 -Y｜两朵花、一朵花苞和草叶'),('left','左侧 -X｜人物、左端双花、手边主花'),('right','右侧 +X｜取自更早的右侧透视，拉正后作为暂定参考')]):
 y=89+n*244;span=specs[k][-1];text(out,(20,y),label,18)
 ref=Image.open(p/f'{k}ref.png').convert('RGB'); put(out,20,y+31,ref,span)
 z=[]
 for j,vm in enumerate(meshes):
  im,h=project(vm,k);put(out,744+724*j,y+31,im,span);z.append(h)
  im.save(p/f'{k}-actual-{j}.jpg',quality=95)
 mask=np.asarray(Image.open(p/f'{k}-mask.png').resize((z[0].shape[1],z[0].shape[0]),Image.Resampling.NEAREST))>127
 # Exclude the strip below ornament mounting level and side corners.
 mask[-30:,:]=False; mask[:,:56]=False;mask[:,-56:]=False
 if k=='front':mask[:238,:]=False
 scores=[]
 for h in z:
  a=(h>.10); a[-30:,:]=False;a[:,:56]=False;a[:,-56:]=False
  if k=='front':a[:238,:]=False
  scores.append(round(float((mask&a).sum()/max(1,(mask|a).sum())),4))
 if k=='front':
  zz=np.linspace(70,0,z[1].shape[0])[:,None]
  xx=np.linspace(-50,50,z[1].shape[1])[None,:]
  title_zone=(zz>=34.5)&(zz<=44.1)&(abs(xx)<=32.15)
  before=int((z[0][title_zone]>.15).sum());after=int((z[1][title_zone]>.15).sum())
  assert before==0,(before,after)
  assert after==0,(before,after)
  metrics['title_zone_samples_over_0_15mm']=[before,after]
 metrics[k]=dict(overlap_with_legacy_vector_mask_before_after=scores,source='approved' if k!='right' else 'prior_right_perspective_rectification_pending_confirmation')
text(out,(20,824),'各面的参考均按篮面范围排版。人物保持确认稿原比例，近景另作同尺度对照。',15)
out.save(p/'Frieren_Three_Faces_Compare.jpg',quality=92,optimize=True,subsampling=0)
(p/'alignment.json').write_text(json.dumps(metrics,indent=2)+'\n')
# Current fundamentals: all views use a shared 3.9 px/mm scale.
engineering=Image.new('RGB',(1080,1130),bg)
text(engineering,(22,13),'芙莉莲零食篮｜几何正投影（mm）',28)
pdraw=ImageDraw.Draw(engineering)
def ep(key,x,y,span,heading):
 text(engineering,(x,y),heading,19)
 im=Image.open(p/f'{key}-actual-1.jpg'); w=round(span*3.9);h=273
 engineering.paste(im.resize((w,h),Image.Resampling.LANCZOS),(x,y+29))
 lo=y+29+h+9;pdraw.line((x,lo,x+w,lo),fill=fg,width=1)
 pdraw.line((x,lo-5,x,lo+5),fill=fg,width=1);pdraw.line((x+w,lo-5,x+w,lo+5),fill=fg,width=1)
 text(engineering,(x+w//2-17,lo+2),str(span),15)
ep('left',26,59,250,'左视 -X｜角色在左侧长壁')
ep('front',26,410,100,'正视 -Y｜取物豁口 49 × 24')
zz=draw_height(meshes[-1],dict(axes=(1,0,2),sign=1,u=(0,250),v=(-50,50),size=(976,391)))
inside=np.isfinite(zz); shade=np.zeros(zz.shape)+.92
shade[inside]=.56+.0045*np.clip(zz[inside],0,70)
rub=(shade[:,:,None]*[236,227,203]).clip(0,255).astype('uint8')
top=Image.fromarray(rub).resize((975,390),Image.Resampling.LANCZOS)
text(engineering,(26,711),'俯视 +Z｜250 × 100，短边开口',19);engineering.paste(top,(26,741))
engineering.save(p/'Frieren_STEP_Views.jpg',quality=93,optimize=True)
