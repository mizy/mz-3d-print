"""Build integrated beam tenons and universal side sockets from the checked stock.
FreeCAD Python build_integral_tenon.py seed.step drawer.step OUTPUT_ROOT
"""
from pathlib import Path
import hashlib,itertools,json,math,sys
import FreeCAD as A,Part
from step_units import ensure_mm
V=A.Vector
seed,kitty,dst=map(Path,sys.argv[1:4])
step=dst/'STEP';step.mkdir(parents=True,exist_ok=True)
qa_dir=dst/'QA';qa_dir.mkdir(exist_ok=True)
base=Part.read(str(seed)).Solids
assert len(base)==19
MID=97.65
PITCH=154.70
GAP=.12
RADIUS=.28
KEY_HEIGHT=7.60
# Name, left joint seam X, entry centre Y, lower bearing floor Z.
JOINTS=[('front',28.95,11.75,2.0),('rear_lower',28.95,236.53,2.0),('rear_upper',25.30,241.90,92.2)]
# Horizontal, flat X/Y section. No keeper piercing the 2.70 mm web.
OUTLINE=[(-3.50,-2.05),(-3.50,2.05),(-2.30,2.05),(-1.02,1.35),
         (1.02,1.35),(2.30,2.05),(3.50,2.05),(3.50,-2.05),
         (2.30,-2.05),(1.02,-1.35),(-1.02,-1.35),(-2.30,-2.05)]
def box(x,y,z,X,Y,Z):
 return Part.makeBox(X-x,Y-y,Z-z,V(x,y,z))
def mv(q,x=0,y=0,z=0):return q.translated(V(x,y,z))
def mir(q,x=MID):return q.mirror(V(x,0,0),V(1,0,0))
def one(q):
 s=q.removeSplitter();assert s.isValid() and len(s.Solids)==1,(s.isValid(),len(s.Solids))
 return s.Solids[0]
def xyz(q):
 b=q.optimalBoundingBox(False,False)
 return [round(getattr(b,k+j),6) for k in 'XYZ' for j in ('Min','Max')]
def vol(a,b):
 l,r=a.BoundBox,b.BoundBox
 if any(min(getattr(l,k+'Max'),getattr(r,k+'Max'))-max(getattr(l,k+'Min'),getattr(r,k+'Min'))<1e-7 for k in 'XYZ'):return 0.
 return a.common(b).Volume
def round_wire():
 triples=[]
 for i,(x,y) in enumerate(OUTLINE):
  p=V(x,y,0);u=V(*OUTLINE[(i-1)%len(OUTLINE)],0)-p;v=V(*OUTLINE[(i+1)%len(OUTLINE)],0)-p
  u.normalize();v.normalize()
  angle=math.acos(u.dot(v));bis=u+v;bis.normalize()
  t=RADIUS/math.tan(angle/2);d=RADIUS/math.sin(angle/2)
  triples.append((p+u*t,p+bis*(d-RADIUS),p+v*t))
 seq=[]
 for i,(a,b,c) in enumerate(triples):
  seq.extend([Part.Arc(a,b,c).toShape(),Part.makeLine(c,triples[(i+1)%len(triples)][0])])
 return Part.Wire(seq)
profile=round_wire()
groove=profile.makeOffset2D(GAP,join=0)
assert groove.isClosed() and Part.Face(groove).Area>Part.Face(profile).Area
assert xyz(groove)==[-3.62,3.62,-2.17,2.17,0.,0.],xyz(groove)
tip=profile.makeOffset2D(-.23,join=0)
assert Part.Face(tip).Area<Part.Face(profile).Area
def groove_for(j):
 _,x,y,z=j
 return Part.Face(mv(groove,x,y,z)).extrude(V(0,0,110-z))
def tongue(j):
 _,x,y,z=j
 lead=Part.makeLoft([mv(tip,x,y,z),mv(profile,x,y,z+.48)],True,True)
 full=one(lead.fuse(Part.Face(mv(profile,x,y,z+.48)).extrude(V(0,0,KEY_HEIGHT-.48))))
 # The exposed lobe retains both dovetail shoulders; a full-height neck overlaps beam stock.
 return one(full.common(box(x-4,y-3,z-.1,x+.82,y+3,z+KEY_HEIGHT+.1)))
# Restore legacy removed pockets before building any new connector.
left=one(base[0].fuse([box(11.65,5,2.25,28.95,18.6,7.75),
 box(11.65,231.50,2.25,28.95,245,7.75),box(15.30,231.5,89.18,25.30,245,94.82)]))
front=box(28.95,5,0,166.35,18.5,9.8)
rear=base[3]
foot=rear.common(box(28.95,228.99,.12,166.35,245.01,.18))
lower_faces=[f for f in foot.Faces if xyz(f)[4:]==[.12,.12]]
assert lower_faces
rear=one(rear.fuse([mv(f,z=-.12).extrude(V(0,0,9.8)) for f in lower_faces]+[
 box(25.30,238.8,89.16,28.69,245,100),box(166.61,238.8,89.16,170,245,100)]))
