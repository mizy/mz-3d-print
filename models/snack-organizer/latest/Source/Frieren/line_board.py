"""@entry Same-scale rendered comparison, plus the selected registered source strokes."""
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont,ImageOps
import sys
p=Path(sys.argv[1]);q=Path(sys.argv[2])
bg='#f6f2e9'; fg='#273432'
o=Image.new('RGB',(1600,1015),bg);g=ImageDraw.Draw(o)
def f(n):return ImageFont.truetype('/System/Library/Fonts/Hiragino Sans GB.ttc',n)
def txt(x,y,s,n=22):g.text((x,y),s,font=f(n),fill=fg)
txt(25,13,'芙莉莲｜叠加原稿线条后的浮雕',32)
txt(25,66,'叠线前 · 闭合轮廓定高')
txt(820,66,'叠线后 · 同尺寸窗口')
box=(455,20,923,235)
def closeup(im):
 # Same isotropic fit that places the source outline within the real wall.
 xa,xb=45.50+(box[0]-338)*.22,45.50+(box[2]-338)*.22
 za,zb=4+(263-box[3])*.22,4+(263-box[1])*.22
 size=(750,345)
 return im.crop((round((im.width-1)*xa/250),round((im.height-1)*(70-zb)/70),round((im.width-1)*xb/250),round((im.height-1)*(70-za)/70))).resize(size,Image.Resampling.LANCZOS)
for i,x in enumerate([25,820]):
 o.paste(closeup(Image.open(q/f'left-actual-{i}.jpg')),(x,105))
txt(25,473,'选用的旧线稿 · 单线注册')
s=Image.open(p/'selected_source_strokes.png').crop(box).convert('L')
s=ImageOps.colorize(s,'#f6f2e9','#2f5c58').resize((750,345),Image.Resampling.LANCZOS)
o.paste(s,(25,511))
txt(820,473,'眼睑与嘴角 · 局部放大')
b=closeup(Image.open(q/'left-actual-1.jpg'))
o.paste(b.crop((420,115,575,222)).resize((600,345),Image.Resampling.LANCZOS),(880,511))
txt(25,891,'从确认稿提取的线稿中挑选主要笔画。只在实体上加浅槽，保留发束、脸颊和花瓣的分区高度。',19)
txt(25,929,'线条半高宽约 0.53–0.67 mm，新增深度约 0.065–0.11 mm。未做实际打印。',18)
o=o.crop((0,0,1600,975));o.save(p/'Frieren_Source_Line_Comparison.jpg',quality=94,optimize=True,subsampling=0)
