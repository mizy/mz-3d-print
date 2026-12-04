"""Generate native STEP top covers for the existing integrated-tenon drawers.
FreeCAD Python: build_top_cover.py <drawer latest directory> <output directory>.
Dimensions in mm. XY follows the current frame assembly, z=100 is the seating plane.
"""
from pathlib import Path
import itertools,json,hashlib,sys,math
import FreeCAD as A, Part
from FreeCAD import Vector as V
latest,out=map(Path,sys.argv[1:])
sys.path.insert(0,str(latest/'Source'))
from step_units import ensure_mm
Z=100.; THICKNESS=4.2; XY_GAP=.25; VERTICAL_GAP=.25; LEAD=.45; SEAM=.4
AXIAL_PITCH=154.7
source=latest/'Integrated-Tenon/STEP'
single=Part.read(str(source/'00_Integrated_Tenon_Closed.step'))
double=Part.read(str(source/'00_Integrated_Tenon_Two_Bay_Frame.step'))
assert len(single.Solids)==7 and len(double.Solids)==11
def b(x,y,z,X,Y,Z):return Part.makeBox(X-x,Y-y,Z-z,V(x,y,z))
def coords(s):
 x=s.optimalBoundingBox(False,False); return [round(getattr(x,k+e),6) for k in 'XYZ' for e in ('Min','Max')]
def moved(q,x=0,y=0,z=0):return q.translated(V(x,y,z))
def one(q):
 r=q.removeSplitter();assert r.isValid() and len(r.Solids)==1;return r.Solids[0]
def pin(side):
 x0,x1,y0,y1,z0,z1=coords(side)
 r=side.common(b(x0-.1,y0-.1,Z+.001,x1+.1,y1+.1,z1+.01))
 assert len(r.Solids)==2
 return sorted([coords(q) for q in r.Solids],key=lambda q:q[2])
a,c=single.Solids[:2]
left=sum(coords(a)[:2])/2; right=sum(coords(c)[:2])/2
y0,y1=coords(a)[2:4]
assert round(right-left,6)==AXIAL_PITCH and y1-y0==240
x0=left+SEAM/2; x1=right-SEAM/2
pins=pin(a)+pin(c)
# Each stock locator enters its own short slot. Lower at y=-6, then
# translate rearward; the gaps remain filled with cover material.
TRAVEL=6.; RUN_GAP=.25; PARK_GAP=.10; END_PLAY=.15; LOAD_PLAY=.25
def pockets(side,flip=False):
 for x,X,y,Y,z,t in pin(side):
  edge=x if flip else X
  sign=-1 if flip else 1
  outside=x1+.1 if flip else x0-.1
  start=y-END_PLAY
  end=Y+TRAVEL+LOAD_PLAY
  # A straight positive-clearance land for the closed position, then
  # a mild taper into the wider entry. No rigid interference or snap.
  xy=[(outside,start),(edge+sign*PARK_GAP,start),
      (edge+sign*PARK_GAP,Y+.05),(edge+sign*RUN_GAP,Y+2.5),
      (edge+sign*RUN_GAP,end),(outside,end)]
  base=Z-.02
  yield Part.Face(Part.makePolygon([V(a,b,base) for a,b in [*xy,xy[0]]])).extrude(V(0,0,t+VERTICAL_GAP-base))
tile=one(b(x0,y0,Z,x1,y1,Z+THICKNESS).cut([*pockets(a),*pockets(c,True)]))
three=Part.makeCompound(double.Solids+[moved(q,x=AXIAL_PITCH) for q in double.Solids[6:]])
assert three.isValid() and len(three.Solids)==16
def vol(a,b):
 u,v=a.BoundBox,b.BoundBox
 if any(min(getattr(u,k+'Max'),getattr(v,k+'Max'))-max(getattr(u,k+'Min'),getattr(v,k+'Min'))<1e-7 for k in 'XYZ'):return 0.
 return a.common(b).Volume
