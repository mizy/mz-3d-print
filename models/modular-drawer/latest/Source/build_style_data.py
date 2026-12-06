"""Generate local-only style previews from the actual released STEP files."""
import base64,hashlib,json,sys
from pathlib import Path
from report_geometry import inspect,meshes,views,to_view
L=Path(sys.argv[1]);O=Path(sys.argv[2])
K,M,H,C=(L/'Styles'/n for n in ('Kuromi','My-Melody','Hello-Kitty','Cinnamoroll'))
qa=json.loads((M/'QA/fit.json').read_text());kqa=json.loads((K/'QA/art-qa.json').read_text())
def colors(q):
 return [tuple(c) for c,n in zip(q['rgb'],q.get('parts_per_material',q.get('color_region_counts'))) for _ in range(n)]
entries=[
 ('kitty','基础浮雕 · Hello Kitty',H/'STEP/08_Hello_Kitty_Drawer.step','Hello-Kitty',0,[],True),
 ('kuromi','库洛米 · 完整抽屉',K/'STEP/00_Kuromi_Assembled.step','Kuromi',1,colors(kqa),False),
 ('kuromi_body','库洛米 · 抽屉本体',K/'STEP/07_Kuromi_Drawer_Pocket.step','Kuromi',1,[],True),
 ('kuromi_relief','库洛米 · 独立头像',K/'STEP/06_Kuromi_Official_Relief.step','Kuromi',0,colors(kqa),True),
 ('melody','美乐蒂 · 完整抽屉',M/'STEP/00_My_Melody_Assembled.step','My-Melody',1,colors(qa),False),
 ('melody_body','美乐蒂 · 抽屉本体',M/'STEP/01_My_Melody_Drawer.step','My-Melody',1,[],True),
 ('melody_relief','美乐蒂 · 独立头像',M/'STEP/02_My_Melody_Relief.step','My-Melody',0,colors(qa),True),
 ('cinnamoroll','大耳狗 · 原低侧拉篮',C/'STEP/27_Cinnamoroll_Honeycomb_Low_Sides.step','Cinnamoroll',1,[],True)]
parts={}; menu=[]; panels=[]
cache=json.loads(O.read_text()) if O.exists() and '--reuse' in sys.argv[3:] else {}
cached_panels={v['id']:v for v in cache.get('panels',[])}
for k,title,f,sty,bodies,colors0,ortho in entries:
 old=cache.get('parts',{}).get(k)
 if old and old['sha256']==hashlib.sha256(f.read_bytes()).hexdigest() and (not ortho or k in cached_panels):
  parts[k]=dict(old,title=title)
  menu.append(dict(id=k,mesh=k,title=title))
  if ortho:panels.append(dict(cached_panels[k],title=title))
  print(k,'unchanged STEP',flush=True);continue
 q,d=inspect(f,{},'assembly')
 packet=meshes(q,d['bounds'],.060)
 cs=[(246,228,235) if sty=='My-Melody' else (220,212,229)]*bodies+colors0
 assert len(cs)==len(packet['meshes']) or not cs
 for color,m in zip(cs,packet['meshes']):
  m['rgb']=base64.b64encode(bytes(color)*(len(base64.b64decode(m['v']))//6)).decode()
 href=f'Styles/{sty}/STEP/{f.name}'
 parts[k]=dict(d,title=title,href=href,**packet);menu.append(dict(id=k,mesh=k,title=title))
 if ortho:
  vv=views(q,['front','top','side'])
  if k in ('melody_body','kuromi_body'):
   memo='左右总滑动间隙 2.10 mm。凹槽深 0.45 mm，盲切不穿透前板。两侧低于前后挡。'
   specs=[('front','头像定位凹槽','标注指向胶粘槽底。单边名义放宽 0.20 mm。',(71.3,.45,40.0)),('top','后挡','斜边与低侧板连续过渡，中段仍用于限位。',(71.3,229.7,86))]
  elif k.endswith('relief'):
   memo='头像胶面平整，作为独立零件打印。Y 方向为浮雕厚度。'
   specs=[('side','胶粘面','平背面坐入前板凹槽。',(d['bounds'][1],0,43))]
  elif k=='cinnamoroll':
   memo='原低侧款：两侧 78 mm，前后 86 mm，原 2.8 mm 平底。大耳狗直接凸刻在前板，无独立头像或拉手。'
   specs=[]
  else:memo='独立抽屉款式，保留原先批准的 STEP。';specs=[]
  anchors=[dict(view=v,name=n,text=t,at=to_view(pos,next(z for z in vv if z['key']==v)),units='mm',placement='top') for v,n,t,pos in specs]
  panels.append(dict(id=k,title=title,mesh=k,extent=d['extent'],views=vv,memo=memo,anchor=anchors))
 print(k, d['nSolids'],flush=True)
O.write_text(json.dumps(dict(parts=parts,trays=menu,panels=panels),separators=(',',':'),ensure_ascii=False))
