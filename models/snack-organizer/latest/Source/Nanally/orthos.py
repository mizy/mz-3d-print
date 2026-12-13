import json
from PIL import Image
lo,hi,*_=json.load(open('geometry.json'))['bounds_xyz_mm']
for name,s in [('front',106),('right',256),('top',256)]:
 a=Image.open('actual_'+name+'.png').convert('RGB')
 k=a.width/s;x=a.width/2;y=a.height/2
 box={'front':(x+lo*k,y-35*k,x+hi*k,y+35*k),
      'right':(x-125*k,y-35*k,x+125*k,y+35*k),
      'top':(x-125*k,y-hi*k,x+125*k,y-lo*k)}[name]
 a.crop(tuple(round(v) for v in box)).save('ortho_'+name+'.jpg',quality=93,optimize=True)
