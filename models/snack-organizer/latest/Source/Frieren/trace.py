"""@entry Orthographic face reference reconstruction, individually registered."""
from pathlib import Path
import json,math,re
import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import distance_transform_edt, gaussian_filter as blur, map_coordinates
from scipy import fft
p=Path(__file__).parent

def rectify():
    # Prior flower-field sheet, not shown from this side in the final approved concept.
    im=Image.open(p/'right-original.png').convert('RGB'); W,H=1386,275
    dst=[(0,0),(W-1,0),(W-1,H-1),(0,H-1)]
    src=[(215,197),(660,83),(649,296),(207,475)]
    a=[]; b=[]
    for (x,y),(u,v) in zip(dst,src):
        a += [[x,y,1,0,0,0,-u*x,-u*y],[0,0,0,x,y,1,-v*x,-v*y]]; b += [u,v]
    im.transform((W,H),Image.Transform.PERSPECTIVE,np.linalg.solve(a,b),Image.Resampling.BICUBIC).save(p/'rightref.png')
rectify()

# Shapes use source pixels. An individual path is a closed silhouette; grouped
# paths are only for related shapes and do not relocate or mirror foliage.
front=[
'M29 266 C66 262 97 253 135 242 C190 224 212 239 259 244 C292 251 323 244 339 249 C374 257 398 262 430 266 L413 266 C369 266 341 254 324 254 C278 258 238 249 211 246 C168 237 151 242 123 250 C90 261 55 267 29 266 Z',
'M109 248 C105 211 85 167 47 142 C84 147 110 188 119 246 Z',
'M100 253 C85 229 66 202 39 188 C72 190 96 211 112 251 Z',
'M94 255 C82 241 65 226 47 215 C72 218 90 232 102 253 Z',
'M119 249 C124 221 133 196 154 185 C138 186 124 205 113 248 Z',
'M326 252 C335 217 357 157 398 148 C364 148 339 183 325 245 Z',
'M334 253 C346 231 376 207 400 201 C375 198 348 215 330 251 Z',
'M289 255 C304 241 317 235 321 219 C308 238 293 244 286 254 Z',
'M316 222 C313 213 319 202 326 199 C335 200 338 207 333 216 C328 225 322 228 316 222 Z',
'M240 244 C241 236 237 226 235 220 L239 219 C242 226 244 237 244 245 Z',
]
left=[
'M21 267 C65 263 96 238 142 232 C181 224 209 247 254 239 C311 229 337 217 376 225 C435 235 454 260 524 260 C655 254 768 254 889 257 C946 258 993 218 1053 226 C1090 229 1133 250 1177 245 C1219 242 1245 216 1289 222 C1323 223 1352 237 1371 246 C1332 237 1313 231 1284 233 C1247 233 1219 249 1175 251 C1134 253 1099 239 1056 236 C1010 234 960 258 907 264 C758 270 612 269 495 267 C444 267 418 241 370 235 C337 228 308 232 264 244 C219 256 179 229 147 237 C120 241 76 265 21 267 Z',
'M128 237 C116 197 98 146 51 125 C87 123 120 160 137 235 Z',
'M122 240 C105 211 74 177 43 171 C71 161 105 183 130 238 Z',
'M113 244 C90 218 69 213 42 241 C61 209 91 208 122 240 Z',
'M130 239 C131 224 139 213 146 207 C143 215 138 224 137 237 Z',
'M419 246 C401 217 368 184 338 179 C368 175 412 203 437 245 Z',
'M434 248 C420 202 404 151 368 132 C407 141 437 185 451 250 Z',
'M925 259 C934 235 946 184 929 136 C949 151 955 191 937 259 Z',
'M939 258 C950 214 967 121 1022 106 C977 109 956 144 946 190 C941 217 937 232 931 251 Z',
'M947 261 C978 220 1017 178 1060 166 C1020 160 975 189 939 256 Z',
'M959 261 C988 233 1046 204 1080 204 C1037 195 990 215 949 258 Z',
'M890 257 C900 245 908 233 912 221 L916 222 C911 234 902 249 897 257 Z',
'M912 221 C909 212 918 195 930 192 C939 194 939 207 931 218 C922 229 914 230 912 221 Z',
'M871 258 C876 234 867 210 861 190 L866 188 C875 212 886 238 880 258 Z',
'M229 241 C228 227 233 224 237 215 L241 218 C234 227 234 236 235 241 Z'
]
# Outer silhouette of the portrait, aligned to the official bottom-left broadside.
person='M474 253 C447 238 440 206 461 179 C448 156 456 129 482 107 C514 82 563 79 591 58 C622 35 653 9 688 16 C701 16 708 21 714 25 C749 8 796 28 815 49 C838 70 834 98 819 118 C809 132 806 139 810 145 C805 149 797 151 795 158 C787 171 783 181 772 179 C760 178 752 173 744 171 L738 182 C745 186 749 199 745 209 C755 213 761 224 765 235 C780 218 803 205 825 204 C840 204 860 206 858 212 C857 216 845 215 835 217 C865 217 852 224 836 227 C858 229 847 235 833 236 C852 238 838 245 825 245 C820 254 799 258 783 260 C683 260 557 262 474 253 Z'
flowers={
'front':[(228,208,[(229,191,8,9,-8),(244,204,8,7,0),(237,218,8,8,-38),(220,217,8,8,35),(214,203,9,7,14)],3.2),
(288,182,[(289,165,10,13,0),(307,175,12,9,-20),(300,194,11,11,-30),(277,194,11,12,33),(270,176,12,9,15)],3.8)],
'left':[(174,193,[(174,178,10,12,0),(192,186,13,10,-18),(188,205,11,10,22),(165,209,10,10,30),(157,192,11,10,13)],4.2),
(247,210,[(247,198,8,9,0),(261,204,11,8,-10),(255,218,9,9,15),(240,219,8,9,26),(232,206,10,8,10)],3.2),
(853,176,[(852,159,13,15,0),(881,158,14,10,-24),(875,182,15,12,-35),(838,183,16,10,10),(831,173,12,9,-27)],4.1)]
}
def pathpts(s):
 t=re.findall(r'[MCLZ]|[-+]?[0-9.]+',s); i=0;p=[]
 def pt():
  nonlocal i
  z=np.array(t[i:i+2],float);i+=2;return z
 while i<len(t):
  c=t[i];i+=1
  if c in 'ML':p.append(pt())
  elif c=='C':
   a=p[-1]; b,c,d=pt(),pt(),pt()
   for v in np.linspace(0,1,24)[1:]:p.append((1-v)**3*a+3*(1-v)**2*v*b+3*(1-v)*v*v*c+v**3*d)
  elif c=='Z':p.append(p[0])
 return list(map(tuple,p))
