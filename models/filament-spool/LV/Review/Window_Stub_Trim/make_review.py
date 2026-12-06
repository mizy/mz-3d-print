import sys,json,html
from pathlib import Path
import FreeCAD as A,Part
V=A.Vector
root,d=map(Path,sys.argv[1:])
results=json.loads((d/'validation.json').read_text())
def drawing(path,title):
 q=Part.read(str(path))
 s=q.section(Part.makePlane(90,90,V(-45,-45,10)))
 paths=[]
 for e in s.Edges:
  points=e.discretize(Deflection=.015)
  if not points or max((v.x*v.x+v.y*v.y)**.5 for v in points)>43.8:continue
  ps=' '.join(f'{v.x:.3f},{-v.y:.3f}' for v in points)
  paths.append(f'<polyline points="{ps}"/>')
 assert len(paths)>30,(path,len(paths))
 mark=''.join(f'<circle cx="{x}" cy="{y}" r="1.7"/>' for x,y in [(36,0),(-36,0),(0,36),(0,-36)]) if 'wide' in path.name else ''.join(f'<circle cx="{x}" cy="{y}" r="1.7"/>' for x,y in [(34,0),(-34,0),(0,34),(0,-34)])
 return f'<figure><figcaption>{title}</figcaption><svg viewBox="-45 -45 90 90" role="img" aria-label="{title}"><g class="cad">{"".join(paths)}</g><g class="mark">{mark}</g></svg></figure>'
blocks=[]
for part,caption in [('wide','宽半'),('narrow','窄半')]:
 data=results[part];f=d/data['file']; before=root/'LV/Latest'/f'LV_Scale_QuarterParking_{part}.step'
 pic=drawing(before,'修改前')+drawing(f,'修改后')
 blocks.append(f'<section><h2>{caption}</h2><div class="views">{pic}</div><p>去除 {data["delta_mm3"]:.1f} mm³。<a href="{f.name}">打开{caption} STEP</a></p></section>')
(d/'index.html').write_text('''<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>LV 窗内旧筋修剪对照</title><style>
body{font:16px/1.55 system-ui;margin:36px auto;padding:0 20px;max-width:920px;background:#f4f7fa;color:#172334}h1{margin-bottom:4px}section{margin:24px 0;background:white;border:1px solid #d5dce5;border-radius:14px;padding:16px 24px}.views{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px}figure{margin:0;text-align:center}svg{display:block;width:100%;max-width:320px;margin:auto}.cad,.mark{fill:none;stroke-width:.26}.cad{stroke:#172334}.mark{stroke:#b14424;stroke-dasharray:.8 .55}a{color:#146594}small{color:#455267}
</style><main><h1>窗内旧筋修剪对照</h1><p>从交付 STEP 提取的 z = 10 mm 水平截面，仅显示筒芯。橙色虚线圈标出四个原筋所在方位。保留 16 根横跨内外筒的筋和 z &lt; 5.5 mm 的原底部桥段。</p><p><small>只改窗内断头段；插接区、滚动面和已在打印的 3MF 不变。CAD 核对，不含切片或实物强度测试。</small></p>'''+''.join(blocks)+'</main></html>',encoding='utf-8')
