"""Correlate exported 3MF mesh with registered B-rep height field and audit Bambu packaging."""
import sys,json,hashlib,zipfile,subprocess,struct
from pathlib import Path
from collections import Counter
from xml.etree import ElementTree as E
import numpy as np
f=Path(sys.argv[1])
def tr(a):
 if not a:return np.eye(4)
 p=np.asarray([float(x) for x in a.split()]).reshape(4,3)
 return np.concatenate((p,[[0],[0],[0],[1]]),axis=1)
def data(f):
 with zipfile.ZipFile(f) as z:
  assert z.testzip() is None
  assert not any(n.lower().endswith(('.gcode','.gcode.md5')) or n.lower().endswith('.gcode.3mf') for n in z.namelist())
  root=E.fromstring(z.read('3D/3dmodel.model'))
  assert root.attrib.get('unit')=='millimeter'
  top=root.find('./{*}resources');objs={e.attrib['id']:e for e in top if e.tag.endswith('object')}
  item=root.findall('./{*}build/{*}item');assert len(item)==1
  elem=objs[item[0].attrib['objectid']];trans=tr(item[0].get('transform'))
  mesh=elem.find('./{*}mesh')
  if mesh is None:
   comps=elem.findall('./{*}components/{*}component');assert len(comps)==1
   c=comps[0];trans=tr(c.get('transform'))@trans
   loc=next((v.lstrip('/') for k,v in c.attrib.items() if k.endswith('}path')),None)
   e=elem if loc is None else E.fromstring(z.read(loc))
   if loc is not None:
    hit=e.find(f"./{{*}}resources/{{*}}object[@id='{c.get('objectid')}']")
   else:hit=objs[c.get('objectid')]
   mesh=hit.find('./{*}mesh');assert mesh is not None
  v=np.asarray([[float(q.get(k)) for k in ('x','y','z')] for q in mesh.findall('./{*}vertices/{*}vertex')]);allv=v@trans[:3,:3]+trans[3,:3]
  t=np.asarray([[int(q.get(k)) for k in ('v1','v2','v3')] for q in mesh.findall('./{*}triangles/{*}triangle')],dtype=np.int32)
  assert np.all(t>=0) and np.all(t<len(v)) and len(t)>50000
  cfg=json.loads(z.read('Metadata/project_settings.config'))
  models=E.fromstring(z.read('Metadata/model_settings.config'))
  assert len(models.findall('plate'))==1
  assert len(models.findall('.//model_instance'))==1
  return v,allv,t,cfg
v,w,t,cfg=data(f);u,_,t0,_=data(Path('Draft.3mf'))
dims=w.max(0)-w.min(0);bounds=[w.min(0).tolist(),w.max(0).tolist()]
assert abs(bounds[0][2])<.005
assert np.allclose(dims,[250,101.30,70],atol=.08),dims
assert min(bounds[0][:2])>=2.8 and max(bounds[1][:2])<=253.2 and bounds[0][1]>33,bounds
assert cfg['printer_settings_id']=='Bambu Lab P1S 0.4 nozzle' and cfg['filament_settings_id']==['Generic PETG']
assert cfg['layer_height']=='0.2' and cfg['wall_loops']=='2' and cfg['enable_support']=='0' and cfg['sparse_infill_density']=='8%'
e=np.concatenate((t[:,[0,1]],t[:,[1,2]],t[:,[2,0]]));assert np.all(np.unique(np.sort(e,axis=1),axis=0,return_counts=True)[1]==2)
assert np.all(np.unique(e,axis=0,return_counts=True)[1]==1)
def volume(v,t):
 a,b,c=v[t].transpose(1,0,2);return np.einsum('ij,ij->i',a,np.cross(b,c)).sum()/6
assert abs(volume(v,t)-volume(u,t0))<.2,(volume(v,t),volume(u,t0))
assert len(v)==len(u) and len(t)==len(t0)
# Native save retains the source vertices (possible translation on centering);
# compare pairwise extremes and topology, then sample the Draft source mesh.
assert np.allclose(np.sort(v,axis=0)-np.sort(u,axis=0),v.mean(0)-u.mean(0),atol=.0008)
height=np.asarray(json.loads(Path('../image-direct/form-step/step-height.json').read_text()))
H,W=height.shape
# Conversion from Draft (+90 deg around Z and then centered) to the released STEP coordinates.
from math import pi
origin=(50.-51.303321698579175)/2
x=u[:,1]+origin;y=125.-u[:,0];z=u[:,2]
proj=np.column_stack(((239.-y)/(63.6*670/187)*(W-1),(67.-z)/63.6*(H-1),-x-49.2))
proc=subprocess.run(['./raster'],input=struct.pack('<4i',W,H,len(proj),len(t0))+proj.astype('<f8').tobytes()+t0.astype('<i4').tobytes(),capture_output=True,check=True)
ref=np.frombuffer(proc.stdout,dtype='<f8').reshape(H,W)
m=np.isfinite(ref);m[[0,1,-2,-1],:]=False;m[:,[0,1,-2,-1]]=False
assert m.sum()>120000
err=np.abs(ref[m]-height[m])
errp=np.quantile(err,[.5,.95,.99]).tolist()
assert errp[2]<.095,errp
out=dict(final_sha=hashlib.sha256(f.read_bytes()).hexdigest(),source_sha=hashlib.sha256(Path('source.step').read_bytes()).hexdigest(),
 studio='02.09.02.62',object_count=1,plate_count=1,mesh_vertices=len(v),mesh_triangles=len(t),mesh_volume_mm3=float(volume(v,t)),print_dims_mm=dims.tolist(),bounds_mm=bounds,
 registered_portrait_3mf_to_step_abs_mm={'n':int(m.sum()),'p50':errp[0],'p95':errp[1],'p99':errp[2]},material=cfg['filament_settings_id'][0],supports=False,sliced=False,bed_direction='long edge along X, base Z=0')
Path('verified-print.json').write_text(json.dumps(out,indent=2)+'\n')
print(json.dumps(out,indent=2))
