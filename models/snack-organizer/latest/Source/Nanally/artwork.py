"""Registered closed-region bas-relief, coordinates in the approved orthographic crop."""
from PIL import Image,ImageDraw
from scipy.ndimage import gaussian_filter,distance_transform_edt,map_coordinates
import json,numpy as np
from pathlib import Path
W,H=675,189
X,Y=np.meshgrid(np.arange(W),np.arange(H))
def layer():
 return np.zeros((H,W),np.float32)
def smooth(pts,closed=True):
 p=np.array(pts,dtype=float); out=[]
 for i in range(len(p) if closed else len(p)-1):
  a,b,c,d=[p[(i+j)%len(p) if closed else min(len(p)-1,max(i+j,0))] for j in (-1,0,1,2)]
  for t in np.linspace(0,1,9,endpoint=False):
   out.append(tuple(.5*((2*b)+(-a+c)*t+(2*a-5*b+4*c-d)*t*t+(-a+3*b-3*c+d)*t*t*t)))
 if not closed: out.append(tuple(p[-1]))
 return out
def mask(points,curve=True):
 im=Image.new('L',(W,H));ImageDraw.Draw(im).polygon(smooth(points) if curve else points,fill=255)
 return np.asarray(im)>0
def dome(m,r=5):
 dist=distance_transform_edt(m)
 return np.sin(np.pi/2*np.clip(dist/r,0,1))
def fill(im,points,h,r=5,curve=True):
 return np.maximum(im,h*dome(mask(points,curve),r))
def stroke(im,points,width,h,curve=True,closed=False,add=False):
 p=smooth(points,closed) if curve else points
 q=Image.new('L',(W,H));d=ImageDraw.Draw(q);w=round(width)
 d.line(p+[p[0]] if closed else p,fill=255,width=w,joint='curve')
 for x,y in ([p[0],p[-1]] if not closed else []):d.ellipse((x-w/2,y-w/2,x+w/2,y+w/2),fill=255)
 s=gaussian_filter(np.asarray(q,dtype=float)/255,0.95)*h
 return im+s if add else np.maximum(im,s)
def oval(im,x,y,r,s,h):
 v=np.sqrt(((X-x)/r)**2+((Y-y)/s)**2)
 return np.maximum(im,np.sqrt(np.clip(1-v**2,0,1))*h)
def shop(im,a,b,floor=162,direction=1):
 center=(a+b)/2; roof=31
 path=[(a,floor),(a,91),(center,roof),(b,91),(b,floor)]
 im=fill(im,path,.21,5,False)
 for points,w,h in [(path,5,.30), ([(a-7,95),(center,roof-6),(b+7,95)],6,.42),
  ([(a-5,95),(b+5,95)],4,.36), ([(a-5,floor),(b+5,floor)],5,.35)]:
  im=stroke(im,points,w,h,False)
 for u in (a+11,b-27):
  im=stroke(im,[(u,145),(u,110),(u+16,110),(u+16,145),(u,145)],3.5,.35,False)
  im=stroke(im,[(u+8,112),(u+8,144)],3.2,.32,False)
  im=stroke(im,[(u+1,126),(u+15,126)],3.2,.32,False)
 return im
