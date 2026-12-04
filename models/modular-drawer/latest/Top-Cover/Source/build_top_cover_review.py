"""Install the top-cover section into the existing local drawer review page.
FreeCAD Python: build_top_cover_review.py <latest directory> <STEP and fit.json directory> <output HTML>.
"""
import json,re,sys
from pathlib import Path
latest,step,out=map(Path,sys.argv[1:])
sys.path.insert(0,str(latest/'Source'))
from report_geometry import inspect,meshes,views,to_view,bbox,size,encode_solid
fit=json.loads((step/'fit.json').read_text())
origin=latest/'index.html'; s=origin.read_text()
m=re.search(r'(<script type="application/json" id="cad-data">)(.*?)</script>',s,re.S)
data=json.loads(m.group(2))
for key,val in list(data['parts'].items()):
 if key.startswith('top_cover_'):del data['parts'][key]
for k in ('trays','panels'):data[k]=[x for x in data[k] if not x['id'].startswith('top_cover_')]
items=[
 ('top_cover_tile','Repeating_Short_Slot_Top_Cover','通用短槽顶盖 · 每格一片'),
 ('top_cover_pair_fit','Two_Bay_Short_Slot_Covers_Assembly','双格顶盖总装 · 适用于 2×2 顶层'),
 ('top_cover_triple_fit','Three_Bay_Short_Slot_Covers_Assembly','三格顶盖总装 · 验证连续拼接'),
]
for key,stem,title in items:
 f=step/(stem+'.step');row=fit['models'][stem]
 rel=f'Top-Cover/STEP/{f.name}'
 q,info=inspect(f,{'sha256':{key:row['sha256']},'hrefs':{key:rel,'assembly':rel}},key if row['nSolids']==1 else 'assembly')
 assert info['sha256']==row['sha256'] and info['nSolids']==row['nSolids']
 pkg=meshes(q,info['bounds'],.18)
 for i,solid in enumerate(q.Solids):
  if abs(size(bbox(solid))[2]-4.2)<1e-6 and size(bbox(solid))[1]>200:
   pkg['meshes'][i]=encode_solid(solid,pkg['center'],pkg['quantum'],.14,'cover',lambda face:(.14,(220,225,210)))
 data['parts'][key]=dict(info,title=title,**pkg)
 data['trays'].append(dict(id=key,title=title,mesh=key))
 if row['nSolids']==1:
  vv=views(q,['top','front','side'])
  t=next(v for v in vv if v['key']=='top')
  annotations=[]
  for x,y,label,note,position in [(0.,34.,'后短槽','只对应后定位榫，长 18.4 mm。','bottom'),(154.3,206.,'前短槽','只对应前定位榫；落位后向后推 6 mm，槽壁止挡。','top')]:
   annotations.append(dict(view='top',name=label,text=note,at=to_view((x,y,4.2),t),units='mm',placement=position))
  data['panels'].append(dict(id=key,title=title,mesh=key,views=vv,anchor=annotations,extent=info['extent'],memo=row['note']))
 print(key,info['extent'],info['nSolids'],flush=True)
payload=json.dumps(data,ensure_ascii=False,separators=(',',':')).replace('<','\\u003c')
s=s[:m.start(2)]+payload+s[m.end(2):]
s=re.sub(r'<section id="top-cover">.*?</section>\s*','',s,flags=re.S)
s=s.replace('<a href="#top-cover">顶盖</a>','')
anchor='<a href="#drawings">零件图纸</a>'
assert s.count(anchor)==1
s=s.replace(anchor,'<a href="#top-cover">顶盖</a>'+anchor,1)
mark='<section id="drawings">'
block='''<section id="top-cover"><p class="kicker">顶部收口</p><h2>短槽顶盖 · 每侧前后各一段</h2>
<p>每侧前后两段短槽分别套住原侧板的两个定位榫。槽间保持实面，不改骨架、不加导轨座。盖板每侧仍只用半块侧板，相邻缝 0.4 mm，可连续拼接。</p>
<div class="provenance"><ul>
<li><strong>打印件：</strong><a href="Top-Cover/STEP/Repeating_Short_Slot_Top_Cover.step">通用短槽顶盖 STEP</a>，154.3 × 240 × 4.2 mm；四段槽各长 18.4 mm。2×2 顶层同一件打两次。</li>
<li><strong>装法：</strong>打印时光面贴床、槽朝上。翻面后盖板先比框架前缘向前约 6 mm，从上方落到四个榫上，再向后短推到齐平。落位时需约 3 mm 上抬空间，不能从正面全程水平推入。</li>
<li><strong>定位：</strong>两侧末段名义净隙 0.10 mm，端壁限位；可提起或退回拆卸，不是锁扣。三格 CAD 核对落盖、短推及限位拨片，实际手感待试。</li>
</ul><p><button type="button" onclick="const p=document.getElementById('part'); if(!p.disabled){p.value='top_cover_triple_fit';p.dispatchEvent(new Event('change'));document.getElementById('review3d').scrollIntoView()}">看三格连续拼接</button> · <a href="Top-Cover/STEP/Two_Bay_Short_Slot_Covers_Assembly.step">双格总装 STEP</a> · <a href="Top-Cover/STEP/Three_Bay_Short_Slot_Covers_Assembly.step">三格总装 STEP</a></p></div>
</section>
'''
assert s.count(mark)==1
s=s.replace(mark,block+mark,1)
out.write_text(s)
