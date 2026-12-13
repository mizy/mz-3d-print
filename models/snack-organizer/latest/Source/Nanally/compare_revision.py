from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
concept=Image.open('concept.png').convert('RGB')
before=Image.open('../actual_side.png').convert('RGB')
after=Image.open('actual_side.png').convert('RGB')
d=Image.new('RGB',(1170,990),'#f7f6f2');g=ImageDraw.Draw(d)
font=ImageFont.truetype('/System/Library/Fonts/Supplemental/Arial.ttf',25)
sm=ImageFont.truetype('/System/Library/Fonts/Supplemental/Arial.ttf',19)
g.text((32,17),'NANALLY / RELIEF STUDY',font=font,fill='#242921')
g.text((32,54),'Same view, scale and lighting for both STEP renders',font=sm,fill='#414c49')
def cad(im):
 # Preserve view location and scale for the two CADs.
 k=im.width/256
 bx=(im.width-250*k)/2;by=(im.height-70*k)/2
 return im.crop((round(bx),round(by),round(bx+250*k),round(by+70*k)))
for top,img,title in [(107,concept.crop((62,655,732,842)),'A  /  Approved concept'),
                      (403,cad(before),'B  /  Previous STEP, 0.8 mm relief limit'),
                      (699,cad(after),'C  /  Revised STEP, sculpted cheek, nose bridge and hair')]:
 g.text((32,top-28),title,font=sm,fill='#222b29')
 d.paste(img.resize((920,258),Image.Resampling.LANCZOS),(32,top))
 # 1.5x face detail, still tied to the corresponding view.
 crop=img.crop(tuple(round(q) for q in (img.width*.45,img.height*.08,img.width*.78,img.height*.84)))
 d.paste(crop.resize((169,169),Image.Resampling.LANCZOS),(968,top+44))
d.save('revision.jpg',quality=94,optimize=True)
