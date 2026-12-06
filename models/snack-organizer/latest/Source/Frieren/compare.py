"""@entry Assemble measured CAD view sheet and concept/actual comparison."""
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont,ImageOps
import sys
p=Path(sys.argv[1]); ref=Image.open(sys.argv[2]).convert('RGB')
def font(n):return ImageFont.truetype('/System/Library/Fonts/Hiragino Sans GB.ttc',n)
bg='#f5f2eb'; fg='#303936'
def new(size):return Image.new('RGB',size,bg)
def txt(out,x,y,s,n=22):ImageDraw.Draw(out).text((x,y),s,font=font(n),fill=fg)
def paste(dst,img,x,y,w,h,contain=True):
 img=ImageOps.contain(img,(w,h),Image.Resampling.LANCZOS) if contain else img.resize((w,h),Image.Resampling.LANCZOS)
 dst.paste(img,(x+(w-img.width)//2,y+(h-img.height)//2))
def actual(which):return Image.open(p/f'actual_{which}.png').convert('RGB')
out=new((1544,1135));txt(out,22,14,'花田里的芙莉莲｜确认稿与实模',31)
txt(out,22,65,'确认设计图',23);txt(out,786,65,'STEP 几何渲染',23)
paste(out,ref.crop((315,0,1530,510)),20,108,738,363)
paste(out,actual('perspective'),786,108,738,363)
txt(out,22,502,'同视向：左侧正投影',22);txt(out,786,502,'同视向：左侧正投影',22)
paste(out,ref.crop((26,517,1408,790)),20,543,738,240)
paste(out,actual('side'),786,543,738,240)
txt(out,22,814,'人物局部：发束、尖耳和眼睛',22);txt(out,786,814,'实际浮雕：眼口按参考图加深',22)
paste(out,ref.crop((630,529,934,727)),20,853,738,237)
paste(out,actual('side').crop((652,88,945,346)),786,853,738,237)
txt(out,22,1101,'设计图用于外观对照；实模图来自模型几何，材质与美术图不同。',17)
out.save(p/'Frieren_Design_vs_STEP.jpg',quality=93,optimize=True,subsampling=0)
# Strict orthographic views on one common 4.3 px/mm scale.
out=new((1198,1050));txt(out,22,13,'芙莉莲零食篮｜导出几何的正投影（mm）',29)
txt(out,22,66,'左视 −X｜250 × 70',21)
paste(out,actual('side'),20,103,1101,328)
txt(out,22,452,'前视 −Y｜100 × 70｜取物口 49 × 24',21)
paste(out,actual('front'),20,490,456,337)
txt(out,22,854,'俯视 +Z｜250 × 100',21)
# Move the top view beside front using shared physical scale instead of shrinking it.
# Final canvas reserves independent full-width row for floor outline.
ext=new((1198,1375));ext.paste(out.crop((0,0,1198,900)),(0,0))
paste(ext,actual('top'),20,900,1101,469)
ext.save(p/'Frieren_STEP_Views.jpg',quality=92,optimize=True)