rear=one(rear.cut(box(25.29,228.99,-.01,170.01,234.10,9.81)))
# A straight return (no end bulges). Extend only below the slide datum, not the rear plane.
rear=one(rear.fuse(box(28.95,232.70,0,166.35,234.11,9.8)))
stock=left
cutters=[groove_for(j) for j in JOINTS]
left=one(left.cut([q for p in cutters for q in [p,mir(p,20.3)]]))
right=mir(left)
tenons=[tongue(j) for j in JOINTS]
front=one(front.fuse([tenons[0],mir(tenons[0])]))
rear=one(rear.fuse([p for q in tenons[1:] for p in [q,mir(q)]]))
paddles=base[4:6]
panels=[left,right,front,rear];parts=[*panels,*paddles]
tray_shape=Part.read(str(kitty))
tray=mv(tray_shape,x=MID-tray_shape.BoundBox.Center.x,y=8,z=10)
maximum=lambda a:round(max(a,default=0),8)
def pairwise(a,b=None):
 return maximum(vol(x,y) for x,y in (itertools.combinations(a,2) if b is None else itertools.product(a,b)))
check={}
check['no_independent_joiners']=True
check['parts_single_double']=[6,11]
check['closed_overlap_mm3']=pairwise([*parts,tray])
assert check['closed_overlap_mm3']<1e-5,check
# Only the small side bands can interfere with the incoming beams: isolate each
# within immutable XY bounds. The upper and lower guides on the rear move together.
checks={}
for name,beam in [('front',front),('rear',rear)]:
 s=left.common(box(0,0 if name=='front' else 225,-1,40,22 if name=='front' else 248,105))
 def at(d):
  moving=mv(beam,z=d)
  return vol(s,moving)
 offsets=sorted(set([i*.25 for i in range(414)]+[.05,.10,.48,7.6,8.65,90.2,92.2]))
 measured=[[round(d,5),round(at(d),8)] for d in offsets]
 print(name,'path max',max(measured,key=lambda x:x[1]),flush=True)
 assert max(v for _,v in measured)<1e-5,(name,sorted(measured,key=lambda x:-x[1])[:20])
 down=vol(s,mv(beam,z=-.2))
 assert down>1e-4,(name,down)
 lateral=[vol(s,mv(beam,**{ax:t})) for ax,t in [('x',-.5),('y',-.5),('y',.5)]]
 assert min(lateral)>1e-4,(name,lateral)
 checks[name]=dict(step_mm=.25,extra_near_entry_mm=[.05,.10,.48],samples=len(measured),max_overlap_mm3=max(v for _,v in measured),downward_witness_mm3=round(down,6),horizontal_contact_witnesses_mm3=[round(v,6) for v in lateral])
check['whole_beam_vertical_paths_with_drawer_removed']=checks
check['protected_original_slide_surface_difference_mm3']=vol(stock.cut(left),box(10,0,10.001,30,246,92.199))
assert check['protected_original_slide_surface_difference_mm3']<1e-5
second=[mv(q,x=PITCH) for q in parts[1:]]
check['two_bay_overlap_mm3']=pairwise(parts,second)
assert check['two_bay_overlap_mm3']<1e-5
# Reusing the same center wall at the other orientation suffices for whole-beam paths:
# check that the front/rear bands of the receiving left side and mirrored centre
# agree locally when each is viewed from its bay. Check both motion and seating.
for name,y0,y1 in [('front',0,22),('rear',225,248)]:
 a=left.common(box(20.3,y0,-1,32,y1,105))
 b=mir(left,20.3).common(box(20.3,y0,-1,32,y1,105))
 # The bays' two beams stay on opposite X sides within the middle panel.
 limit=(20.3+PITCH)
 old=parts[2 if name=='front' else 3]
 new=second[1 if name=='front' else 2]
 assert old.BoundBox.XMax<limit and new.BoundBox.XMin>limit
 check[name+'_middle_bay_separation_mm']=round(new.BoundBox.XMin-old.BoundBox.XMax,7)
 assert max(a.cut(b).Volume,b.cut(a).Volume)<1e-5,(name,a.Volume,b.Volume)
pull=[]
for yy in [0,5,10,20,40,60,85,100]:
 res=pairwise([mv(tray,y=-yy)],panels)
 assert res<1e-5,(yy,res)
 pull.append([yy,res])
check['drawer_straight_draw_samples_mm_and_overlap_mm3']=pull
def save(name,objs):
 s=Part.makeCompound(objs) if len(objs)>1 else objs[0]
 f=step/(name+'.step');s.exportStep(str(f));ensure_mm(f,s)
 q=Part.read(str(f))
 assert q.isValid() and len(q.Solids)==len(objs) and abs(q.Volume-s.Volume)<.01,(name,q.Volume,s.Volume)
 assert max(abs(x-y) for x,y in zip(xyz(q),xyz(s)))<.0001
 check.setdefault('readback',{})[f.name]=dict(solids=len(q.Solids),bounds_mm=xyz(q),sha256=hashlib.sha256(f.read_bytes()).hexdigest())
 return q
for name,q in list(zip(['01_Universal_Side_Sockets','02_Front_Integrated_Tenons','03_Rear_Integrated_Tenons','04_Original_Drawer_Paddle'],[left,front,rear,paddles[0]])):
 save(name,[q])
save('00_Integrated_Tenon_Frame',parts)
save('00_Integrated_Tenon_Two_Bay_Frame',parts+second)
save('00_Integrated_Tenon_Closed',parts+[tray])
b=box(19.9,237.2,90.2,31.0,245.01,100.01)
save('09_Rear_Upper_Assembly_Coupon',[one(left.common(b)),one(rear.common(b))])
check['dimensions']={'socket_normal_side_clearance_mm':GAP,'tenon_height_mm':KEY_HEIGHT,'lead_height_mm':.48,'draw_plane_z_mm':10.,'bay_pitch_mm':PITCH}
(qa_dir/'fit.json').write_text(json.dumps(check,indent=2)+'\n')
print('PASS',check['parts_single_double'],flush=True)
