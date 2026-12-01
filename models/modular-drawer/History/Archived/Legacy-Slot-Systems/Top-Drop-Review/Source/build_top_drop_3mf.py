"""Build one editable unsliced top-drop drawer frame on a P1S Generic PETG plate.
Input STEP and source Bambu profile are explicit. Only inherited global settings
and container type declarations are copied; no template parts/assets are reused.
"""
import argparse,hashlib,json,zipfile,uuid
from pathlib import Path
from collections import Counter
from xml.etree import ElementTree as E
from xml.sax.saxutils import quoteattr
import FreeCAD as A, Part, MeshPart

p0=argparse.ArgumentParser()
p0.add_argument('frame',type=Path)
p0.add_argument('output',type=Path)
p0.add_argument('profile_source',type=Path)
p0.add_argument('--linear-deflection',type=float,default=.035)
p0.add_argument('--angular-deflection',type=float,default=.12)
a0=p0.parse_args()
d,out,old=a0.frame,a0.output,a0.profile_source
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
q=Part.read(str(d))
assert q.isValid() and len(q.Solids)==12
p=q.Solids
V=A.Vector
names=['01 通用侧板 A','02 通用侧板 B','03 前梁','04 后板','05 限位拨片 左','06 限位拨片 右']+[f'{n:02d} 实心上插燕尾键' for n in range(7,13)]
centers=[(128,58),(128,90),(128,123),(128,154),(43,184),(72,184)]+[(x,183) for x in (105,128,151,174,197,220)]
NS="http://schemas.microsoft.com/3dmanufacturing/core/2015/02"
PN="http://schemas.microsoft.com/3dmanufacturing/production/2015/06"
BAMBU="http://schemas.bambulab.com/package/2021"
REL="http://schemas.openxmlformats.org/package/2006/relationships"
MODREL="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"
identity='1 0 0 0 1 0 0 0 1'
mat='1 0 0 0 0 1 0 0 0 0 1 0 0 0 0 1'
fmt=lambda x:f'{x:.6f}'.rstrip('0').rstrip('.') or '0'
xmlhead='<?xml version="1.0" encoding="UTF-8"?>'
def uid(label):return str(uuid.uuid5(uuid.NAMESPACE_URL,'mizy/modular-drawer-top-drop-frame/'+label))
def meta(k,v):return f'<metadata key={quoteattr(str(k))} value={quoteattr(str(v))}/>'
rows=[]; allbounds=[]; models={}; resources=[]; build=[]; objects=[]; instances=[]; ass=[]; rels=[]
feet=[]
for n,(shape,name,(cx,cy)) in enumerate(zip(p,names,centers),1):
 shape=shape.copy()
 if n in (1,2):shape.rotate(V(),V(0,0,1),90)
 if n in (5,6):
  # Small objects rest on the largest true support face, not on a wedge tip.
  flat=[]
  for f in shape.Faces:
   if not isinstance(f.Surface,Part.Plane):continue
   nv=f.normalAt(0,0)
   R=A.Rotation(nv,V(0,0,-1))
   bb=shape.copy();bb.rotate(V(),R.Axis,R.Angle*180/3.141592653589793)
   z=R.multVec(f.CenterOfMass).z
   if abs(bb.optimalBoundingBox(False,False).ZMin-z)<1e-5:flat.append((f.Area,R))
  assert flat,n
  R=max(flat,key=lambda a:a[0])[1]
  shape.rotate(V(),R.Axis,R.Angle*180/3.141592653589793)
 # Keep all six keys vertical: the wide horizontal key waist runs within printed layers.
 base=shape.optimalBoundingBox(False,False).ZMin
 area=sum(f.Area for f in shape.Faces if isinstance(f.Surface,Part.Plane) and f.BoundBox.ZLength<1e-6 and abs(f.CenterOfMass.z-base)<1e-6)
 assert area>1,(n,area)
 feet.append(area)
 box=shape.optimalBoundingBox(False,False)
 shape.translate(V(-(box.XMin+box.XMax)/2,-(box.YMin+box.YMax)/2,-box.ZMin))
 mesh=MeshPart.meshFromShape(Shape=shape,LinearDeflection=a0.linear_deflection,AngularDeflection=a0.angular_deflection,Relative=False)
 verts,fs=mesh.Topology
 # Merge identical seam coordinates across analytic surfaces without modifying face winding.
 v=[]; indices={}; mp=[]
 for q in verts:
  pt=tuple(round(float(t),6)+0.0 for t in (q.x,q.y,q.z))
  if pt not in indices:indices[pt]=len(v);v.append(pt)
  mp.append(indices[pt])
 f=[tuple(mp[i] for i in face) for face in fs]
 # A seam weld may collapse an OCC zero-area facet (e.g. at trim poles).
 # Dropping such facets preserves only if the resulting mesh then has two
 # opposite directed incidences for every edge and matches the CAD volume.
 raw_triangles=len(f)
 f=[t for t in f if len(set(t))==3]
 removed_degenerate=raw_triangles-len(f)
 if removed_degenerate: print('Collapsed zero-area seam facets removed',removed_degenerate,flush=True)
 assert len(f)==len({tuple(sorted(t)) for t in f}),(n,'coincident facets after seam weld')
 edges=Counter()
 dirs=Counter()
 for a,j,k in f:
  for x,y in ((a,j),(j,k),(k,a)):
   edges[tuple(sorted((x,y)))]+=1
   dirs[(x,y)]+=1
 assert all(z==2 for z in edges.values()) and all(z==1 for z in dirs.values()),(n,Counter(edges.values()),Counter(dirs.values()))
 signs=[]
 for i,j,k in f:
  a,j,k=v[i],v[j],v[k]
  signs.append(a[0]*(j[1]*k[2]-j[2]*k[1])+a[1]*(j[2]*k[0]-j[0]*k[2])+a[2]*(j[0]*k[1]-j[1]*k[0]))
 vol=sum(signs)/6
 assert abs(vol-shape.Volume)<max(.8,shape.Volume*.01),(n,vol,shape.Volume)
 floor=min(q[2] for q in v)
 v=[(x,y,round(z-floor,6)) for x,y,z in v]
 xyz=[(min(q[k] for q in v),max(q[k] for q in v)) for k in range(3)]
 bounds=(xyz[0][0]+cx,xyz[1][0]+cy,xyz[0][1]+cx,xyz[1][1]+cy)
 assert bounds[0]>=7.5 and bounds[1]>=7.5 and bounds[2]<=248.5 and bounds[3]<=248.5
 assert bounds[0]>=18+5 or bounds[1]>=28+5
 assert abs(xyz[2][0])<.00001,(n,xyz)
 allbounds.append(bounds)
 rows.append((name,len(v),len(f),round(vol,3),bounds,xyz[2][1]))
 leaf=f'/3D/Objects/object_{n}.model'; label=quoteattr(name)
 models[leaf[1:]]=f'{xmlhead}<model unit="millimeter" xmlns="{NS}" xmlns:p="{PN}" requiredextensions="p"><resources><object id="{n}" type="model" name={label} p:UUID="{uid(f"mesh/{n}")}"><mesh><vertices>'+''.join(f'<vertex x="{fmt(x)}" y="{fmt(y)}" z="{fmt(z)}"/>' for x,y,z in v)+'</vertices><triangles>'+''.join(f'<triangle v1="{a}" v2="{b}" v3="{c}"/>' for a,b,c in f)+'</triangles></mesh></object></resources><build/></model>'
 u=uid(f'part/{n}')
 resources.append(f'<object id="{n}" type="model" name={label} p:UUID="{u}"><components><component p:path="{leaf}" objectid="{n}" p:UUID="{uid(f"component/{n}")}"/></components></object>')
 rels.append(f'<Relationship Target="{leaf}" Id="rel{n}" Type="{MODREL}"/>')
 tr=f'{identity} {cx} {cy} 0'
 build.append(f'<item objectid="{n}" p:UUID="{uid(f"item/{n}")}" transform="{tr}"/>')
 objects.append(f'<object id="{n}">'+meta('name',name)+f'<metadata face_count="{len(f)}"/><part id="{n}" subtype="normal_part">'+meta('name',name)+meta('matrix',mat)+f'<mesh_stat face_count="{len(f)}" edges_fixed="0" degenerate_facets="0" facets_removed="0" facets_reversed="0" backwards_edges="0"/></part></object>')
 instances.append('<model_instance>'+meta('object_id',n)+meta('instance_id',0)+meta('identify_id',100+n)+'</model_instance>')
 ass.append(f'<assemble_item object_id="{n}" instance_id="0" transform="{tr}" offset="0 0 0"/><assemble_item object_id="{n}" volume_id="0" transform="{identity} 0 0 0"/>')
