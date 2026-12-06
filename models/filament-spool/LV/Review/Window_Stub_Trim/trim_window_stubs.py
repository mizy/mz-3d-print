"""Trial: remove only the four legacy bridges' free ends inside the outer windows.
Run with FreeCAD's Python: trim_window_stubs.py <filament-spool directory> <output directory>.
Does not overwrite source STEP, current print files, or released geometry.
"""
from pathlib import Path
import hashlib,json,math,sys
import FreeCAD as A,Part
V=A.Vector
base,out=map(Path,sys.argv[1:])
src=base/'LV/Latest'
ps=base/'LV/Source/StaggeredThickWall/lv_staggered_source'
h=json.loads((ps/'parameters.json').read_text())['hub']
p=json.loads((ps/'light_parameters.json').read_text())['hub_windows']
assert h['hub_radial_scale']==h['hub_axial_scale']==1
expected=json.loads((src/'LV_CAD_Check.json').read_text())['parts']
sys.path.insert(0,str(base/'Shared/Source'))
from step_units import ensure_mm
def revol(points):
 v=[V(r,0,z) for r,z in points];return Part.Face(Part.makePolygon([*v,v[0]])).revolve(V(),V(0,0,1),360)
def radial_bounds(name,z):
 zi,zt=p['thick_top'],p['taper_top']
 add=min(1,max(0,(zt-z)/(zt-zi)))
 bore=h['wide_bore_radius'] if name=='wide' else h['shaft_bore_radius']
 ri=h[name+'_inner_tube_outer_radius'];ro=h[name+'_outer_tube_inner_radius']
 return (ri+add*(bore+p[name+'_inner_wall']-ri),ro-add*(ro-h[name+'_outer_tube_outer_radius']+p['outer_wall']))
def sample(shape,name,z,angles):
 ri,ro=radial_bounds(name,z);r=(ri+ro)/2
 return [shape.isInside(V(r*math.cos(math.radians(a)),r*math.sin(math.radians(a)),z),1e-6,False) for a in angles]
card=[0,90,180,270]
ribs=[11.25+22.5*i for i in range(16)]
results={}
for name in ('wide','narrow'):
 f=src/f'LV_Scale_QuarterParking_{name}.step'
 assert hashlib.sha256(f.read_bytes()).hexdigest()==expected[name]['sha256']
 old=Part.read(str(f))
 lo,hi=p['bottom'],h[name+'_bridge_top']
 # Whole one-sided range must end below the arch roof for the legacy bridge's width.
 assert hi<p[name+'_outer_top']-math.tan(math.radians(p['roof_angle_deg']))*(h['bridge_width']/2+.04)
 levels=[lo,*[z for z in (p['thick_top'],p['taper_top']) if lo<z<hi],hi]
 bs=[radial_bounds(name,z) for z in levels]
 gap=revol([(a,z) for (a,b),z in zip(bs,levels)]+[(b,z) for (a,b),z in reversed(list(zip(bs,levels)))])
 width=h['bridge_width']+.08
 boxes=[]
 for a in card:
  box=Part.makeBox(18,width,hi-lo,V(26,-width/2,lo));box.rotate(V(),V(0,0,1),a);boxes.append(box)
 mask=gap.common(Part.makeCompound(boxes))
 q=old.cut(mask).removeSplitter()
 assert q.isValid() and len(q.Solids)==1,(name,q.isValid(),len(q.Solids))
 delta=old.Volume-q.Volume
 print(name,'removed_mm3',delta,flush=True)
 assert 0<delta<900
 for z in (10,16,hi-.15):
  assert all(sample(old,name,z,card)) and not any(sample(q,name,z,card)),(name,z,'old stubs')
  assert all(sample(old,name,z,ribs)) and all(sample(q,name,z,ribs)),(name,z,'connected ribs')
 for z in (3.2,5.35):
  assert sample(old,name,z,card)==sample(q,name,z,card) and all(sample(q,name,z,card)),(name,z,'base bridge')
 for key in ('XMin','YMin','ZMin','XMax','YMax','ZMax'):
  assert abs(getattr(old.BoundBox,key)-getattr(q.BoundBox,key))<1e-5
 dst=out/f'LV_{name}_Window_Stubs_Trimmed_REVIEW.step'
 q.exportStep(str(dst));ensure_mm(dst,q)
 v=Part.read(str(dst))
 assert v.isValid() and len(v.Solids)==1 and abs(v.Volume-q.Volume)<.1
 assert not any(sample(v,name,10,card)) and all(sample(v,name,10,ribs))
 results[name]={'file':dst.name,'delta_mm3':round(delta,4),'sha256':hashlib.sha256(dst.read_bytes()).hexdigest(),'old_bridges_kept_below_z_mm':lo,'verified_16_live_ribs':True,'source_sha256':expected[name]['sha256']}
 print(name,'STEP readback passed',flush=True)
(out/'validation.json').write_text(json.dumps(results,indent=2)+'\n')
