from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw,ImageFont,ImageOps
import sys
p=Path(sys.argv[1])
bg='#f6f2e9';fg='#2c3634';Wpx=710
def font(s):return ImageFont.truetype('/System/Library/Fonts/Hiragino Sans GB.ttc',s)
def text(im,pos,s,sz=22):ImageDraw.Draw(im).text(pos,s,font=font(sz),fill=fg)
def put(im,x,y,q,span):
 width=round(2.72*span);height=round(2.72*70)
 im.paste(q.resize((width,height),Image.Resampling.LANCZOS),(x+(Wpx-width)//2,y))
def mouth(im):
 # same cubic used by the analytic shell for the near face. Objects visible behind
 # the opening are intentionally dimmed, so the viewer can distinguish the front wall.
 a=24.5;b=a*.46
 t=np.linspace(0,1,401)
 x=(1-t)**3*0+3*(1-t)**2*t*(b*.95)+3*(1-t)*t*t*a*.70+t**3*a
 z=(1-t)**3*46+3*(1-t)**2*t*46+3*(1-t)*t*t*70+t**3*70
 xx=np.linspace(-50,50,im.width); zz=np.linspace(70,0,im.height)
 curve=np.interp(abs(xx),x,z,right=70.)
 m=zz[:,None]>curve[None,:]
 ar=np.array(im.convert('RGB')); ar[m]=[200,194,182]
 return Image.fromarray(ar)
out=Image.new('RGB',(2188,850),bg); text(out,(20,14),'芙莉莲零食篮｜正面、左侧、右侧逐面对照',28)
for x,label in [(20,'参考纹样'),(744,'修改前 · 模型'),(1468,'修改后 · 模型')]:text(out,(x,59),label,20)
for n,(k,label,span) in enumerate([('front','正面 -Y｜去掉文字，花草保留',100),('left','左侧 -X｜人物源图等比重排，发束与眼口修清',250),('right','右侧 +X｜较早花田稿的右侧透视拉正，暂定参考',250)]):
 y=89+n*244;text(out,(20,y),label,18)
 put(out,20,y+31,Image.open(p/f'{k}ref.png').convert('RGB'),span)
 for j in (0,1):
  im=Image.open(p/f'{k}-actual-{j}.jpg').convert('RGB')
  if k=='front': im=mouth(im)
  put(out,744+724*j,y+31,im,span)
text(out,(20,824),'参考稿用于核对纹样；新版保留人物原比例，局部五官重建，正面去字。',15)
out.save(p/'Frieren_Three_Faces_Compare.jpg',quality=93,optimize=True,subsampling=0)
project=Image.open(p/'Frieren_STEP_Views.jpg').convert('RGB')
project.paste(mouth(Image.open(p/'front-actual-1.jpg')).resize((390,273),Image.Resampling.LANCZOS),(26,439))
project.save(p/'Frieren_STEP_Views.jpg',quality=93,optimize=True)