def mask(path,shape):
 a=Image.new('1',shape[::-1]); ImageDraw.Draw(a).polygon(pathpts(path), fill=1);return np.asarray(a)
def dome(m,mmx,mmz,height,radius):
 dist=distance_transform_edt(m,sampling=(mmz,mmx))
 t=np.clip((dist-.04)/radius,0,1)
 return height*np.sin(np.pi/2.*t)*m
def petal(shape,one,center,mmx,mmz):
 cx,cy,rx,ry,deg=one; x0,y0=center
 yy,xx=np.ogrid[:shape[0],:shape[1]]; cx=cx*.92+x0*.08;cy=cy*.92+y0*.08
 a=math.radians(deg);u=((xx-cx)*math.cos(a)+(yy-cy)*math.sin(a))/(rx*1.06);v=(-(xx-cx)*math.sin(a)+(yy-cy)*math.cos(a))/(ry*1.06)
 m=u*u+v*v<=1; return dome(m,mmx,mmz,.63,.50)*(.75+.25*np.sqrt(np.maximum(0,1-u*u-v*v))),m
def detail(img,masking,mmx,mmz):
 # PHOTOMETRIC LOCAL DETAIL ONLY. Exact outline comes from traced source masks.
 lum=np.asarray(img.convert('L'),dtype=float)/255.; l=blur(lum,.52); src=l-blur(l,11)
 P=24; a=np.pad(src,P,mode='reflect')
 dy,dx=np.meshgrid(2*np.pi*fft.fftfreq(a.shape[0],mmz),2*np.pi*fft.rfftfreq(a.shape[1],mmx),indexing='ij')
 k=1j*(.48*dx+.73*dy)
 z=fft.irfft2(np.conj(k)*fft.rfft2(a)/(abs(k)**2+.24*(dx*dx+dy*dy)+.13),s=a.shape)[P:-P,P:-P]
 return np.clip(z*3.2,-.25,.33)*masking
