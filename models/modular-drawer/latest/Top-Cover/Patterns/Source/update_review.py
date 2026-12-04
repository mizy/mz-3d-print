"""Replace the hand-drawn previews on the existing local project homepage."""
import json,re,base64,sys
from pathlib import Path
import numpy as np
latest,dest,out=map(Path,sys.argv[1:])
source=(latest/'index.html').read_text()
proof=json.loads((dest/'validation.json').read_text())
m=re.search(r'(<script type="application/json" id="cad-data">)(.*?)</script>',source,re.S)
assert m
cad=json.loads(m[2])
cad['parts']={k:v for k,v in cad['parts'].items() if not k.startswith('motif_cover_')}
cad['trays']=[v for v in cad['trays'] if not v['id'].startswith('motif_cover_')]
rel='Top-Cover/Patterns/'
def enc(a):return base64.b64encode(a.tobytes()).decode('ascii')
names={'A':'缠枝莲','B':'双夔菱锦','C':'燕云锦'}
rows=[]
for k,title in names.items():
 v=proof[k]
 mm=v['bounds_mm']
 center=np.array(mm)/2
 mesh=np.load(dest/(k+'_preview.npz'))
 xyz=mesh['v']
 color=np.clip(np.rint(np.tile(mesh['rgb'],(len(xyz),1))*(.84+.14*np.clip((xyz[:,2:3]-4.2),0,1))),0,255).astype('uint8')
 packet=dict(v=enc(np.rint((xyz-center)/.0125).astype('<i2')),i=enc(mesh['f'].astype('<u4')),rgb=enc(color),kind='image_relief',n=len(mesh['f']))
 ident=f'motif_cover_{k}'
 pretty=k+' · '+title
 href=rel+'STL/'+v['file']
 cad['parts'][ident]=dict(name=v['file'],sha256=v['sha256'],nSolids=1,extent=mm,center=center.tolist(),quantum=.0125,format='stl',title='国风顶盖 · '+pretty,href=href,meshes=[packet])
 cad['trays'].append(dict(id=ident,title='国风顶盖 · '+pretty,mesh=ident))
 extra=''
 if (dest/(k+'_detail_before.jpg')).is_file() and (dest/(k+'_detail_after.jpg')).is_file():
  extra=f'<details class="relief-detail"><summary>放大看边缘 · 锐化前后</summary><div class="relief-compare"><figure><img loading="lazy" src="{rel}QA/{k}_detail_before.jpg" alt="{pretty}上一版局部"><figcaption>上一版 STL</figcaption></figure><figure><img loading="lazy" src="{rel}QA/{k}_detail_after.jpg" alt="{pretty}锐化版局部"><figcaption>锐化后 STL</figcaption></figure></div></details>'
 rows.append(f'''<article><div class="relief-head"><h3>{pretty}</h3><div><a href="{href}">STL</a><button type="button" data-show="{ident}">3D 预览</button></div></div><div class="relief-compare"><figure><img src="{rel}QA/{k}_approved_crop.jpg" alt="{pretty}已确认原图"><figcaption>已确认原图 · 同外廓</figcaption></figure><figure><img src="{rel}QA/{k}_model_top.png" alt="{pretty}导出模型的俯视"><figcaption>交付 STL · 同角度俯视</figcaption></figure></div>{extra}</article>''')
new=json.dumps(cad,ensure_ascii=False,separators=(',',':')).replace('<','\\u003c')
source=source[:m.start(2)]+new+source[m.end(2):]
section='''<section id="top-cover-patterns"><p class="kicker">顶盖纹样</p><h2>国风顶盖 · 原图浮雕</h2><p>三款均从确认原图提取起伏。花瓣、夔纹和燕翼使用局部边缘增强，细纹不改位置；新增从两版 STL 读回的局部对照。边框连续圆润，四角 R4.6 mm；盖板宽深仍为 154.3 × 240 mm，底部四段短槽不变。图案正面为保持满版，宽深适配现有盖板外廓。</p><p>从单张图估算相对深度，色彩及原图光影不会写进 STL。三款 STL 均为封闭单体，建议纹样朝上、槽面朝床。<a href="Top-Cover/Patterns/Reference/Approved_ABC_Concepts.png">查看完整原图</a></p><div class="relief-rows">'''+''.join(rows)+'''</div>
<style>.relief-rows{display:grid;gap:20px}.relief-rows article{padding:14px;border:1px solid #d3dce2;border-radius:10px}.relief-head{display:flex;justify-content:space-between;align-items:center;gap:12px;margin-bottom:9px}.relief-head h3{margin:0}.relief-head div{display:flex;gap:12px;align-items:center;flex-shrink:0}.relief-compare{display:grid;grid-template-columns:1fr 1fr;gap:12px}.relief-compare figure{margin:0}.relief-compare img{display:block;width:100%;height:auto;border-radius:5px}.relief-detail{margin-top:12px}.relief-detail summary{cursor:pointer;margin-bottom:8px}.relief-compare figcaption{font-size:.9em;padding-top:6px;color:#455a64}@media(max-width:620px){.relief-compare{grid-template-columns:1fr}}</style>
</section>'''
source,n=re.subn(r'<section id="top-cover-patterns">.*?</section>',lambda _:section,source,count=1,flags=re.S);assert n==1
old='vertexColors:!!t.rgb,roughness:.79,metalness:0,flatShading:!0,side:Pt'
new='vertexColors:!!t.rgb,roughness:.79,metalness:0,flatShading:t.kind!=="image_relief",side:Pt'
if old in source: assert source.count(old)==1; source=source.replace(old,new)
old='format:"step",warnings:[]},I.name)'
new='format:I.format??"step",warnings:[]},I.name)'
if old in source: assert source.count(old)==1; source=source.replace(old,new)
out.write_text(source,encoding='utf-8')
