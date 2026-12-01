"""Parametric BRep: low-side, small honeycomb basket with integral Hello Kitty face.
Run with the archived naked drawer as positional seed; output is in print/local coordinates.
"""
import argparse, json, hashlib, math
from pathlib import Path
import FreeCAD as A, Part, Import
from step_units import ensure_mm

V=A.Vector
P=argparse.ArgumentParser()
P.add_argument('seed',type=Path)
P.add_argument('out',type=Path)
P.add_argument('--width',type=float,default=143.0)
P.add_argument('--guide-width',type=float,default=144.7)
P.add_argument('--side-height',type=float,default=74.)
P.add_argument('--center-height',type=float,default=45.0)
P.add_argument('--art-scale',type=float,default=1.0)
p=P.parse_args()
X=p.width; oldX=144.10; d=oldX-X
assert 142<X<=oldX and X<p.guide_width
assert 66<p.side_height<82 and .6<=p.art_scale<=1.02
LY,LZ=230.,86.
floor=2.8
center=X/2
def solid(s):
    z=s.removeSplitter()
    assert z.isValid() and len(z.Solids)==1,(z.isValid(),len(z.Solids))
    return z.Solids[0]
def box(x,y,z,u,v,w):
    return Part.makeBox(u-x,v-y,w-z,V(x,y,z))
def bb(s):
    b=s.optimalBoundingBox(False,False)
    return [round(getattr(b,a+k),6) for a in 'XYZ' for k in ('Min','Max')]
def export(s,path,label):
    path.parent.mkdir(parents=True,exist_ok=True)
    doc=A.newDocument('Basket')
    o=doc.addObject('Part::Feature','Drawer')
    o.Label=label;o.Shape=s;doc.recompute()
    Import.export([o],str(path)); A.closeDocument(doc.Name); ensure_mm(path,s)
    q=solid(Part.read(str(path)))
    assert abs(q.Volume-s.Volume)<.002 and bb(q)==bb(s)
    return q
def cell(a,b,w,h,k):
    u,v=w/2,h/2
    return [(a,b-v),(a+u,b-k),(a+u,b+k),(a,b+v),(a-u,b+k),(a-u,b-k)]
def polygon(vs):
    return Part.Face(Part.makePolygon(vs+[vs[0]]))
def side_cut(x,y,z,hole):
    return polygon([V(x,a,b) for a,b in cell(y,z,*hole)]).extrude(V(1.6,0,0))
def wall_cut(x,y,z,hole):
    return polygon([V(a,y,b) for a,b in cell(x,z,*hole)]).extrude(V(0,4.6,0))

old=solid(Part.read(str(p.seed)))
assert bb(old)==[0.,oldX,0.,LY,0.,LZ],bb(old)
assert len(old.Faces)<600,'Use the naked V18 reference, not a perforated or relief derivative.'
# Remove a central slab in the straight roof of the original notch; translate
# the right half. This preserves analytic radii and wall dimensions,
# unlike rescaling the whole existing solid in X.
mid=oldX/2
if d>1e-8:
    a=old.common(box(-1,-1,-1,mid-d/2,231,87))
    b=old.common(box(mid+d/2,-1,-1,oldX+1,231,87)).translated(V(-d,0,0))
    blank=solid(a.fuse(b))
else:
    blank=old
assert bb(blank)==[0.,X,0.,LY,0.,LZ],bb(blank)
# Preserve exterior floor geometry and original wall profiles, add only the
# approved 0.2 mm cap inside the existing 2.6 mm floor.
cap=box(.91,1.,2.55,X-.91,229.,floor)
plain=solid(blank.fuse(cap).cut(box(-1,2.70001,p.side_height,X+1,229.03999,87)))
print('blank formed',bb(plain),len(plain.Faces),flush=True)
hole=(8.,11.,1.25)
old_max_side_tip=22.5+5*9.1+hole[1]/2
# Keep old hole size/pitch but remove rows that cannot retain 4 mm of 
# cap ligament at the new rim. The intact last row ends at 64.4 mm at 74.
side=[]
for row in range(6):
    z=22.5+row*9.1
    for col in range(20):
        y=26+col*11+(5.5 if row%2 else 0)
        if y-4<22 or y+4>208 or z+5.5>min(75.,p.side_height-4):continue
        if abs(y-115)<8.5:continue
        side.append((y,z))
