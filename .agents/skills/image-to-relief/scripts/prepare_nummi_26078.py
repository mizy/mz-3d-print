"""Local geometry-only inspection of publisher supplementary 3DS."""
import argparse
import hashlib, json, struct, zipfile
from pathlib import Path
import numpy as np
import trimesh

parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument("archive", type=Path)
parser.add_argument("output", type=Path)
args=parser.parse_args()
zip_path=args.archive
dig=hashlib.sha256(zip_path.read_bytes()).hexdigest()
if dig!="a9a07051d6a88a7b75c4f2d23ba47c51b8eed27c012ba518fd2cd1396b4d79c2":
    parser.error("Archive differs from verified PLOS supplementary file")
if args.output.suffix.lower()!=".stl" or args.output.exists():
    parser.error("Use a new .stl path")
with zipfile.ZipFile(zip_path) as z:
    f = z.read('26078_2.3ds')
vertices,faces,transforms=[],[],[]
u=lambda fmt,p:struct.unpack_from('<'+fmt,f,p)
def chunks(p,q):
    while p+6<=q:
        code,length=u('HI',p)
        end=p+length
        assert length>=6 and end<=q
        yield code,p+6,end
        p=end
editor=next((a,b) for code,a,b in chunks(6,len(f)) if code==0x3d3d)
for c,a,b in chunks(*editor):
    if c!=0x4000: continue
    a=f.index(0,a,b)+1
    v=None
    t=None
    for kind,l,h in chunks(a,b):
        if kind!=0x4100: continue
        for kind,l,h in chunks(l,h):
            if kind==0x4110: v=np.frombuffer(f,'<f4',3*u('H',l)[0],l+2).reshape(-1,3)
            if kind==0x4120: t=np.frombuffer(f,'<u2',4*u('H',l)[0],l+2).reshape(-1,4)[:,:3]
            if kind==0x4160: transforms.append(u('12f',l))
    if v is None and t is None: continue
    assert v is not None and t is not None and t.max()<len(v)
    faces.append(t.astype('i4')+sum(len(v) for v in vertices))
    vertices.append(v)
assert all(v==(1,0,0,0,1,0,0,0,1,0,0,0) for v in transforms)
m=trimesh.Trimesh(vertices=np.concatenate(vertices),faces=np.concatenate(faces),process=False)
out=args.output
with out.open('xb') as stream:
    stream.write(m.export(file_type='stl'))
meta=dict(archive_sha256=dig,
          mesh_sha256=hashlib.sha256(out.read_bytes()).hexdigest(),faces=len(m.faces),
          bounds=m.bounds.tolist(),xyz_span=m.extents.tolist(),
          photo_use='Museum carousel photos explicitly restrict reproduction; no download or redistribution.',
          scale='Coordinate magnitudes consistent with mm (catalogue nominal diameter 34; XYZ measured extents). No scale fit yet.')
print(json.dumps(meta,indent=2))