def left():
 img=np.array(Image.open("concept.png").convert("L").crop((60,652,735,841)),dtype=np.float32)
 im=layer()
 # Keep original flanking shop shapes in their registered pixel positions.
 for pts in [[(52,32),(162,80),(162,151),(52,151)],[(536,73),(636,30),(650,46),(650,155),(536,155)]]:
  m=mask(pts,False)
  struct=np.clip((gaussian_filter(img,1.15)-gaussian_filter(img,6.2))/23,-.25,1)
  im=np.maximum(im,(.24+.17*struct)*dome(m,3))
 strokes=[[(58,33),(175,82)],[(52,67),(159,89)],[(54,150),(131,150)],[(525,75),(637,30)],[(536,77),(650,77)],[(536,163),(612,163)],[(608,151),(650,151)]]
 for p in strokes:im=stroke(im,p,5,.40,False)
 # Silhouette and broad hair mass. Source landmarks, not the rendered brightness,
 # decide where facial planes and closed hair regions lie.
 hair=[(76,176),(94,158),(124,151),(151,125),(195,102),(195,71),(218,52),(203,80),(219,88),(244,81),(234,71),(263,73),(283,59),(270,46),(271,5),(304,9),(328,18),(361,9),(384,15),(418,30),(443,41),(492,34),(488,64),(477,82),(493,100),(508,108),(488,122),(510,126),(500,138),(535,145),(553,162),(560,178),(487,179),(408,178),(342,180),(275,179),(224,181),(180,180),(125,179)]
 m=mask(hair); region=dome(m,10)
 form=.48*region
 detail=(gaussian_filter(img,1.1)-gaussian_filter(img,7.7))/33
 form+=.24*np.clip(detail,-.42,1)*region
 im=np.maximum(im,form)
 locks=[([(100,171),(161,140),(240,95),(312,28),(297,78),(253,117),(203,143),(158,176)],1.14), ([(158,173),(207,137),(266,106),(310,45),(312,75),(280,130),(269,165),(231,174)],1.37),
 ([(216,177),(250,135),(284,111),(277,158),(299,172),(265,177)],1.03), ([(270,171),(295,153),(320,160),(348,177)],1.24),
 ([(485,178),(518,156),(501,137),(524,145),(548,169),(540,178)],1.05)]
 for pos,(p,h) in enumerate(locks):
  mlock=mask(p); d=distance_transform_edt(mlock)
  # Taper both sides of each raised lock; do not leave one common flat plateau.
  lock=(.36+.88*np.sin(np.pi/2*np.clip(d/(13+2*(pos%2)),0,1)))*dome(mlock,6)
  im=np.maximum(im,lock*h)
  ridge=(gaussian_filter(img,.90)-gaussian_filter(img,5))/34
  im += .20*np.clip(ridge,-.45,.45)*dome(mlock,5)
 face=[(350,103),(374,68),(403,51),(435,66),(444,92),(461,112),(465,128),(454,146),(430,166),(405,169),(375,157),(344,132)]
 mface=mask(face); k=dome(mface,11)
 # Closed facial envelope, with wide cheeks and a bridge/nose volume. All heights
 # are normal-to-wall geometry in mm, not colors. Recess each eye socket a little.
 def g(x,y,sx,sy):return np.exp(-.5*((X-x)/sx)**2-.5*((Y-y)/sy)**2)
 fv=.65+.54*g(403,122,27,19)+.49*g(449,119,9,12)+.80*g(447,124,6.2,5.2)
 fv+=.28*g(420,152,18,10)-.34*g(404,91,13,8)-.20*g(457,111,9,8)-.13*g(437,137,11,4)
 im=np.maximum(im,k*fv)
 # Lower eyelid and iris stay below the frame while their own curvature casts a shadow.
 im+=k*(.15*g(403,91,7,6)+.13*g(456,115,5,5))
 # Hair in front of forehead and outer cheek.
 for p in [[(326,49),(360,25),(405,28),(440,56),(462,87),(442,94),(426,74),(404,65),(380,59),(373,82),(352,109),(364,123),(384,130),(363,139),(340,127),(325,103)],
 [(315,66),(323,87),(320,120),(337,145),(361,157),(344,160),(320,145),(306,116)],
 [(449,75),(472,67),(484,92),(511,108),(494,115),(473,101)]]:
  band=mask(p); d=distance_transform_edt(band)
  u=1.32*dome(band,7)+.40*np.sin(np.pi/2*np.clip(d/20,0,1))*dome(band,8)
  im=np.maximum(im,u)
 for p in [[(274,8),(275,42),(287,65),(301,34),(325,22)],[(450,49),(492,34),(487,60),(473,77)]]:
  im=stroke(im,p,5.0,1.25,True)
 im=oval(im,354,26,31,12,1.50)
 # This small emblem is incised in its own relief, not in the wall.
 for x in (345,360):
  im=stroke(im,[(x-6,26),(x,21),(x+6,24),(x,29)],3,-.16,True,True,True)
 # Equal-width eyeglass and expression strokes over the deliberately smooth face.
 for p in [[(376,52),(400,39)],[(374,46),(397,56)]]:
  im=stroke(im,p,4.9,1.82,False)
 for p in [[(377,84),(391,76),(414,83),(434,99),(428,111),(407,109),(386,101)],[(445,108),(454,103),(466,110),(475,122),(470,132),(459,130),(449,121)]]:
  im=stroke(im,p,4.3,.39,True,True,True)
 im=stroke(im,[(434,101),(441,101),(448,107)],4.1,.28,True,False,True)
 for p in [[(388,87),(399,82),(414,91)],[(448,112),(456,108),(464,114)],[(425,132),(436,137),(446,138)]]:
  im=stroke(im,p,3.7,-.31,True,False,True)
 for xx,yy in [(404,91),(456,115)]: im=stroke(im,[(xx,yy-4),(xx+1,yy+5)],4,-.32,True,False,True)
 # The candy stick remains attached to the face and is a surface mark only.
 im=stroke(im,[(441,138),(474,157),(482,160)],4.2,1.31,False)
 return im
