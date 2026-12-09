"""Same-scale close-up from the design and tessellated STEP."""
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
import numpy as np,json
p=Path(__file__).parent
fg='#233634'
out=Image.new('RGB',(1550,643),'#f6f2ea')
dr=ImageDraw.Draw(out)
def label(x,y,s,n=22):
 dr.text((x,y),s,font=ImageFont.truetype('/System/Library/Fonts/Hiragino Sans GB.ttc',n),fill=fg)
def crop(im,roi):
 x,y,x1,y1=roi
 xa,xb=45.50+(x-338)*.22,45.50+(x1-338)*.22
 za,zb=4+(263-y1)*.22,4+(263-y)*.22
 return im.crop((round(xa*im.width/250),round((70-zb)*im.height/70),round(xb*im.width/250),round((70-za)*im.height/70)))
label(20,16,'花田芙莉莲｜确认稿、旧版与重塑后的 STEP',32)
roi=(442,10,933,263)
close=(662,68,836,182)
for i,(name,path) in enumerate([('确认设计 · 未拉伸','leftref.png'),('旧版 · 平面叠线','left-actual-0.jpg'),('新版 · 闭合轮廓与圆润曲面','left-actual-1.jpg')]):
 x=20+i*510; label(x,67,name)
 im=Image.open(p/path)
 for y,box,w,h in [(107,roi,490,252),(384,close,330,216)]:
  img=im.crop(box) if i==0 else crop(im,box)
  out.paste(img.resize((w,h),Image.Resampling.LANCZOS),(x+((490-w)//2),y))
label(20,613,'三栏采用同一取景窗口；深度为浮雕重建值，不是原设计图的实测深度。',17)
out.save(p/'Frieren_Sculpt_Comparison.jpg',quality=95,subsampling=0,optimize=True)