with zipfile.ZipFile(old) as z:
 cfg=json.loads(z.read('Metadata/project_settings.config'))
 content=z.read('[Content_Types].xml')
 root_rels=z.read('_rels/.rels')
assert cfg['printer_settings_id']=='Bambu Lab P1S 0.4 nozzle' and cfg['filament_settings_id']==['Generic PETG']
cfg.update(enable_prime_tower='0',enable_support='0',print_sequence='by layer',wall_loops='3')
main=f'{xmlhead}<model unit="millimeter" xmlns="{NS}" xmlns:BambuStudio="{BAMBU}" xmlns:p="{PN}" requiredextensions="p"><metadata name="Application">BambuStudio-02.09.01.70</metadata><metadata name="BambuStudio:3mfVersion">1</metadata><metadata name="Title">Top Drop Single Bay Frame</metadata><resources>'+''.join(resources)+'</resources><build p:UUID="'+uid('build/main')+'">'+''.join(build)+'</build></model>'
plate='<plate>'+meta('plater_id',1)+meta('plater_name','01 上插燕尾 · 单格骨架')+meta('locked','false')+meta('gcode_file','')+''.join(instances)+'</plate>'
settings=xmlhead+'<config>'+''.join(objects)+plate+'<assemble>'+''.join(ass)+'</assemble></config>'
with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED,compresslevel=7) as z:
 for pth,data in {**models,'3D/3dmodel.model':main,'3D/_rels/3dmodel.model.rels':xmlhead+f'<Relationships xmlns="{REL}">'+''.join(rels)+'</Relationships>','[Content_Types].xml':content,'_rels/.rels':root_rels,'Metadata/model_settings.config':settings,'Metadata/project_settings.config':json.dumps(cfg,ensure_ascii=False,indent=2)}.items():z.writestr(pth,data)
