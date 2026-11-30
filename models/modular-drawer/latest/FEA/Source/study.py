from pathlib import Path
import sys
import numpy as np
from step_volume import mesh_step
from assembly import Material,von_mises
from solve import solve_core
import json,hashlib
P=Path(sys.argv[1]); H=float(sys.argv[2]); B=Path(sys.argv[3])
if sys.argv[4]!='keeper':
 import gmsh
 original=gmsh.model.mesh.setOrder
 def set_order(order):
  gmsh.option.setNumber('Mesh.SecondOrderLinear',1)
  return original(order)
 gmsh.model.mesh.setOrder=set_order
m,cad,info=mesh_step(P,'mm',H,2); n,e=m.nodes,m.elements; x=n*1000
mat=Material('PETG nominal',1.6e9,.36)
fs=list(cad.values())
def take(mask):
 a=[f for f in fs if mask(np.min(x[np.unique(f)],axis=0),np.max(x[np.unique(f)],axis=0))]
 assert a;return np.concatenate(a)
def triangles(f):return f[:,[[0,3,5],[3,1,4],[5,4,2],[3,4,5]]].reshape(-1,3)
def ids(f,sel,axes):
 k=np.unique(f); k=k[sel(*x[k].T)]; return (k[:,None]*3+axes).ravel()
def solve(name, f, select, fix, F, zone=lambda x,y,z:x==x, target=None):
 t=triangles(f);xyz=x[t];k=select(*xyz.mean(axis=1).T); t,xyz=t[k],xyz[k];assert len(t)
 a=np.linalg.norm(np.cross(xyz[:,1]-xyz[:,0],xyz[:,2]-xyz[:,0]),axis=1)*.5
 w=np.bincount(t.ravel(),np.repeat(a/3,3),minlength=len(n));b=w[:,None]/sum(w)*np.array(F)
 fix=np.unique(fix); l=np.flatnonzero(w)
 u,s,r=solve_core(n,e,2,mat,b.ravel(),fix,[],[],'cpu',cad_load_nodes=l)
 w0=float(b.ravel()@u);uum=u.reshape(-1,3)*1000; vm=von_mises(s)*1e-6; err=abs(w0-2*r['strain_energy'])/abs(w0)
 work=w0*1000/np.linalg.norm(F); sf=target/work if target else 1
 assert np.linalg.norm(np.array(F)+r['reaction_sum'])<1e-3 and err<1e-4
 q=dict(case=name,mesh_mm=H,sha256=hashlib.sha256(P.read_bytes()).hexdigest(),tets=len(e),nodes=len(n),E_MPa=1600,nu=.36,force_N=(sf*np.array(F)).tolist(),reaction_N=(sf*r['reaction_sum']).tolist(),loaded_area_mm2=float(sum(a)),u_max_mm=float(max(np.linalg.norm(uum,axis=1))*sf),u_work_mm=work*sf,vm_peak_MPa=float(max(vm)*sf),vm_p95_local_MPa=float(np.quantile(vm[zone(*x.T)],.95)*sf),energy_error=err)
 print(q,flush=True); (B/f'{name}-{H:g}.json').write_text(json.dumps(q,indent=2)+'\n')
 np.savez_compressed(B/f'{name}.npz',xyz=x,tri=triangles(np.concatenate(fs)),disp=uum*sf,vm=vm*sf,loads=l,fix=np.unique(fix//3))
eps=0.0002
plane=lambda ax,val:take(lambda a,b:max(abs(a[ax]-val),abs(b[ax]-val))<eps)
all_=lambda x,y,z:x==x
if sys.argv[4]=='keeper':
 for zn in (2.87,2.04):
  ff=np.concatenate([ids(plane(1,7.37),lambda x,y,z:(z>=1.40)&(z<=zn),[1]),ids(plane(2,.14),lambda x,y,z:(x<30)&(y<7.99),[0,2])])
  solve(f'new-axial-{zn:g}',plane(1,5.87),lambda x,y,z:z>=3.45,ff,(0,20,0),lambda x,y,z:(z>2.25)&(z<3.65))
 # Press the raised tooth on its straight wall. Root held, arm itself not constrained.
 f0=np.where((x[:,0]>=28.45)&(x[:,0]<=30.4)&(x[:,2]<1.351))[0]
 solve('new-press',plane(1,8.34),all_,(f0[:,None]*3+np.array([0,1,2])).ravel(),(0,-1,0),lambda x,y,z:(x>30)&(x<32)&(z<1.4),target=.43)
else:
 # Seated bonded joint idealization. Same bridge geometries and restraints in both runs.
 f=plane(1,5)
 base=np.flatnonzero((abs(x[:,2])<eps)&(x[:,1]>=215))
 d=(base[:,None]*3+np.array([0,1,2])).ravel()
 solve(sys.argv[4],f,lambda x,y,z:(x>35)&(x<55)&(z<9.8),d,(10,0,0),lambda x,y,z:(y<22)&(z<12))
