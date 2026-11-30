"""No-cam drawer frame. Rebuild from the verified pre-cam rear-slot chassis.
Usage: FreeCAD Python build_slot_frame.py BASE_STEP KITTY_STEP OUTPUT_ROOT
"""
from pathlib import Path
from itertools import combinations
import hashlib,json,sys,shutil
import FreeCAD as A,Part
from step_units import ensure_mm
V=A.Vector
src=Path(sys.argv[1]); kitty=Path(sys.argv[2]); root=Path(sys.argv[3]); dest=root/'STEP'
dest.mkdir(parents=True,exist_ok=True);(root/'QA').mkdir(exist_ok=True)
base=Part.read(str(src)).Solids
assert len(base)==19
MID=97.65
PITCH=154.70
GAP=.10  # nominal PER FACE along local X and Z, separate from drawer clearance
KEY_LENGTH=5.36
KEY_SETBACK=.14
SLOT_END=5.65
RANGES=[('front',28.95,5,4.8,1,-1),('rear_low',28.95,234.10,4.8,1,-1),('rear_high',25.3,245,95,-1,-1)]
def box(x,y,z,x1,y1,z1):return Part.makeBox(x1-x,y1-y,z1-z,V(x,y,z))
def xyz(q):
 b=q.optimalBoundingBox(False,False);return [round(getattr(b,k+j),6) for k in 'XYZ' for j in ('Min','Max')]
def volume(a,b):
 p,q=a.BoundBox,b.BoundBox
 if any(min(getattr(p,k+'Max'),getattr(q,k+'Max'))-max(getattr(p,k+'Min'),getattr(q,k+'Min'))<1e-7 for k in 'XYZ'):return 0.
 return a.common(b).Volume
def one(q):
 s=q.removeSplitter()
 assert s.isValid() and len(s.Solids)==1,(s.isValid(),len(s.Solids))
 return s.Solids[0]
def mirror(s,x=MID):return s.mirror(V(x,0,0),V(1,0,0))
def move(q,x=0,y=0,z=0):return q.translated(V(x,y,z))
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def polygon(points):
 verts=[V(*p) for p in points];return Part.makePolygon(verts+verts[:1])
def loft(ws):
 return Part.makeLoft(ws,True,True)
def rectwire(a,b,c,d,z):
 return polygon([(a,b,z),(c,b,z),(c,d,z),(a,d,z)])
def localrect(j,x,u,X,U,w):
 _,a,b,c,dy,dz=j; ys=sorted([b+dy*u,b+dy*U])
 return rectwire(a+x,ys[0],a+X,ys[1],c+dz*w)
def prism(j,pts,h0,h1):
 _,x,y,z,dy,dz=j
 return Part.Face(polygon([(x+a,y+dy*u,z+dz*(h0-5)) for a,u in pts])).extrude(V(0,0,dz*(h1-h0)))
def locbox(j,x,u,X,U,h0,h1):
 return prism(j,[(x,u),(X,u),(X,U),(x,U)],h0,h1)
def gate(j,seat=False):
 if seat:
  # Sliding clearance only: 0.15 mm per side in X and 0.18 mm per side in Y.
  return locbox(j,-1.40,.69,1.40,2.55,.54,4.92)
 stem=loft([localrect(j,-x,1.62-u,x,1.62+u,-5+h)
            for h,x,u in [(.98,1.25,.75),(4.38,1.25,.75),(4.82,1.04,.54)]])
 head=locbox(j,-2.95,.74,2.95,3.14,.14,1.23)
 return one(stem.fuse(head))
def head_cut(j):
 return locbox(j,-3.15,.54,3.15,3.34,-.30,1.38)
def service_cut(j):
 # A single wide open recess next to the head, reaching beneath its shoulder.
 return locbox(j,2.50,1.15,4.80,2.90,-.30,1.64)