with zipfile.ZipFile(out) as z:
 assert z.testzip() is None
 assert not any('gcode' in f for f in z.namelist())
 root=E.fromstring(z.read('3D/3dmodel.model')); conf=E.fromstring(z.read('Metadata/model_settings.config'))
 seq=[str(i) for i in range(1,13)]
 assert [o.attrib['id'] for o in root.findall('.//{*}object')]==seq
 assert [o.attrib['objectid'] for o in root.findall('.//{*}item')]==seq
 assert [o.attrib['id'] for o in conf.findall('object')]==seq
 assert [o.attrib['value'] for o in conf.findall(".//model_instance/metadata[@key='object_id']")]==seq
 assert Counter(o.attrib['object_id'] for o in conf.findall('.//assemble_item'))==Counter({i:2 for i in seq})
 for r in root.findall('.//{*}component'):
  n=r.attrib['objectid']; src=r.attrib[f'{{{PN}}}path'][1:];o=E.fromstring(z.read(src)).find('.//{*}object');assert o.attrib['id']==n
from itertools import combinations
for a,b in combinations(allbounds,2):
 gap=max(b[0]-a[2],a[0]-b[2],b[1]-a[3],a[1]-b[3]); assert gap>=5,(a,b,gap)
for row in rows:print(row)
report=dict(step_sha256=sha(d),print_3mf_sha256=sha(out),bytes=out.stat().st_size,object_count=12,plate_count=1,
    key_orientation='upright, load-bearing waist within XY layers',global_settings={k:cfg.get(k) for k in ('brim_type','brim_width','layer_height','sparse_infill_pattern','sparse_infill_density','wall_loops','enable_support')},
    print_profile=cfg['printer_settings_id'],filament=cfg['filament_settings_id'][0],wall_loops=cfg['wall_loops'],sliced=False,
    box_xy=allbounds,bottom_areas_mm2=feet,print_sequence=cfg['print_sequence'],rows=rows)
out.with_suffix('.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print('OUTPUT',out,out.stat().st_size,sha(out),flush=True)
