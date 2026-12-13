from PIL import Image,ImageDraw,ImageFont
p=Image.new('RGB',(1350,460),(246,245,242))
d=ImageDraw.Draw(p); font=ImageFont.truetype('/System/Library/Fonts/Supplemental/Arial.ttf',18)
d.text((22,10),'Reopened STEP / exterior depth, 0 to 2.2 mm',fill='#313844',font=font)
for key,x,y,w in [('portrait',16,39,900),('paw',952,55,380),('vents',16,250,900)]:
 a=Image.open('depth_'+key+'.png').convert('RGBA')
 if key!='paw':a=a.resize((w,200),Image.Resampling.LANCZOS)
 else:a.thumbnail((w,200))
 p.paste(a,(x,y),a)
for i in range(260):
 v=round(255*(.14+.76*i/259)**(1/2.2))
 d.line((970+i,334,970+i,353),fill=(v,v,v))
for x,t in [(970,'0'),(1094,'1.1'),(1202,'2.2 mm')]:d.text((x,368),t,fill='#313844',font=font)
p.save('relief-depth.jpg',quality=94,optimize=True)