def right():
 im=shop(layer(),155,289,158)
 im=shop(im,400,542,158)
 # Raised tiger-ear spectacles badge, centered on solid wall between vent fields.
 im=fill(im,[(276,97),(276,50),(307,61),(337,54),(371,60),(400,49),(399,90),(394,116),(372,136),(337,142),(300,132),(281,116)],.52,11)
 for x in (317,359):
  pts=[(x-16,98),(x-11,87),(x,84),(x+12,89),(x+16,99),(x+9,110),(x-7,111),(x-15,105)]
  im=stroke(im,pts,4.3,.23,True,True,True)
 im=stroke(im,[(333,99),(338,94),(343,99)],4,.21,True,False,True)
 for p in [[(329,120),(336,124),(341,119),(346,123),(352,119)],[(288,69),(297,75)],[(376,72),(387,65)]]:
  im=stroke(im,p,4,-.18,True,False,True)
 im=stroke(im,[(152,165),(291,165),(334,162),(392,165),(544,165)],5,.39,True)
 return im
def front():
 im=oval(layer(),337,119,26,18,.66)
 for x,y,r,s in [(305,99,8,10),(325,89,8,11),(347,89,8,11),(367,100,8,10)]:im=oval(im,x,y,r,s,.63)
 return im
def save(im,nx,ny,name):
 im=gaussian_filter(np.clip(im,0,2.20 if name=='left' else .78),.79)
 edge=np.minimum.reduce([X,W-1-X,Y,H-1-Y])
 im*=np.clip((edge-8)/13,0,1)
 def knots(n):
  count=n-2; k=np.linspace(0,1,count).tolist();m=[4]+[1]*(count-2)+[4]
  e=np.repeat(k,m); return k,m,[np.mean(e[i+1:i+4]) for i in range(n)]
 u,um,gu=knots(nx);v,vm,gv=knots(ny)
 rr,cc=np.meshgrid((1-np.array(gv))*(H-1),np.array(gu)*(W-1))
 out=map_coordinates(im,[rr,cc],order=1)
 Image.fromarray(np.uint8(np.clip(im*315,0,255))).save(name+'-height.png')
 return dict(height=np.round(out,4).tolist(),uKnots=u,uMult=um,uGreville=gu,vKnots=v,vMult=vm,vGreville=gv)
if __name__=='__main__':
 p={k:save(f(),nx,ny,k) for k,f,nx,ny in [('left',left,343,95),('right',right,229,65),('front',front,130,44)]}
 Path('maps.json').write_text(json.dumps(p,separators=(',',':')))
