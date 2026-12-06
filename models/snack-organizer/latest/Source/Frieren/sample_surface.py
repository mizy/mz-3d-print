"""@entry Directly sample the exact CAD B-spline control net for the review preview."""
import math,sys,json
from pathlib import Path
import numpy as np
from scipy.interpolate import BSpline
p=Path(sys.argv[1]); a=json.loads((p/'freeform_maps.json').read_text())
verts,tri=json.loads(Path(sys.argv[2]).read_text())
def grid(field,pos,nx,ny,flip,face_zoom=False):
 points=np.array(field['height'])
 def k(axis):return np.repeat(field[axis+'Knots'],field[axis+'Mult'])
 x=np.linspace(0,1,nx); z=np.linspace(0,1,ny)
 if face_zoom:
  x=np.unique(np.r_[x,np.linspace(.439,.645,110)]);z=np.unique(np.r_[z,np.linspace(.305,.755,120)])
  nx,ny=len(x),len(z)
 q=np.asarray(BSpline.design_matrix(z,k("v"),3)@points.T@BSpline.design_matrix(x,k("u"),3).T)
 xx,zz=np.meshgrid(x,z)
 v=np.stack(pos(xx,zz,q+.015),axis=-1).reshape(-1,3)
 off=len(verts)
 verts.extend(v.round(6).tolist())
 jj,ii=np.meshgrid(np.arange(ny-1),np.arange(nx-1),indexing='ij')
 ia=(jj*nx+ii+off).ravel(); ib=ia+1; ic=ia+nx; id=ic+1
 if flip: indices=np.c_[ia,ib,id,ia,id,ic]
 else: indices=np.c_[ia,id,ib,ia,ic,id]
 tri.extend(indices.reshape(-1,3).tolist())
grid(a['left'],lambda x,z,d:(-49.2-d,244.-237.*x,3.05+63.95*z),533,151,True,True)
grid(a['right'],lambda x,z,d:(49.2+d,7.+237.*x,3.05+63.95*z),451,129,True)
grid(a['front'],lambda x,z,d:(-43.4+86.8*x,.8-d,3.05+37.95*z),295,109,True)
# Display the two exposed rounded corner joins at their registered z=6.2.
for side in (-1,1):
 off=len(verts); outer=4.92; tube=.44
 for t in np.linspace(0,np.pi/2.,38):
  for rad in np.linspace(0,2*np.pi,13)[:-1]:
   r=outer+tube*np.cos(rad)
   verts.append([side*(44.2+r*np.cos(t)),5.8-r*np.sin(t),6.2+tube*np.sin(rad)])
 for j in range(37):
  for k in range(12):
   a,b,c,d=off+12*j+k,off+12*j+(k+1)%12,off+12*(j+1)+k,off+12*(j+1)+(k+1)%12
   tri.extend([[a,b,d],[a,d,c]] if side>0 else [[a,d,b],[a,c,d]])
temp=p/'sampled_mesh.tmp'; temp.write_text(json.dumps([verts,tri],separators=(',',':')));temp.rename(p/'sampled_mesh.json')
