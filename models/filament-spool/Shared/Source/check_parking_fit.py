"""Check rigid filament insertion, wedge contact and release on the four real STEP parts."""
from math import atan,cos,degrees,radians,sin,sqrt
from pathlib import Path
import argparse,hashlib,json
import FreeCAD as App
import Part
V=App.Vector

def probe(shape,angle,diameter,feed,z,h):
    """Rigid filament swept along the through-axis, sampled side to side."""
    s=Part.makeCylinder(diameter/2,h,V(92,feed,z))
    s.rotate(V(),V(0,0,1),angle)
    return max(0.,shape.common(s).Volume)

def run(root):
    cfg=json.loads((root/'Shared/Source/scale_parking.json').read_text())
    h=cfg['flange_height']
    slope=(1.30-cfg['pinch_width']/2)/6.2
    report={'method':'Exact STEP Boolean intersections, rigid cylindrical filament; reverse path shares the same clearance. No friction or material model.',
            'taper_half_angle_deg':round(degrees(atan(slope)),3),
            'filament_diameters_mm':[1.70,1.75,1.80],
            'motions':{},'matches':{}}
    for b in ['Chanel','LV']:
        qa=json.loads((root/b/'Latest'/f'{b}_CAD_Check.json').read_text())
        for hand,record in qa['parts'].items():
            f=root/b/'Latest'/record['file']
            file_hash=hashlib.sha256(f.read_bytes()).hexdigest()
            assert file_hash==record['sha256']
            body=Part.read(str(f)); assert body.isValid() and len(body.Solids)==1
            center=body.BoundBox.Center
            body.translate(V(-center.x,-center.y,0))
            stations=[]
            for i in range(4):
                a=cfg['parking_phase_deg']+i*90
                box=Part.makeBox(9,17,h+.4,V(87.5,-8.5,-.2))
                box.rotate(V(),V(0,0,1),a)
                local=body.common(box)
                assert local.isValid() and local.Volume>20
                for d in [1.70,1.75,1.80]:
                    def overlap(y): return probe(local,a,d,y,-.6,h+1.2)
                    # Test axial insertion and extraction, including the full thickness.
                    assert overlap(-5.)<.00001,(f.name,a,d,'entry')
                    # Traverse the broad station, then bracket the first contact.
                    clear=[-5,-4,-3,-2,-1,0,1,2]
                    assert all(overlap(y)<.00001 for y in clear),(f.name,a,d,'slide')
                    lo,hi=2.0,4.2
                    assert overlap(hi)>.03,(f.name,a,d,'no tight stop')
                    for _ in range(9):
                        mid=(lo+hi)/2
                        if overlap(mid)>.00001: hi=mid
                        else:lo=mid
                    expected=-2+(1.3-(d/2)*sqrt(1+slope*slope))/slope
                    assert abs(hi-expected)<.07,(f.name,a,d,hi,expected)
                    stations.append(dict(angle_deg=a,dia_mm=d,entry_overlap_mm3=round(overlap(-5),8),
                        first_contact_feed_y_mm=round(hi,3),travel_from_entry_mm=round(hi+5,3),
                        overlap_at_blind_tip_mm3=round(overlap(4.2),4)))
            report['matches'][f.name]={'sha256':file_hash,'slots':stations}
            print(f.name,'PASS 4 slots, 3 filament diameters',flush=True)
    report['motions']={'insert':'Axially at Y=-5 mm; full-depth cylinder has no overlap.',
                       'park':'Slide toward +Y until touching both faces. The blind tip intentionally obstructs the rigid cylinder.',
                       'release':'Slide back toward -Y, then retract axially at the entry. No positive latch against backward sliding.'}
    return report

if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('root',type=Path); ap.add_argument('report',type=Path)
    p=ap.parse_args()
    p.report.write_text(json.dumps(run(p.root),ensure_ascii=False,indent=2)+'\n')
