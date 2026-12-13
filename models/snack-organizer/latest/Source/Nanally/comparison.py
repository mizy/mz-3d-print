"""Same physical front/long-side scale across approved concept and STEP renders."""
from PIL import Image,ImageDraw,ImageFont
im=Image.open('concept.png').convert('RGB')
ref={'side':(62,655,732,842),'front':(775,655,1023,842),'right':(1066,654,1710,841)}
font=ImageFont.truetype('/System/Library/Fonts/Supplemental/Arial.ttf',22)
font_sm=ImageFont.truetype('/System/Library/Fonts/Supplemental/Arial.ttf',16)
out=Image.new('RGB',(1468,520),(246,245,242));d=ImageDraw.Draw(out)
d.text((22,16),'NANALLY / CONCEPT AND STEP',font=font,fill=(42,45,46))
d.text((22,50),'Same 2.1 px/mm scale  |  orthographic exterior faces',font=font_sm,fill=(64,72,72))
for name,label,x,width,cam in [('side','PORTRAIT SIDE',22,250,256),('front','FRONT',659,100,106),('right','VENTED SIDE',921,250,256)]:
 d.text((x,80),label,font=font_sm,fill=(51,55,57)); px=round(2.1*width); h=147
 q=im.crop(ref[name]).resize((px,h),Image.Resampling.LANCZOS)
 p=Image.open('actual_'+name+'.png').convert('RGB');k=p.width/cam
 w=width*k; cy=p.height/2;cx=p.width/2
 p=p.crop((round(cx-w/2),round(cy-35*k),round(cx+w/2),round(cy+35*k))).resize((px,h),Image.Resampling.LANCZOS)
 out.paste(q,(x,105));d.text((x,256),'Approved concept',font=font_sm,fill=(51,55,57))
 out.paste(p,(x,288));d.text((x,443),'Reopened STEP',font=font_sm,fill=(51,55,57))
d.text((22,485),'Reverse artwork added after approval: antique street and tiger-glasses emblem.',font=font_sm,fill=(64,72,72))
out.save('comparison.jpg',quality=93,optimize=True)
Image.open('actual_perspective.png').convert('RGB').save('perspective.jpg',quality=93,optimize=True)
