"""@entry Update the existing snack-basket review homepage, without changing other options."""
from pathlib import Path
import sys,json,re,base64
import numpy as np
p,latest,out=map(Path,sys.argv[1:])
q=json.loads((p/'geometry.json').read_text())
pts,tri=map(np.asarray,json.loads((p/'sampled_mesh.json').read_text() if (p/'sampled_mesh.json').exists() else (p/'actual_mesh.json').read_text()))
pts=np.rint((pts-[0,125,35])/.005).astype('<i2')
a,b,c=np.take(pts,tri,axis=0).astype('int64').transpose(1,0,2)
tri=tri[np.any(np.cross(b-a,c-a),axis=1)]
enc=lambda x:base64.b64encode(x.tobytes()).decode()
packet=dict(v=enc(pts),i=enc(tri.astype('<u4')),n=len(tri),kind='drawer',faces=enc(np.array([0,len(tri)-1],dtype='<u4')),rgb=enc(np.tile(np.array([213,198,163],dtype='uint8'),len(pts))))
entry=dict(name='Frieren_Flower_Field_Basket.step',href='STEP/Frieren_Flower_Field_Basket.step',title='芙莉莲｜花田侧边浮雕',extent=[100,250,70],nSolids=1,quantum=.005,meshes=[packet])
s=(latest/'index.html').read_text()
a=re.search(r'(<script[^>]*id="cad-data"[^>]*>)(.*?)(</script>)',s,re.S);assert a
d=json.loads(a[2]);d['parts']['frieren']=entry
d['trays']=[r for r in d['trays'] if r['id']!='frieren']+[dict(id='frieren',mesh='frieren',title=entry['title'])]
s=s[:a.start(2)]+json.dumps(d,ensure_ascii=False,separators=(',',':')).replace('<','\\u003c')+s[a.end(2):]
section='''<!-- FRIEREN_START --><section id="frieren-style"><h2>花田里的芙莉莲</h2>
<p>人物按确认稿等比放置（横纵均为 0.22 mm／参考像素）。保留闭合轮廓定高的主体，从确认稿原线稿筛选五官、发束、领口和手部线条，叠成比所在面再浅凹 0.065–0.11 mm 的细节。未叠入光影双线。正面已去掉标题，短边取物口和背面落款沿用原版。篮体沿用 250 × 100 × 70 mm 平底竖筋构型，取物口宽 49 mm、深 24 mm。</p>
<p><a href="STEP/Frieren_Flower_Field_Basket.step">评审 STEP</a> · <a href="Reference/Frieren_Flower_Field_Side.png">确认设计图</a> · <a href="QA/frieren-geometry.json">几何回读</a> · <a href="Source/Frieren/closed_region_heights.json">轮廓分区与指定高度</a> · <a href="Source/Frieren/source_line_registration.json">线条注册与宽深</a> · <a href="Reference/Frieren_Right_Provisional.png">右侧暂定参考</a></p>
<figure><figcaption>闭合分区底模与叠线版对比</figcaption><a href="QA/Frieren_Source_Line_Comparison.jpg"><img src="QA/Frieren_Source_Line_Comparison.jpg" alt="叠入原稿线条的建模对比"></a></figure><figure><figcaption>正面、左侧、右侧｜参考／修改前／修改后</figcaption><a href="QA/Frieren_Three_Faces_Compare.jpg"><img src="QA/Frieren_Three_Faces_Compare.jpg" alt="三面的参考纹样与两版模型分别对比"></a></figure>
<figure><figcaption>导出几何的左视、前视、俯视，毫米单位</figcaption><a href="QA/Frieren_STEP_Views.jpg"><img loading="lazy" src="QA/Frieren_STEP_Views.jpg" alt="芙莉莲零食篮几何三视图"></a></figure>
<p>三面图展示纹样位置，人像比例以等比近景为准。右面沿用上一版较早透视图的暂定排布。未切片或试打。</p></section><!-- FRIEREN_END -->'''
s=re.sub(r'<!-- FRIEREN_START -->.*?<!-- FRIEREN_END -->\n?', '',s,flags=re.S)
marker='<footer>';assert s.count(marker)==1;s=s.replace(marker,section+'\n'+marker)
out.write_text(s)