def profile(j,u,pad=0.,lead=0.):
 _,a,b,c,dy,dz=j
 # Double dovetail, 45 degree working flanks; all six joints use this section.
 l=3.32+pad-lead; n=1.55+pad-lead; h=2.77+pad-lead
 coords=[(-l,-h),(-l,h),(-2.1,h),(-.88,n),(.88,n),(2.1,h),(l,h),(l,-h),(2.1,-h),(.88,-n),(-.88,-n),(-2.1,-h)]
 return polygon([(a+x,b+dy*u,c+dz*z) for x,z in coords])
def slot(j):
 return loft([profile(j,-.04,GAP),profile(j,SLOT_END,GAP)])
def key(j):
 tail,tip=KEY_SETBACK,KEY_SETBACK+KEY_LENGTH
 profile_solid=loft([profile(j,tail),profile(j,tip-.52),profile(j,tip,lead=.35)])
 return one(profile_solid.cut(gate(j,True)))
left=base[0]
side_fills=[box(11.65,5,2.25,28.95,18.6,7.75),box(11.65,231.50,2.25,28.95,245,7.75),box(15.30,231.5,89.18,25.30,245,94.82)]
# Fill only within known original slot envelopes; do not touch the original
# paddle bearing, underlying top/bottom stack interfaces or guide datums.
left=one(left.fuse(side_fills))
front=box(28.95,5,0,166.35,18.5,9.8)
rear=base[3]
# Restore the lower round bores using the footprint at the uncut underside.
foot=rear.common(box(28.95,228.99,.12,166.35,245.01,.18))
lower_faces=[f for f in foot.Faces if xyz(f)[4:]==[.12,.12]]
assert lower_faces
upfills=[box(25.30,238.8,89.16,28.69,245,100),box(166.61,238.8,89.16,170,245,100)]
rear=one(rear.fuse([move(f,z=-.12).extrude(V(0,0,9.8)) for f in lower_faces]+upfills))
# All round cam cuts, old upsloping cam ramps and old gate seats are removed.
# Back face remains at Y245; upper slots do not invade the tray's rear clearance.
leftcuts=[slot(j) for j in RANGES]+[mirror(slot(j),20.3) for j in RANGES]
leftcuts += [gate(j,True) for j in RANGES]+[mirror(gate(j,True),20.3) for j in RANGES]
leftcuts += [head_cut(j) for j in RANGES]+[mirror(head_cut(j),20.3) for j in RANGES]
leftcuts += [service_cut(j) for j in RANGES]+[mirror(service_cut(j),20.3) for j in RANGES]
# Open drop-in lead only on the inside approach to the rear lower slot.
j=RANGES[1]
approach=locbox(j,-3.47,-6.34,.02,-.015, -.3,7.89)
leftcuts += [approach,mirror(approach,20.3)]
left=one(left.cut(leftcuts))
front=one(front.cut([q for k in (slot(RANGES[0]),gate(RANGES[0],True),head_cut(RANGES[0]),service_cut(RANGES[0])) for q in (k,mirror(k))]))
rear=one(rear.cut([k for j in RANGES[1:] for k in (slot(j),mirror(slot(j)),gate(j,True),mirror(gate(j,True)),head_cut(j),mirror(head_cut(j)),service_cut(j),mirror(service_cut(j)))]))
# Old eccentric-cam stock left two projecting feet on the lower front edge.
# Trim the two feet to the existing middle return plane, not the return itself.
# Preserve the lower lip height, rear datum, and all slot/keeper bearing faces.
REAR_RETURN_Y=234.10
rear_before_cleanup=rear
old_feet_envelope=box(25.29,228.99,-.01,170.01,REAR_RETURN_Y,9.81)
rear=one(rear_before_cleanup.cut(old_feet_envelope))
rear_foot_trim=rear_before_cleanup.cut(rear)
assert 1670<rear_foot_trim.Volume<1710 and len(rear_foot_trim.Solids)==2
assert xyz(rear)==[25.3,170.,REAR_RETURN_Y,245.,0.,100.]
assert rear_foot_trim.common(box(25.29,238.79,-.01,170.01,245.01,100.01)).Volume<1e-7
assert abs(xyz(rear_foot_trim)[5]-9.8)<1e-6
new_return=[f for f in rear.Faces if xyz(f)[2:4]==[REAR_RETURN_Y,REAR_RETURN_Y]]
assert len(new_return)==1 and 1280<new_return[0].Area<137.4*9.8