ends={}
for n,maxx,nrows in [('front',44.5,5),('rear',66.,6)]:
    cs=[]
    for row in range(nrows):
        z=22.5+row*9.1
        for k in range(8):
            u=17+k*11+(5.5 if row%2 else 0)
            if u+4<=maxx and z+5.5<=74:
                cs += [(u,z),(X-u,z)]
    ends[n]=cs
cuts=[]
for y,z in side:
    cuts.extend([side_cut(-.25,y,z,hole),side_cut(X-1.35,y,z,hole)])
for n,y in [('front',-.4),('rear',227.)]:
    for x,z in ends[n]: cuts.append(wall_cut(x,y,z,hole))
brace=solid(plain.cut(Part.makeCompound(cuts)))
assert bb(brace)==[0.,X,0.,LY,0.,LZ]
assert all(not brace.isInside(V(x,y,z),1e-6,False) for x in (.48,X-.48) for y,z in side)
assert all(not brace.isInside(V(x,1.35 if f=='front' else 229.52,z),1e-6,False) for f,cs in ends.items() for x,z in cs)
# Witnesses stable side rim, continuous load floor and full rear stop edge.
for x in (.48,X-.48):
    for y in (12,113,218):
        assert brace.isInside(V(x,y,p.side_height-.12),1e-6,False)
        assert not brace.isInside(V(x,y,p.side_height+.12),1e-6,False)
for x in (9,center,X-9):
    assert brace.isInside(V(x,229.52,85.5),1e-6,False)
    assert not brace.isInside(V(x,115,2.805),1e-6,False)
    assert brace.isInside(V(x,115,2.795),1e-6,False)
print('honeycomb formed',len(brace.Faces),len(side),{n:len(cs) for n,cs in ends.items()},flush=True)

# Original vector construction, not a polygonal mesh and not an official asset.
# View direction is +Y, x increases to viewer-right. Cubic Bézier closed
# curves for head and bow, elliptic eye/nose and rounded whisker strokes.
def pv(x,z,y):
    return V(center+x*p.art_scale,y,p.center_height+z*p.art_scale)
def bez(start,curves,y,fac=1.,dx=0.,dz=0.):
    q=start;out=[]
    for cx,cz,dx2,dz2,x,z in curves:
        pts=[q,(cx,cz),(dx2,dz2),(x,z)]
        c=Part.BezierCurve();c.setPoles([pv(px*fac+dx,pz*fac+dz,y) for px,pz in pts])
        out.append(c.toShape());q=(x,z)
    return Part.Wire(out)
def head(y,fac=1.):
    return bez((0,-13.2),[
        (-10.6,-13.2,-19.8,-9.1,-19.8,-1.0),
        (-19.8,1.5,-19.4,3.6,-18.5,5.3),
        (-19.0,8.3,-20.9,13.5,-18.4,15.1),
        (-16.4,16.5,-11.5,12.8,-9.4,11.3),
        (-3.8,12.6,2.8,12.5,9.1,11.0),
        (11.9,12.9,16.4,16.8,18.2,15.1),
        (20.8,13.7,18.9,8.1,18.4,5.3),
        (19.5,3.4,19.8,1.,19.8,-1.0),
        (19.8,-9.1,10.6,-13.2,0,-13.2)
    ],y,fac)
def ellipse(x,z,rx,rz,y):
    # OCCT analytic ellipse. Give the axis basis in the face plane; if the
    # vertical radius is major, swap the input axis points.
    m=pv(x,z,y)
    if rx>=rz:
        a,b=pv(x+rx,z,y),pv(x,z+rz,y)
    else:
        a,b=pv(x,z+rz,y),pv(x+rx,z,y)
    return Part.Wire([Part.Ellipse(a,b,m).toShape()])
def capsule(a,b,w,y):
    dx,dz=b[0]-a[0],b[1]-a[1]; l=math.hypot(dx,dz); dx/=l; dz/=l
    nx,nz=-dz,dx;r=w/2
    al=pv(a[0]+nx*r,a[1]+nz*r,y); ar=pv(a[0]-nx*r,a[1]-nz*r,y)
    bl=pv(b[0]+nx*r,b[1]+nz*r,y); br=pv(b[0]-nx*r,b[1]-nz*r,y)
    at=pv(a[0]-dx*r,a[1]-dz*r,y); bt=pv(b[0]+dx*r,b[1]+dz*r,y)
    return Part.Wire([Part.makeLine(al,bl),Part.Arc(bl,bt,br).toShape(),Part.makeLine(br,ar),Part.Arc(ar,at,al).toShape()])
