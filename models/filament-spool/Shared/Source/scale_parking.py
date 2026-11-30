"""Editable analytic CAD features for 1.75 mm filament; dimensions in mm."""
from math import sqrt,atan2,degrees
import FreeCAD as A
import Part as P
V=A.Vector

def rect(x0,x1,y0,y1,h,z=0):
    return P.makeBox(x1-x0,y1-y0,h,V(x0,y0,z))

def cyl(r,h,x=0,y=0,z=0):
    return P.makeCylinder(r,h,V(x,y,z))

def poly(points,z,h):
    vs=[V(x,y,z) for x,y in points]
    return P.Face(P.makePolygon(vs+[vs[0]])).extrude(V(0,0,h))

def spin(s,a):
    q=s.copy();q.rotate(V(),V(0,0,1),a);return q

def rounded(x0,x1,y0,y1,h,r):
    s=rect(x0,x1,y0,y1,h)
    return s.makeFillet(r,[e for e in s.Edges if e.BoundBox.ZLength>h-.001])

def capsule(x0,x1,y,w,h,z):
    r=w/2
    return rect(x0+r,x1-r,y-r,y+r,h,z).fuse([cyl(r,h,x0+r,y,z),cyl(r,h,x1-r,y,z)]).removeSplitter()

def numeral(text,x,y,depth):
    glyphs=("abcdef","bc","abdeg","abcdg","bcfg","acdfg","acdefg","abc","abcdefg","abcdfg")
    w,h,pitch,stroke=1.9,3.2,2.5,.62
    for i,ch in enumerate(text):
        v=y+i*pitch
        for seg,u0,u1,v0,v1 in (
            ('a',h-stroke,h,0,w),('g',h/2-stroke/2,h/2+stroke/2,0,w),('d',0,stroke,0,w),
            ('b',h/2,h,w-stroke,w),('c',0,h/2,w-stroke,w),
            ('f',h/2,h,0,stroke),('e',0,h/2,0,stroke)):
            if seg in glyphs[int(ch)]:
                yield rect(x+u0-h/2,x+u1-h/2,v+v0,v+v1,depth+.1,-.1)

def restore_legacy_rim(shape,hand,f,light,old):
    """Fill the two old razor-thin channels by restoring the original rim profile locally.
    The independent round thread holes remain. No change to the inner bore or rolling face.
    """
    r=f['outer_radius'];h=f['rim_height'];ch=f['rim_outer_chamfer'];ri=r-light['rim_width']
    vs=[V(x,0,z) for x,z in [(ri,0),(r-ch,0),(r,ch),(r,h-ch),(r-ch,h),(ri,h)]]
    rim=P.Face(P.makePolygon(vs+[vs[0]])).revolve(V(),V(0,0,1),360)
    a=sqrt(f['line_hole_pitch_radius']**2-f['line_hole_offset']**2);b=f['line_hole_offset']
    sectors=[]; holes=[]
    for sx in (-1,1):
        for sy in (-1,1):
            x,y=(sx*a,sy*b) if hand=='wide' else (sx*b,sy*a)
            holes.append(cyl(f['line_hole_radius'],h+.2,x,y,-.1))
            if sx==old['selected_sx']:
                angle=degrees(atan2(y,x))
                ymin,ymax=(-4,13) if sy==1 else (-13,4)
                sectors.append(rim.common(spin(rect(94,101,ymin,ymax,h),angle)))
    out=shape
    for patch in sectors:
        patch=patch.cut(holes,1e-6)
        cand=out.fuse(patch,1e-6)
        print('restore:',patch.Volume,patch.isValid(),cand.isValid(),len(cand.Solids),flush=True)
        if not cand.isValid():
            cand=cand.removeSplitter()
        assert cand.isValid() and len(cand.Solids)==1
        out=cand
    out=out.removeSplitter()
    assert out.isValid() and len(out.Solids)==1
    return out

def apply(shape,p):
    z=p['flange_height']; half=p['pinch_width']/2
    guides=[]
    for a in [p['parking_phase_deg']+90*i for i in range(4)]:
        pad=rounded(86.4,97.6,-9.5,9.5,z,1.6)
        pupil=cyl(1.6,z+.2,92,-5,-.1)
        mid=poly([(90.4,-5),(93.6,-5),(93.3,-2),(92+half,4.2),(92-half,4.2),(90.7,-2)],-.1,z+.2)
        tip=cyl(half,z+.2,92,4.2,-.1)
        guides.append((spin(pad,a),spin(pupil.fuse([mid,tip]).removeSplitter(),a)))
    xa,xb=p['window_ends']; w=p['window_width']; ph=p['scale_pad_height']
    frame=rounded(43.8,97.2,-5.5,15,ph,1.4)
    slot=capsule(xa,xb,0,w,ph+.2,-.1)
    engraves=[];marks={}
    for m in p['tick_grams']:
        radius=sqrt(p['core_radius']**2+(m/p['full_mass'])*(p['full_radius']**2-p['core_radius']**2))
        assert xa+w/2<radius<xb-w/2 or m==p['full_mass']
        assert radius+1.6<97.2 and radius<xb
        marks[m]=round(radius,4)
        depth=p['engrave_depth']
        engraves.append(rect(radius-.33,radius+.33,w/2,4.3,depth+.1,-.1))
        engraves.extend(numeral(str(m),radius,4.8,depth))
    sa=p['window_angle_deg']
    full=shape.fuse([g[0] for g in guides]+[spin(frame,sa)]).removeSplitter()
    # Join touching numeral segments before subtraction so exterior grooves read as glyphs.
    et=engraves[0].fuse(engraves[1:]).removeSplitter()
    slots=[g[1] for g in guides]
    out=full.cut(slots+[spin(slot,sa),spin(et,sa)]).removeSplitter()
    assert out.isValid() and len(out.Solids)==1
    assert all(out.common(g).Volume<1e-5 for g in slots)
    return out,marks