right=mirror(left)
assert abs(xyz(rear)[3]-245)<1e-6
for q in (front,rear,left,right):
 for f in q.Faces:
  if isinstance(f.Surface,Part.Cylinder):
   cc=f.Surface.Center
   assert abs(f.Surface.Radius-4.28)>1e-5 and not (abs(cc.z-5)<1e-5 and abs(f.Surface.Radius-2.25)<1e-5),'Old cam or rod hole still present'

keys=[];gates=[]
for j in RANGES:
 k=key(j);g=gate(j);keys.extend([k,mirror(k)]);gates.extend([g,mirror(g)])
hardware=keys+gates
paddles=base[4:6]
parts=[left,right,front,rear,*paddles,*hardware]
ideal_gates=[q for j in RANGES for p in (gate(j),) for q in (p,mirror(p))]
rigid_parts=[*parts[:-6],*ideal_gates]
pair_max=max(volume(a,b) for a,b in combinations(rigid_parts,2))
press_contacts=[sum(volume(g,p) for p in parts[:4]) for g in gates]
assert max(press_contacts)<.001,press_contacts
assert pair_max<.001,pair_max
fmt=lambda q:round(q,7)
qa=dict(keeper_is_gravity_seated=True,keeper_head_recess_mm=.14,keeper_stem_fit_per_side_xz_section_mm=[.15,.18],keeper_nominal_locked_overlap_mm3=press_contacts,chassis_sha256=sha(src),slide_joints=6,same_key=True,same_gate=True,frame_static_overlap_mm3=fmt(pair_max),key_length_mm=KEY_LENGTH,key_setback_mm=KEY_SETBACK,slot_depth_mm=SLOT_END,slot_x_z_per_face_mm=GAP)
def cmp(a,b):
 return max(a.cut(b).Volume,b.cut(a).Volume)
# Rotations/reflections to canonical part; no alternate connectors needed.
def norm(q,j):
 _,x,y,z,dy,dz=j
 m=A.Matrix()
 m.A22=dy; m.A33=dz; m.A14=-x; m.A24=-dy*y; m.A34=-dz*z
 return q.transformGeometry(m)
assert max(cmp(norm(keys[i*2],j),norm(keys[0],RANGES[0])) for i,j in enumerate(RANGES))<.001
assert max(cmp(norm(gates[i*2],j),norm(gates[0],RANGES[0])) for i,j in enumerate(RANGES))<.001
qa['rear_foot_trim']=dict(removed_volume_mm3=fmt(rear_foot_trim.Volume),
    removed_body_count=len(rear_foot_trim.Solids),old_depth_mm=16.,new_depth_mm=10.9,
    inner_return_y_mm=REAR_RETURN_Y,outer_rear_y_mm=245.,
    rail_top_z_mm=10.,return_top_z_mm=9.8,active_slot_front_y_mm=245.-SLOT_END,
    remaining_y_to_active_slot_mm=fmt(245.-SLOT_END-REAR_RETURN_Y),
    old_face_count=len(rear_before_cleanup.Faces),new_face_count=len(rear.Faces))
