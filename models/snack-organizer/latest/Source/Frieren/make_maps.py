from pathlib import Path
import numpy as np,json
from scipy.ndimage import map_coordinates
from knot_sampling import walls
p=Path(__file__).parent
maps={}
for face,(u,v) in walls().items():
 img=np.load(p/('left-face-final.npy' if face=='left' else face+'.npy'))
 U,V=np.meshgrid(u[2],v[2],indexing='ij')
 if face=='front':
  xx=(6.6+86.8*U)/100*(img.shape[1]-1); zz=3.05+37.95*V
 else:
  xx=(6.+237*U)/250*(img.shape[1]-1);zz=3.05+63.95*V
 yy=(70.-zz)/70*(img.shape[0]-1)
 if face=='left':
  xx=np.interp(6.+237*U,[0.,45.50,208.74,250.],[0.,338.,1080.,img.shape[1]-1.])
  yy=263.-(zz-4.0)/.220
 z=np.clip(map_coordinates(img,[yy,xx],order=1),0,1.23)
 if face=='left':z=z*.635
 for a in (0,-1):z[a,:]=0;z[:,a]=0
 maps[face]={'height':z.round(5).tolist(),'uKnots':u[0],'uMult':u[1],'vKnots':v[0],'vMult':v[1],'uGreville':u[2],'vGreville':v[2]}
(p/'freeform_maps.json').write_text(json.dumps(maps,separators=(',',':')))
