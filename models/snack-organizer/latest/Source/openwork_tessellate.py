import sys, json
from pathlib import Path
sys.path.insert(0,'/Applications/FreeCAD.app/Contents/Resources/lib')
import FreeCAD,Part,MeshPart
src=Path(sys.argv[1])/'STEP'
work=Path.cwd()
for key,name in [('BO','BO_Pattern_Openwork_Snack_Bin'),('DO','DO_Pattern_Openwork_Snack_Bin'),('Divider','Shared_Divider')]:
 s=Part.read(str(src/f'{name}.step'));assert s.isValid() and len(s.Solids)==1
 mesh=MeshPart.meshFromShape(Shape=s,LinearDeflection=.035,AngularDeflection=.13,Relative=False)
 vs,fs=mesh.Topology
 (work/f'{key}.json').write_text(json.dumps({'v':[tuple(v) for v in vs],'f':fs,'vol':s.Volume}))
 print(key,len(vs),len(fs),s.Volume,mesh.isSolid(),flush=True)
