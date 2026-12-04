"""Build the light, openwork Chinese lattice variant sharing the standard divider."""
import json
from build import A,Part,V,ROOT,P,W,L,H,T,F,R,e,lo,hi,X,y0,common,make_divider,checked,fuse,border_front,engrave,save

def diamond(u,z,w,h,p,vector):
 a,b=w/2,h/2
 v=[p(u-a,z),p(u,z-b),p(u+a,z),p(u,z+b)]
 f=Part.Face(Part.makePolygon(v+[v[0]]))
 return f, f.extrude(vector)

def rails():
 # Two raised rails on either side, with a 45-degree lead-in / release.
 # These preserve the common 100-mm envelope without changing the divider cavity.
 for x,sign in ((lo,-1),(hi,1)):
  for z in (3.8,92.0):
   v=[V(x-.045*sign,6,z),V(x+e*sign,6,z+e+.045),
      V(x+e*sign,6,z+2.25),V(x-.045*sign,6,z+3.095)]
   yield Part.Face(Part.makePolygon(v+[v[0]])).extrude(V(0,L-12,0))

def layout(ys):
 p=P['lattice']
 a,b=p['hole_width'],p['hole_height']
 assert b>=a and min(a,b)>0
 pitch=p['pitch']
 side=[]
 for row,z in enumerate(p['side_rows']):
  for i in range(14):
   u=15+i*pitch+(row%2)*pitch/2
   if u-a/2<8 or u+a/2>L-8: continue
   # The lower four rows leave a solid vertical spine behind every divider station.
   if z-b/2<=H*.43 and any(abs(u-y)<a/2+4.7 for y in ys): continue
   side.append((u,z))
 # Two mirrored lower-front flower-window panels flank a solid center spine.
 front=[(sgn*u,z) for sgn in (-1,1) for row,z in enumerate(p['front_rows'])
        for u in ((13,29) if row%2==0 else (8.5,24.5))]
 return front,side

def build_lattice():
 base,div,ys,slot,inner=make_divider(common())
 base,mark=engrave(base,L,T)
 solid=fuse(base,[border_front(),*rails()])
 front,side=layout(ys)
 p=P['lattice']; a,b=p['hole_width'],p['hole_height']
 assert all(z-b/2>F+5 and z+b/2<H-9 for _,z in side)
 cutters=[]
 for x,sign in ((lo,-1),(hi,1)):
  cutters+= [diamond(u,z,a,b,lambda y,k:V(x+sign*(e+.1),y,k),V(-sign*(T+e+.2),0,0))[1] for u,z in side]
 cutters += [diamond(u,z,a,b,lambda x,k:V(x,-.1,k),V(0,y0+T+.2,0))[1] for u,z in front]
 # Check nearest openings on one planar side / front, not just pitch in X or Z.
 lig=999
 for coords in (front,side):
  fs=[diamond(u,z,a,b,lambda x,y:V(x,y,0),V(0,0,1))[0] for u,z in coords]
  for i,(u,z) in enumerate(coords):
   for j,(v,w) in enumerate(coords[:i]):
    if abs(u-v)<2*a and abs(z-w)<2*b:
     lig=min(lig,fs[i].distToShape(fs[j])[0])
 assert lig>=p['minimum_ligament'],lig
 q=checked(solid.cut(cutters).removeSplitter())
 amount=solid.Volume-q.Volume
 assert amount>6000
 keep=Part.makeBox(W+2,L+2,F,V(-W/2-1,-1,0))
 assert abs(q.common(keep).Volume-base.common(keep).Volume)<.001
 for y in ys:
  for dz in (0,4,10,25,44):
   d=div.copy()
   d.translate(V(0,y,dz))
   assert q.common(d).Volume<1e-7,(y,dz)
 r=save('L_Lattice_Snack_Bin.step',q)
 assert all(abs(a-b)<.002 for a,b in zip(r['bounds'],(W,L,H)))
 seated=div.copy()
 seated.translate(V(0,round(ys[2],3),0))
 assert q.common(seated).Volume<1e-7
 m=save('L_Lattice_Assembly_REFERENCE.step',Part.makeCompound([q,seated]))
 area=a*b/2*(2*len(side)+len(front))
 return r,m,mark,dict(holes_per_side=len(side),holes_front=len(front),
    opening_width_mm=a,opening_height_mm=b,min_hole_to_hole_ligament_mm=round(lig,3),
    roof_angle_from_horizontal_deg=round(__import__('math').degrees(__import__('math').atan(b/a)),2),
    open_area_mm2=round(area,2),cut_volume_mm3=round(amount,3),floor_closed=True,
    divider_insert_poses=25,divider_overlap_mm3=0,
    estimated_saved_petg_g_vs_solid_parent=round(amount*.00126,1))

def main():
 f=ROOT/'QA'/'geometry.json'
 audit=json.loads(f.read_text())
 audit['L'],audit['Lset'],audit['rear_signature']['L'],audit['lattice']=build_lattice()
 f.write_text(json.dumps(audit,ensure_ascii=False,indent=2)+'\n')
 print(audit['lattice'])
if __name__=='__main__':main()