def fitportrait(sh,cols,mmx,mmz):
 mask0=mask(person,sh)
 old=np.load('/tmp/frieren-cad-fine/side-3.4.npy')
 y,x=np.mgrid[:sh[0],:sh[1]]
 vh=(y+515-533)/241*(old.shape[0]-1);uh=(x+24-41)/1353*(old.shape[1]-1)
 h=map_coordinates(old,[vh,uh],order=1,mode='nearest')
 d=dome(mask0,mmx,mmz,1.,.49)
 result=(.32 + .58*h + detail(cols,mask0,mmx,mmz)*.60)*d
 U=(x+24-650)*3; V=(y+515-545)*3
 for pts,depth,width in [
  ([(400,229),(426,244),(467,239),(483,267)],.30,5.6),
  ([(423,225),(445,228),(472,238),(487,247)],-.14,4.3),
  ([(437,249),(422,270),(438,282),(455,286)],-.22,5.4),
  ([(455,286),(462,282),(466,270),(470,257)],-.18,4.7),
  ([(459,191),(477,195),(497,206),(510,217)],.21,5.2),
  ([(450,380),(462,386),(475,389),(483,389)],-.21,5.0)]:
  d2=np.full(sh,1e6)
  for t in np.linspace(0,1,28):
   u,v=sum(k*np.array(pt) for k,pt in zip(((1-t)**3,3*t*(1-t)**2,3*t*t*(1-t),t**3),pts))
   np.minimum(d2,(U-u)**2+(V-v)**2,out=d2)
  result+=depth*np.exp(-.5*d2/width**2)*d
 return np.clip(result,0,.79),mask0
right=[
'M0 260 C46 227 120 214 204 225 C273 231 331 252 380 246 C438 242 463 220 558 221 C669 220 769 257 894 257 C933 254 971 238 1023 211 L1047 218 C1011 246 961 262 899 263 C767 264 646 230 558 232 C459 233 446 253 382 254 C337 255 258 235 194 238 C113 237 56 247 0 267 Z',
'M0 225 C5 182 55 149 124 146 C61 157 21 185 0 249 Z',
'M3 260 C25 223 67 179 183 189 C100 191 58 214 18 257 Z',
'M905 259 C908 247 899 241 891 237 L898 233 C912 235 922 248 918 258 Z',
'M1001 258 C1069 247 1116 249 1161 252 C1233 254 1265 224 1307 230 C1329 236 1342 251 1378 256 L1385 262 C1336 259 1324 241 1302 241 C1267 238 1236 260 1167 261 C1110 257 1052 261 1001 263 Z',
'M1196 258 C1194 223 1215 176 1252 165 C1228 188 1214 224 1206 256 Z',
'M1206 259 C1220 217 1265 173 1350 160 C1298 176 1244 227 1216 259 Z',
'M1190 256 C1182 238 1176 227 1164 220 C1190 224 1199 239 1199 258 Z',
]
flowers['right']=[(872,220,[(871,208,27,13,5),(918,218,25,10,-5),(905,232,22,8,10),(843,229,25,9,-12),(829,213,26,9,7)],6),
(1081,197,[(1084,174,37,18,0),(1150,194,33,14,-9),(1117,218,32,12,16),(1040,213,38,12,-4),(1019,185,48,11,10)],8)]
for name,paths,W in [('front',front,100),('left',left,250),('right',right,250)]:
 im=Image.open(p/f'{name}ref.png');shape=(im.height,im.width); mmx=W/(im.width-1); mmz=70/(im.height-1)
 picture=np.zeros(shape); support=np.zeros(shape,bool)
 for i,path in enumerate(paths):
  m=mask(path,shape);support|=m
  picture=np.maximum(picture,dome(m,mmx,mmz,.56 if i else .35,.72 if i else 1.02))
 if name=='left':
  q,m=fitportrait(shape,im,mmx,mmz);picture=np.maximum(q,picture); support|=m
 for x,y,petals,b in flowers[name]:
  for elt in petals:
   q,m=petal(shape,elt,(x,y),mmx,mmz);picture=np.maximum(q,picture);support|=m
  yy,xx=np.ogrid[:shape[0],:shape[1]]
  q=np.sqrt(np.maximum(0,1-(xx-x)**2/b**2-(yy-y)**2/b**2))*.79
  picture=np.maximum(q,picture); support|=q>0
 picture=np.clip(blur(picture,.43),0,.79)
 np.save(p/f'{name}.npy',picture.astype('float32'))
 Image.fromarray((support*255).astype('uint8')).save(p/f'{name}-mask.png')
