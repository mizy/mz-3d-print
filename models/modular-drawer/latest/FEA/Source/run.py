from pathlib import Path
import sys,json,hashlib,os
import numpy as np
from step_volume import mesh_step
from solve import solve_core
from assembly import Material,von_mises
from postprocess import to_vtk_grid,write_vtp_surface
D=Path(os.getenv("DRAWER_STEP_DIR",str(Path(__file__).resolve().parents[2]/"STEP")))
B=Path(os.getenv("DRAWER_FEA_OUT",str(Path(__file__).parent))).resolve(); B.mkdir(parents=True,exist_ok=True)
tag=sys.argv[1]; h=float(sys.argv[2])
p=D/({'keeper':'06_Transverse_Keeper','key':'05_Dovetail_Slide_Key','panel':'01_Universal_Side_Panel','drawer':'08_Hello_Kitty_Drawer','rear':'03_Rear_Board','paddle':'04_Drawer_Stop_Paddle'}[tag]+'.step')
if tag in ("panel","paddle","drawer","rear"):
 import gmsh
 orig=gmsh.model.mesh.setOrder
 def linear_order(order):
  gmsh.option.setNumber("Mesh.SecondOrderLinear",1)
  return orig(order)
 gmsh.model.mesh.setOrder=linear_order
mesh,cad,info=mesh_step(p,'mm',h,2)
n,e=mesh.nodes,mesh.elements
print('MESH',len(n),len(e),info['min_scaled_jacobian'],flush=True)
x=n*1000
def take(*names): return np.concatenate([cad['cad-'+str(k)] for k in names])
def df(f,sel=lambda x,y,z:z==z,comp=(0,1,2)):
 i=np.unique(f);i=i[sel(*x[i].T)];return (i[:,None]*3+np.array(comp)).ravel()
