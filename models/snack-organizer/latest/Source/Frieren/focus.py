"""@entry Show the portrait by identical x/z scale and a detailed title view."""
from pathlib import Path
import sys
import numpy as np
from PIL import Image,ImageDraw,ImageFont,ImageOps
p=Path(sys.argv[1]); bg='#f6f1e7';ink='#252e2d'
def f(s):return ImageFont.truetype('/System/Library/Fonts/Hiragino Sans GB.ttc',s)
def text(o,pos,s,size):ImageDraw.Draw(o).text(pos,s,font=f(size),fill=ink)
o=Image.new('RGB',(1590,1120),bg)
text(o,(28,16),'芙莉莲零食篮｜脸部近景与去字后的正面',31)
text(o,(28,75),'确认稿局部 · 原图比例',23);text(o,(807,75),'新版模型 · 同尺寸窗口',23)
# This window lies in the exact constant .220 mm/pixel registration interval.
l=Image.open(p/'leftref.png').crop((419,8,928,266)); aspect=l.width/l.height
o.paste(l.resize((715,round(715/aspect)),Image.Resampling.LANCZOS),(28,113))
im=Image.open(p/'left-actual-1.jpg')
xa,xb=45.50+(419-338)*.22,45.50+(928-338)*.22
za,zb=4+(263-266)*.22,4+(263-8)*.22
s=im.crop((round((im.width-1)*xa/250),round((im.height-1)*(70-zb)/70),
           round((im.width-1)*xb/250),round((im.height-1)*(70-za)/70)))
o.paste(s.resize((715,round(715/aspect)),Image.Resampling.LANCZOS),(807,113))
text(o,(28,510),'正面模型 · 保留花草，去掉文字',23)
front=Image.open(p/'front-actual-1.jpg').convert('RGB')
ar=np.array(front)
t=np.linspace(0,1,401);a=24.5;b=a*.46
xa=3*(1-t)**2*t*(b*.95)+3*(1-t)*t*t*a*.70+t**3*a
za=(1-t)**3*46+3*(1-t)**2*t*46+3*(1-t)*t*t*70+t**3*70
cut=np.linspace(70,0,front.height)[:,None]>np.interp(abs(np.linspace(-50,50,front.width)),xa,za,right=70)[None,:]
ar[cut]=[200,194,182]
front=Image.fromarray(ar).resize((763,534),Image.Resampling.LANCZOS)
o.paste(front,(413,548))
o.save(p/'Frieren_Face_Comparison.jpg',quality=93,optimize=True,subsampling=0)