def slab(wire,start,end):
    return Part.Face(wire).extrude(V(0,end-start,0))
art=[]
# Two-height silhouette and facial features. All overlap the solid front
# center on their own and therefore are printable as one part.
art.append(slab(head(.10),.10,-.72))
outer=slab(head(-.62),-.62,-1.05)
inner=slab(head(-.55,.916),-.55,-1.12)
art.append(outer.cut(inner))
for x in [-8.3,8.3]:
    art.append(slab(ellipse(x,-2.9,1.44,2.05,-.62),-.62,-1.14))
art.append(slab(ellipse(0,-4.35,1.75,1.21,-.62),-.62,-1.02))
for k in [-1,1]:
    for a,b in [
        ((16.6,0.20),(23.15,1.90)),
        ((17.2,-2.8),(24.05,-2.80)),
        ((15.9,-5.6),(22.25,-7.65))
    ]:
        art.append(slab(capsule((a[0]*k,a[1]),(b[0]*k,b[1]),1.10,.10),.10,-1.05))
bow_l=bez((13.7,10.1),[
    (12.3,12.6,8.7,15.0,7.1,13.4),
    (5.8,12.2,6.2,8.1,7.3,6.8),
    (8.8,5.3,12.3,7.1,13.7,10.1)
],.10)
bow_r=bez((14.6,10.0),[
    (16.5,12.9,20.4,14.9,21.9,13.1),
    (23.2,11.5,22.8,8.0,21.8,6.5),
    (20.2,4.6,16.6,7.0,14.6,10.0)
],.10)
art.extend(slab(w,.10,-1.18) for w in (bow_l,bow_r))
art.append(slab(ellipse(14.1,10.,2.25,2.12,.10),.10,-1.40))
for j,t in enumerate(art):
    assert t.isValid() and len(t.Solids)==1,(j,t.isValid(),len(t.Solids))
art_max=1.4
s=solid(brace.fuse(art))
assert bb(s)==[0.,X,-art_max,LY,0.,LZ],bb(s)
solid_difference=s.common(box(-1,0,-1,X+1,231,87)).Volume-brace.Volume; print("behind front plane delta",solid_difference,flush=True); assert abs(solid_difference)<.03,solid_difference
destination=p.out
q=export(s,destination,'Hello Kitty relief integral to low-sided drawer, nominal 1.70 mm total travel gap')
stats=dict(
    seed_sha256=hashlib.sha256(p.seed.read_bytes()).hexdigest(),
    step_sha256=hashlib.sha256(destination.read_bytes()).hexdigest(),
    volume_mm3=round(q.Volume,6),relief_volume_mm3=round(q.Volume-brace.Volume,6),
    solid_count=len(q.Solids),axis_bounds_mm=bb(q),
    sliding_gap_total_mm=round(p.guide_width-X,6),sliding_gap_each_side_centered_mm=round((p.guide_width-X)/2,6),
    lateral_method='Aligned cut of narrow central slab, no scaling of guide sides or steps.',
    front_rear_wall_height_mm=LZ,side_height_mm=p.side_height,floor_thickness_mm=floor,
    housing_guide_width_mm=p.guide_width,front_relief_max_mm=art_max,
    art_height_mm=p.center_height,art_scale=p.art_scale,art_geometry='Original vectors; integral Bézier, ellipse and arc BRep; no separate pull.',
    side_holes_each=len(side),front_holes=len(ends['front']),rear_holes=len(ends['rear']),
    top_side_ligament_mm=round(p.side_height-max(z+5.5 for _,z in side),2),
    unrelieved_rear_datum_local_y_mm=LY, former_tallest_side_hole_tip_mm=old_max_side_tip,
    origin_offset_into_frame_mm=[97.65-center,8,10],
    verified='STEP readback, one valid solid, relief substrate overlap only to 0.10 mm behind front plane, intact 2.8 mm floor, closed witness on all holes and rim, full rear stop height. No slicing or printing.')
destination.with_suffix('.json').write_text(json.dumps(stats,indent=2,ensure_ascii=False)+'\n')
print(json.dumps(stats,indent=2,ensure_ascii=False),flush=True)