qa['insertion']={}
for i,j in enumerate(RANGES):
 name,_,_,_,dy,dz=j
 rows=[]
 for u in (0,.05,.1,.2,.3,.5,.75,1,1.25,1.5,2,2.5,3,4,5,5.5,6,8,10):
  if i==1 and u>6: continue
  k=move(keys[i*2],y=-dy*u)
  g=move(ideal_gates[i*2],z=-dz*u)
  km=max(volume(k,p) for p in parts if p not in gates and p is not keys[i*2])
  gm=max(volume(g,p) for p in rigid_parts if p is not ideal_gates[i*2])
  rows.append([u,fmt(km),fmt(gm)])
 assert max(max(row[1:]) for row in rows)<.001,(name,rows)
 restraint=[fmt(volume(move(keys[i*2],y=-dy*d),gates[i*2])) for d in (0,.1,.2,.4,.8,1.2)]
 assert restraint[0]<.001 and max(restraint[3:])>.05,(name,restraint)
 beam=front if i==0 else rear
 load=[fmt(volume(move(beam,**{axis:d}),keys[i*2])) for axis,d in (('x',.5),('x',-.5),('z',.5),('z',-.5))]
 axial=[fmt(volume(move(beam,y=d),ideal_gates[i*2])) for d in (-.5,.5)]
 assert min(load+axial)>.001,(name,load,axial)
 # Ordinary tool clearance, not a snap or interference fit.
 tool=locbox(j,3.18,1.30,4.63,2.73,-.10,.62)
 assert max(volume(tool,q) for q in parts[:4])<.001
 qa.setdefault("pry_blade_probe_mm",{})[name]=[1.45,1.43,.72]
 qa['insertion'][name]=dict(samples_key_then_gate=rows,keeper_blocks_retraction=restraint,beam_restraint_probe=load,axial_beam_stop_witness_mm3=axial)
print('FRONT REAR FRAME',xyz(left),xyz(front),xyz(rear),[round(q.Volume,2) for q in parts],flush=True)
print('MOTION',qa,flush=True)
def save(name,parts):
 shape=Part.makeCompound(parts) if len(parts)>1 else parts[0]
 f=dest/f'{name}.step';shape.exportStep(str(f));ensure_mm(f,shape)
 chk=Part.read(str(f));assert chk.isValid() and len(chk.Solids)==len(parts)
 assert abs(chk.Volume-shape.Volume)<.01 and max(abs(x-y) for x,y in zip(xyz(chk),xyz(shape)))<1e-4
 return chk
for name,p in zip(['01_Universal_Side_Panel','02_Front_Beam','03_Rear_Board','04_Drawer_Stop_Paddle','05_Dovetail_Slide_Key','06_Transverse_Keeper'],[left,front,rear,paddles[0],keys[0],gates[0]]):
 save(name,[p])
bay=save('00_Slot_Frame_Assembly',parts)
# Center side remains shared across two bays. Exact same bare outer side panel.
frameadd=[move(p,x=PITCH) for p in parts[1:]]
right_rigid=[move(p,x=PITCH) for p in rigid_parts[1:]]
shared=max(volume(a,b) for a in rigid_parts for b in right_rigid);assert shared<.001,shared
travel_adj=[]
for i,j in enumerate(RANGES):
 _,_,_,_,dy,dz=j
 for u in (0,.2,.5,1,2,3,4,6,8,10):
  if i==1 and u>6: continue
  k=move(keys[2*i],x=PITCH,y=-dy*u); g=move(ideal_gates[2*i],x=PITCH,z=-dz*u)
  km=max(volume(k,p) for p in rigid_parts); gm=max(volume(g,p) for p in rigid_parts)
  assert max(km,gm)<.001,(i,u,km,gm)
  travel_adj.append([i,u,fmt(km),fmt(gm)])