def triangles(f): return f[:,[[0,3,5],[3,1,4],[5,4,2],[3,4,5]]].reshape(-1,3)
def run(name,fix,face,sel,F,probe=None):
 F=np.array(F); fix=np.unique(np.concatenate(fix))
 t=triangles(face); pts=x[t]; keep=sel(*pts.mean(axis=1).T); t,pts=t[keep],pts[keep];assert len(t)
 a=np.linalg.norm(np.cross(pts[:,1]-pts[:,0],pts[:,2]-pts[:,0]),axis=1)/2
 w=np.bincount(t.ravel(),np.repeat(a/3,3),minlength=len(n)); b=w[:,None]/sum(w)*F
 i=np.flatnonzero(w); u,s,r=solve_core(n,e,2,Material('PETG assumed',1.6e9,.36),b.ravel(),fix,[],[],'cpu',cad_load_nodes=i)
 vm=von_mises(s)*1e-6; uu=u.reshape(-1,3)*1000; j=np.argmax(vm); work=float(b.ravel()@u)
 d=dict(name=name,sha256=hashlib.sha256(p.read_bytes()).hexdigest(),h=h,n=len(n),tets=len(e),min_SJ=info['min_scaled_jacobian'],E_MPa=1600,nu=.36,area_mm2=float(sum(a)),load_xyz_mm=np.average(x,axis=0,weights=w).tolist(),force_N=F.tolist(),reaction_N=r['reaction_sum'].tolist(),max_u_mm=float(max(np.linalg.norm(uu,axis=1))),load_u_mm=1000*work/np.linalg.norm(F),vm_max_mpa=float(max(vm)),peak_xyz_mm=x[j].tolist(),vm_p99_nodes_mpa=float(np.quantile(vm,.99)),energy_error=abs(work-2*r['strain_energy'])/abs(work),axis_ranges_mm=[[float(min(k)),float(max(k))] for k in uu.T])
 if probe:
  q=probe(*x.T);d['probe_p95_mpa']=float(np.quantile(vm[q],.95))
 assert np.linalg.norm(F+r['reaction_sum'])<1e-3 and d['energy_error']<1e-4
 (B/f'{name}-{h}.json').write_text(json.dumps(d,indent=2));print(d,flush=True)
 if '--fields' in sys.argv:
  g=to_vtk_grid(n,e,2);g['displacement']=uu;g['stress_tensor']=s*1e-6;g['von_mises_stress']=vm;g['displacement_magnitude']=np.linalg.norm(uu,axis=1)
  g['fixed_constraint_nodes']=np.isin(np.arange(len(n)),fix//3).astype(float);g['applied_node_force_N']=np.linalg.norm(b,axis=1)
  write_vtp_surface(g,B/f'{name}.vtp')
  tri=triangles(np.concatenate(list(cad.values())))
  np.savez_compressed(B/f'{name}.npz',xyz=x,tri=tri,disp=uu,vm=vm,loads=i,fix=np.unique(fix//3))
all_=lambda x,y,z:z==z
if tag=='keeper':
 for title,lim in [('keeper-axial',2.87),('keeper-loose',2.04)]:
  run(title,[df(take(8),lambda x,y,z:z<=lim,[1]),df(take(2),all_,[0,2])],take(10),lambda x,y,z:z>=3.45,(0,20,0),lambda x,y,z:(z>2.25)&(z<3.65))
if tag=='key':
 run('key-spread',[df(take(1))],take(10),all_,(20,0,0),lambda x,y,z:(abs(x-28.95)<.5)&(z>4.5)&(z<6.5))
 run('key-vertical',[df(take(3,6))],take(11,12),all_,(0,0,20),lambda x,y,z:(abs(x-28.95)<.5)&(z>4.5)&(z<6.5))
if tag=='panel':
 for name,ya,yb,F in [('rail-closed',8,238,9.81),('rail-open',5,35,19.62)]:
  run(name,[df(take(1))],take(87),lambda x,y,z:(y>=ya)&(y<=yb),(0,0,-F))
if tag=='paddle':
 run('paddle-stop',[df(take(8,28,34))],take(21),lambda x,y,z:(z>=95.3)&(z<=96),(0,-20,0),lambda x,y,z:(x>24.9)&(x<29.2)&(z>94.2))
if tag=='drawer':
 low=[];up=[]
 for k,f in cad.items():
  pts=x[np.unique(f)]
  if np.max(abs(pts[:,2]))<.0001:low.append(f)
  if np.max(abs(pts[:,2]-2.8))<.0001:up.append(f)
 low=np.concatenate(low);up=np.concatenate(up)
 # Actual lower rails engage from X=0 to 2.8 and X=140.2 to 143 on the centered drawer.
 # Bare minimum in-plane point constraints remove rigid-body modes, no artificial uplift capacity inferred.
 li=np.unique(low); ia=li[np.argmin(np.linalg.norm(x[li]-[15,15,0],axis=1))]; ib=li[np.argmin(np.linalg.norm(x[li]-[130,15,0],axis=1))]
 for name,ystart,xx,yy in [('drawer-closed',1,71.5,115),('drawer-open60',57,108,92)]:
  zguide=df(low,lambda x,y,z:((x<2.805)|(x>140.195))&(y>=ystart),[2])
  assert len(zguide)>30
  run(name,[zguide,np.array([ia*3,ia*3+1,ib*3+1])],up,lambda x,y,z:(abs(x-xx)<20)&(abs(y-yy)<20),(0,0,-19.62),lambda x,y,z:(z<2.9)&(abs(x-xx)<25)&(abs(y-yy)<25))
if tag=='rear':
 fi=[]; plate=[]
 for k,f in cad.items():
  pts=x[np.unique(f)]
  if np.max(abs(pts[:,1]-238.8))<.0001:plate.append(f)
  # Use actual slot walls in the four rear corners as fully fixed, seated-joint approximation.
  if pts[:,1].min()>=239.3498 and (pts[:,0].max()<33.0001 or pts[:,0].min()>162.2999) and (pts[:,2].max()<8.0001 or pts[:,2].min()>92.0999):
   fi.append(f)
 fixed=df(np.concatenate(fi),lambda x,y,z:(y>=239.3498)&(y<244.1))
 assert len(fixed)>3
 run(sys.argv[3],[fixed],np.concatenate(plate),lambda x,y,z:(abs(x-97.65)<35)&(z>=9.8)&(z<=40),(0,20,0))