def max_overlap(moving,fixed):return max((vol(a,b) for a,b in itertools.product(moving,fixed)),default=0.)
tray=single.Solids[6]
qa={'parameters':{'thickness':THICKNESS,'groove_depth':2.95,'running_gap_mm':RUN_GAP,'park_gap_mm':PARK_GAP,'end_play_mm':END_PLAY,'slot_length_mm':18.4,'slide_travel_mm':TRAVEL,'load_lift_mm':3.0,'split_gap':SEAM,'pitch':AXIAL_PITCH,'tile_width':round(x1-x0,6)},'models':{}}
for n,assy,stop_ids in [(1,single,[4,5]),(2,double,[4,5,9,10]),(3,three,[4,5,9,10,14,15])]:
 caps=[moved(tile,x=AXIAL_PITCH*i) for i in range(n)]
 trays=[moved(tray,x=AXIAL_PITCH*i) for i in range(n)]
 fixed=assy.Solids[:6] if n==1 else assy.Solids
 # At z >= 100 the only fixed geometry is the original stacking tabs.
 top_cut=b(0,0,Z,500,250,Z+6)
 tabs=[q.common(top_cut) for q in fixed if q.BoundBox.ZMax>Z+1e-6]
 assert sum(len(t.Solids) for t in tabs)==2*(n+1)
 vals=[]
 offsets=[(-TRAVEL,zz) for zz in (4,3,2.7,2,1,.5,.25,0)]+[(i/4,0) for i in range(-23,1)]
 for i,t in enumerate(caps):
  for y,z in offsets:
   m=max_overlap([moved(t,y=y,z=z)],tabs+caps[:i]+caps[i+1:])
   assert m<1e-6,(n,i,y,z,m)
   vals.append([i+1,y,z,round(m,8)])
 gaps=[round(coords(b)[0]-coords(a)[1],5) for a,b in zip(caps,caps[1:])]
 assert all(abs(g-SEAM)<1e-6 for g in gaps)
 zmax=-1.
 for i in stop_ids:
  for angle in range(91):
   q=assy.Solids[i].copy();q.rotate(V(0,125,97.83),V(1,0,0),angle);zmax=max(zmax,q.BoundBox.ZMax)
 assert zmax<Z-.2
 for dy in (0,20,60,100,150,235):assert max_overlap(caps,[moved(q,y=-dy) for q in trays])<1e-6
 witnesses=[[i+1,k,round(max_overlap([moved(t,**delta)],tabs),7)] for i,t in enumerate(caps) for k,delta in [('left',{'x':-.3}),('right',{'x':.3}),('past_stop',{'y':.35})]]
 assert min(v for i,k,v in witnesses)>.05,witnesses
 qa[str(n)]={'drop_then_slide_tile_offset_overlap':vals,'measured_split_gaps_mm':gaps,'paddle_minimum_z_clearance_mm':round(Z-zmax,6),'location_witness_mm3':witnesses,'tested_drawer_translation_mm':[0,20,60,100,150,235]}
 print(n,'bay short-slide test pass; samples',len(vals),flush=True)
def store(name,shapes,notes):
 q=shapes[0] if len(shapes)==1 else Part.makeCompound(shapes)
 f=out/(name+'.step');q.exportStep(str(f));ensure_mm(f,q)
 s=Part.read(str(f)); assert s.isValid() and len(s.Solids)==len(shapes) and abs(s.Volume-q.Volume)<.02
 qa['models'][name]={'file':f.name,'nSolids':len(s.Solids),'bounds':coords(s),'volume_mm3':round(s.Volume,3),'sha256':hashlib.sha256(f.read_bytes()).hexdigest(),'note':notes}
 print(name,coords(s),len(s.Solids),flush=True)
def print_pose(q):
 q=q.copy();q.rotate(V(0,0,Z+THICKNESS/2),V(1,0,0),180)
 bb=coords(q);return moved(q,x=-bb[0],y=-bb[2],z=-bb[4])
store('Repeating_Short_Slot_Top_Cover',[print_pose(tile)],'每格同一片，光面贴床、滑槽朝上。')
for n,assy,stem in [(2,double,'Two_Bay_Short_Slot_Covers_Assembly'),(3,three,'Three_Bay_Short_Slot_Covers_Assembly')]:
 stack=[moved(q,x=AXIAL_PITCH*i) for q in (tray,tile) for i in range(n)]
 store(stem,assy.Solids+stack,f'{n} 格用同一件，任一中侧板都由相邻盖板各占半边。')
(out/'fit.json').write_text(json.dumps(qa,ensure_ascii=False,indent=2)+'\n')
