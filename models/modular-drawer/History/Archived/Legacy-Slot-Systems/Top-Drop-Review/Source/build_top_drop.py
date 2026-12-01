"""Build top-entry blind double-dovetail review STEP from the original chassis.
FreeCAD Python build_top_drop.py Frame.step Kitty.step OUTPUT_ROOT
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
def key_for(j):
 _,x,y,z=j
 lead=Part.makeLoft([mv(tip,x,y,z),mv(profile,x,y,z+.48)],True,True)
 solid=Part.Face(mv(profile,x,y,z+.48)).extrude(V(0,0,KEY_HEIGHT-.48))
 # Shallow open-ended extraction ledge at one wide lobe, not a through-hole.
 ledge=box(x+2.26,y-1.30,z+KEY_HEIGHT-.65,x+3.65,y+1.30,z+KEY_HEIGHT+.1)
 return one(lead.fuse(solid).cut(ledge))
def service(j):
 _,x,y,z=j
 return box(x+3.40,y-1.04,z+KEY_HEIGHT-.41,x+4.56,y+1.04,z+KEY_HEIGHT+1.20)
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
stock=[left,front,rear]
cuts=[groove_for(j) for j in JOINTS]
ledges=[service(j) for j in JOINTS]
left=one(left.cut([p for q in cuts+ledges for p in [q,mir(q,20.3)]]))
assert vol(stock[0].cut(left),box(10,0,10.001,30,246,92.199))<1e-5
right=mir(left)
front=one(front.cut([q for p in [cuts[0],ledges[0]] for q in [p,mir(p)]]))
rear=one(rear.cut([q for p in cuts[1:]+ledges[1:] for q in [p,mir(p)]]))
keys=[q for j in JOINTS for k in (key_for(j),) for q in [k,mir(k)]]
panels=[left,right,front,rear];paddles=base[4:6]
tray=mv(Part.read(str(kitty)),x=26.15,y=8,z=10)
parts=[*panels,*paddles,*keys]
check={}
ref=keys[0]
identity=[]
for i,k in enumerate(keys):
 _,x,y,z=JOINTS[i//2]
 a=mv(ref,x-28.95,y-11.75,z-2.)
 if i%2:
  a.rotate(V(x,y,z),V(0,0,1),180.)
  a=mv(a,2*MID-2*x)
 diff=max(a.cut(k).Volume,k.cut(a).Volume)
 assert diff<1e-5,(i,diff)
 identity.append(round(diff,8))
check['same_key_using_only_translation_and_Z_half_turn_mm3']=identity
def maximum(rows):return round(max(rows,default=0),8)
check['base_stock_mm3']=[round(q.Volume,5) for q in stock]
check['final_panels_mm3']=[round(q.Volume,5) for q in [left,front,rear]]
check['fit_nominal_gap_normal_per_side_mm']=GAP
check['continuous_insertion_and_removal_sweeps']={}
for i,k in enumerate(keys):
 j=JOINTS[i//2];name,x,y,z=j;x=x if i%2==0 else 2*MID-x
 # True swept union envelope: full cross section from the seated datum upward.
 sweep=Part.Face(mv(profile,x,y,z)).extrude(V(0,0,111-z))
 other=[p for p in parts if p is not k]
 ov=maximum(vol(sweep,q) for q in other)
 assert ov<1e-5,(j,i,ov)
 tray_ov=vol(sweep,tray) # keys must be serviced with the tray removed if this overlaps.
 seated=vol(k,tray);assert seated<1e-6
 down=[round(vol(mv(k,z=-.20),p),6) for p in panels]
 assert sum(v>1e-4 for v in down)>=2,(j,i,down)
 beam=panels[2] if i<2 else panels[3]
 witness=[round(vol(k,mv(beam,**{axis:v})),7) for axis,v in [('x',.50),('x',-.50),('y',.50),('y',-.50)]]
 assert min(witness)>1e-5,(j,i,witness)
 check['continuous_insertion_and_removal_sweeps'][f'{name}_'+('left' if i%2==0 else 'right')]=dict(max_overlap_mm3=ov,closed_drawer_path_overlap_mm3=round(tray_ov,6),seated_overlap_mm3=round(seated,6),downward_block_per_panel_mm3=down,horizontal_blocking_witness_mm3=witness)
check['all_closed_pair_overlap_mm3']=maximum(vol(a,b) for a,b in itertools.combinations([*parts,tray],2))
assert check['all_closed_pair_overlap_mm3']<1e-5,check
opening=[]
for dy in (0,5,10,20,40,60,85,100):
 moving=mv(tray,y=-dy)
 overlaps=[vol(moving,p) for p in [*panels,*keys]]
 opening.append([dy,maximum(overlaps)])
assert max(x[1] for x in opening)<1e-5,opening
check['frame_tray_straight_pull_sample_mm_and_overlap_mm3']=opening
add=[mv(q,x=PITCH) for q in parts[1:]]
check['shared_middle_cross_overlap_mm3']=maximum(vol(a,b) for a in parts for b in add)
assert check['shared_middle_cross_overlap_mm3']<1e-5
check['shared_middle_new_key_insertion_overlap_mm3']=maximum(
 vol(Part.Face(mv(profile,x+PITCH,y,z)).extrude(V(0,0,111-z)),q) for _,x,y,z in JOINTS for q in parts)
assert check['shared_middle_new_key_insertion_overlap_mm3']<1e-5
def save(name,p):
 s=Part.makeCompound(p) if len(p)>1 else p[0]
 f=step/(name+'.step');s.exportStep(str(f));ensure_mm(f,s)
 read=Part.read(str(f));assert read.isValid() and len(read.Solids)==len(p)
 assert abs(read.Volume-s.Volume)<.01 and max(abs(a-b) for a,b in zip(xyz(s),xyz(read)))<.0001
 check.setdefault('step_readback',{})[f.name]=dict(solids=len(p),bounds_mm=xyz(read),sha256=hashlib.sha256(f.read_bytes()).hexdigest())
 return read
for name,q in zip(('01_Universal_Side_Panel','02_Front_Beam','03_Rear_Board','04_Original_Drawer_Paddle','05_Top_Drop_Key'),[left,front,rear,paddles[0],keys[0]]):
 save(name,[q])
read=save('00_Top_Drop_Closed_Assembly',[*parts,tray])
assert maximum(vol(a,b) for a,b in itertools.combinations(read.Solids,2))<1e-5
save('00_Top_Drop_Frame',parts)
save('00_Top_Drop_Two_Bay_Frame',parts+add)
for name,ip,i,x,y,z in [('09_Rear_Upper_Coupon',3,4,25.30,241.9,92.2),('10_Front_Lower_Coupon',2,0,28.95,11.75,2),('11_Rear_Lower_Coupon',3,2,28.95,236.53,2)]:
 b=box(x-5.4,y-4.5,z-1.95,x+7.2,245.01 if i==2 else y+4.5,9.8 if i==2 else z+8.17)
 save(name,[one(panels[0].common(b)),one(panels[ip].common(b)),keys[i]])
# Nominal alignment with the currently published local lower two-bay STEP.
if len(sys.argv)>4:
 lower=Part.read(sys.argv[4]).Solids
 check['existing_lower_nominal_stack_overlap_mm3']=[maximum(vol(mv(p,x=dx,z=100),s) for p in parts for s in lower) for dx in (0,PITCH)]
 assert max(check['existing_lower_nominal_stack_overlap_mm3'])<1e-5
check['sleeve_dimensions_mm']={'key XY':[7.,4.1],'key height':KEY_HEIGHT,'solid waist':2.7,'outline fillet radius':RADIUS,'blind floor thickness lower':2.,'key entry lead height':.48,'rear lower lip inside Y':232.7,'rear outside Y':245.,'rear drawer running gap':.8,'slide height Z':10.}
(qa_dir/'fit.json').write_text(json.dumps(check,indent=2)+'\n')
print(json.dumps(check,indent=2),flush=True)
