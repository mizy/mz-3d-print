"""Skoltech3D held-object benchmark. Run from the local fixture data directory."""
from pathlib import Path
from urllib.request import urlopen,Request
from PIL import Image
import json,hashlib,urllib.parse
origin='http://127.0.0.1:8766'
fixture = Path(__file__).resolve().parent
manifest = json.loads((fixture / 'manifest.json').read_text())
for entry in manifest['files']:
    path = Path(entry['output'])
    assert path.stat().st_size == entry['bytes'], path
    assert hashlib.sha256(path.read_bytes()).hexdigest() == entry['sha256'], path
cfg = json.loads((fixture / 'locked-config.json').read_text())
assert tuple(cfg) == tuple(manifest['views'])
out=Path('loopback');out.mkdir(exist_ok=True)
for src in sorted(Path(e['output']) for e in manifest['files'] if e['output'].endswith('@best.png')):
 crop=out/(src.stem+'.png')
 if not crop.exists():
  with Image.open(src) as im:im.convert('RGB').crop(cfg[src.name[:4]]['box']).save(crop)
 for model in ('native','depth'):
  prefix=out/(src.stem+'-'+model)
  if prefix.with_suffix('.json').exists():continue
  q=urllib.parse.urlencode(dict(width=85,base=1.6,relief=1.4,model=model))
  r=Request(origin+'/predict?'+q,crop.read_bytes(),{'Origin':origin,'X-Relief-Local':'1','Content-Type':'image/png'})
  with urlopen(r,timeout=120) as f:
   assert f.status==201
   receipt=json.load(f)
  assert receipt['stl'].startswith('/result/')
  with urlopen(origin+receipt['stl'],timeout=25) as f:b=f.read(28*1024**2)
  assert hashlib.sha256(b).hexdigest()==receipt['sha256']
  prefix.with_suffix('.stl').write_bytes(b)
  with urlopen(origin+receipt['qa'],timeout=10) as f:qa=json.load(f)
  assert qa['sha256']==receipt['sha256']
  prefix.with_suffix('.json').write_text(json.dumps(qa,indent=2))
  print(src.name,model,len(b),flush=True)
