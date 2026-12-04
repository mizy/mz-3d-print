import json,re,base64,sys
from pathlib import Path
import numpy as np
latest,out=map(Path,sys.argv[1:3]); page=latest/'index.html'
s=page.read_text()
m=re.search(r'(<script type="application/json" id="cad-data">)(.*?)</script>',s,re.S)
cad=json.loads(m[2]); data=cad['parts']['motif_cover_B']
info=json.loads((out/'validation.json').read_text())['B']; NAME=info['file']; href='Top-Cover/Patterns/STL/'+NAME
p=np.load(out/'B_generated_preview.npz')
v=p['v']; center=np.asarray(info['bounds_mm'])/2
enc=lambda a:base64.b64encode(a.tobytes()).decode('ascii')
i=p['f'].astype('<u4'); q=np.rint((v-center)/.0125).astype('<i2')
color=np.uint8(np.rint(np.tile([128,166,153],(len(v),1))*(.82+.18*np.clip((v[:,2:3]-4.2)/1.7,0,1))))
data.update(name=NAME,sha256=info['sha256'],extent=info['bounds_mm'],center=center.tolist(),href=href,meshes=[dict(v=enc(q),i=enc(i),rgb=enc(color),kind='image_relief',n=len(i))])
s=s[:m.start(2)]+json.dumps(cad,ensure_ascii=False,separators=(',',':')).replace('<','\\u003c')+s[m.end(2):]
s=s.replace('国风顶盖 · 原图浮雕','国风顶盖 · 浮雕纹样')
a=s.index('<p>三款均从确认原图提取起伏。'); b=s.index('<p>从单张图估算相对深度',a)
s=s[:a]+'<p>三款共用圆角边框、154.3 × 240 mm 尺寸和底部四段短槽。A、C 沿用原图生成的浮雕；B 采用图生 3D 网格的正面几何。</p>'+s[b:]
s=s.replace('从单张图估算相对深度，色彩及原图光影不会写进 STL。','浮雕的起伏存在模型几何里，不是贴图。')
a=s.index('<article><div class="relief-head"><h3>B · 双夔菱锦');b=s.index('</article>',a)+len('</article>')
s=s[:a]+f'''<article id="kui-generated"><div class="relief-head"><h3>B · 双夔菱锦</h3><div><a href="{href}">STL</a><button type="button" data-show="motif_cover_B">3D 预览</button></div></div><p>保留图生 3D 网格的兽眼、腹纹和卷纹起伏，去掉原网格外框，将纹样接入现有盖板。底板连续，未沿用生成网格在纹样之间的空隙。</p><div class="relief-compare"><figure><img src="Top-Cover/Patterns/QA/B_approved_crop.jpg" alt="B 双夔菱锦原图"><figcaption>已确认原图</figcaption></figure><figure><a href="Top-Cover/Patterns/QA/B_generated_model_top.png"><img src="Top-Cover/Patterns/QA/B_generated_model_top.png" alt="现在的 B 双夔菱锦盖板俯视"><figcaption>图生 3D 版盖板 · 点开看兽身细纹</figcaption></a></figure></div></article>'''+s[b:]
s=re.sub(r'<article id="kui-(?:shadow|width)-trial".*?</article>\n','',s,flags=re.S)
(out/'index.html').write_text(s)
