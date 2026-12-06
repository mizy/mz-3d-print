"""@entry Render the source, closed height regions and geometry, without overlaid contours."""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
import numpy as np
import sys
p=Path(sys.argv[1])
bg='#f6f2ea';fg='#27312f';o=Image.new('RGB',(1700,1237),bg)
g=ImageDraw.Draw(o)
def f(n):return ImageFont.truetype('/System/Library/Fonts/Hiragino Sans GB.ttc',n)
def text(x,y,s,n=20):g.text((x,y),s,font=f(n),fill=fg)
text(22,14,'芙莉莲｜闭合轮廓逐块定高',31)
r=Image.open(p/'leftref.png').convert('RGB')
roi=(419,8,928,266); rw,rh=805,408
text(22,67,'确认稿 · 保持原比例',24);text(866,67,'模型 · 同尺寸窗口',24)
o.paste(r.crop(roi).resize((rw,rh),Image.Resampling.LANCZOS),(22,109))
im=Image.open(p/'left-actual-1.jpg')
xa,xb=45.50+(419-338)*.22,45.50+(928-338)*.22
za,zb=4+(263-266)*.22,4+(263-8)*.22
m=im.crop((round((im.width-1)*xa/250),round((im.height-1)*(70-zb)/70),
           round((im.width-1)*xb/250),round((im.height-1)*(70-za)/70)))
o.paste(m.resize((rw,rh),Image.Resampling.LANCZOS),(866,109))
text(22,547,'模型高度分区 · 未叠原图',23)
data=np.load(p/'left-face-final.npy')[8:266,419:928]
steps=[.0,.10,.25,.40,.55,.68,.80]
colors=np.array([[245,240,228],[223,220,199],[190,202,171],[153,190,169],[99,155,142],[53,110,104]],dtype='uint8')
mapidx=np.clip(np.digitize(data,steps)-1,0,len(colors)-1)
mask=Image.fromarray(colors[mapidx]);o.paste(mask.resize((rw,rh),Image.Resampling.NEAREST),(22,584))
for i,c in enumerate(colors):
 y=1006;x=22+i*132
 g.rectangle((x,y,x+24,y+23),fill=tuple(c))
 text(x+32,y-1,f'{steps[i]:.2f}–{steps[i+1]:.2f}',14)
text(814,1006,'mm',15)
text(866,547,'正面模型｜无标题',23)
front=Image.open(p/'front-actual-1.jpg')
ar=np.array(front);t=np.linspace(0,1,401);a=24.5;b=a*.46
xa=3*(1-t)**2*t*(b*.95)+3*(1-t)*t*t*a*.70+t**3*a
za=(1-t)**3*46+3*(1-t)**2*t*46+3*(1-t)*t*t*70+t**3*70
cut=np.linspace(70,0,front.height)[:,None]>np.interp(abs(np.linspace(-50,50,front.width)),xa,za,right=70)[None,:]
ar[cut]=[200,194,182]
o.paste(Image.fromarray(ar).resize((580,406),Image.Resampling.LANCZOS),(977,584))
text(22,1071,'底形、发束、脸颊、眼睑和花瓣均由独立闭合轮廓成型；眼窝与唇缝做浅凹。',20)
text(22,1106,'不同颜色只表示模型高度，不是打印分色；本图不使用原图的明暗作深度。',19)
o=o.crop((0,0,1700,1155)); o.save(p/'Frieren_Closed_Contours_Comparison.jpg',quality=93,optimize=True,subsampling=0)