qa["adjacent_bay_insert_samples"]=travel_adj
two=save('00_Two_Bay_Slot_Frame',parts+frameadd)
save('07_Right_Bay_Expansion',frameadd)
coupon=save('09_Upper_Rear_Fit_Coupon',[one(left.common(box(20.42,237.8,90.6,25.3,245,100))),one(rear.common(box(25.3,238.8,90.6,33.0,245,100))),keys[4],gates[4]])
save('10_Front_Lower_Fit_Coupon',[one(left.common(box(24.65,5,0,28.95,14.5,10))),one(front.common(box(28.95,5,0,36.0,14.5,9.8))),keys[0],gates[0]])
qa['two_bay_static_cross_overlap_mm3']=fmt(shared)
qa['frame_assembly_bounds_mm']=xyz(bay)
qa['two_bay_frame_bounds_mm']=xyz(two)
if kitty.is_file():
 basket=Part.read(str(kitty));assert basket.isValid() and len(basket.Solids)==1
 basket=move(basket.Solids[0],26.15,8,10)
 # Seat native origin at the established working slide datum.
 ab=xyz(basket);assert abs(ab[0]-26.15)<1e-4 and abs(ab[1]-169.15)<1e-4 and abs(ab[5]-96)<1e-4,ab
 shutil.copyfile(kitty,dest/'08_Hello_Kitty_Drawer.step')
 closed=save('00_Closed_Assembly',parts+[basket])
 rr=closed.Solids;drawer=rr[-1]
 paddle_i=(4,5)
 def rot(p,deg):
  a=p.copy();a.rotate(V(0,125,97.83),V(1,0,0),deg);return a
 zlow=ab[4]
 # Analytic broadphase: only fixed material at or above the floor contact
 # plane can penetrate; split these stationary shapes once, not at every pose.
 slab=box(9,-10,zlow,188,246,103)
 fixed=[]
 for k,q in enumerate(rr[:-1]):
  if k in paddle_i:continue
  if q.BoundBox.ZMax>zlow+1e-6:
   crop=q.common(slab)
   if crop.Volume>1e-7:fixed.append((k,crop))
 released=[rot(rr[k],90) for k in paddle_i]
 pa=[rr[k] for k in paddle_i]
 pz=min(q.BoundBox.ZMin for q in pa+released)
 rim=drawer.common(box(24,5.5,pz-.01,172,239,97))
 rows=[]
 for d in [0,1,5,10,25,40,70,85,95,100,104,105,107,110,111,111.25,111.5,112,115,120,125,150,175,200,220,240]:
  tray=move(drawer,y=-d);rim_pose=move(rim,y=-d)
  vals=[fmt(max((volume(tray,q) for _,q in fixed),default=0.)),*[fmt(volume(rim_pose,q)) for q in released],*[fmt(volume(rim_pose,q)) for q in pa]]
  assert max(vals[:3])<.001,(d,vals)
  rows.append([d,*vals])
 bound=[max(r[0] for r in rows if max(r[4:])<.001 and r[0]<113),min(r[0] for r in rows if min(r[4:])>.001)]
 assert bound[0]<bound[1] and 103<bound[1]<=112,(bound,rows)
 side_l=next(q for k,q in fixed if k==0); side_r=next(q for k,q in fixed if k==1)
 xL,xR=xyz(side_l)[1],xyz(side_r)[0]
 assert abs(xL-25.3)<1e-5 and abs(xR-170)<1e-5
 poses=[]
 for y in [0,13,50,100,150,220,236]:
  d=move(drawer,y=-y)
  left_clash=volume(move(d,x=-.85),side_l);right_clash=volume(move(d,x=.85),side_r)
  assert max(left_clash,right_clash)<.001,(y,left_clash,right_clash)
  poses.append([y,fmt(left_clash),fmt(right_clash)])
 qa.update(side_rim_z_mm=84,drawer_bounds_mm=ab,drawer_width_mm=143.0,slot_working_width_mm=144.7,drawer_total_side_clearance_mm=1.7,stop_contact_bracket_mm=bound,travel_samples=rows,guide_tangent_samples=poses,closed_assembly_bounds_mm=xyz(closed))
(root/'QA'/'slot-fit.json').write_text(json.dumps(qa,indent=2)+'\n')
print('PASS',flush=True)
