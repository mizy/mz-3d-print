"""Replace only the Frieren model record and details in the existing homepage."""
from pathlib import Path
import json,sys,base64,re
import numpy as np
p,latest,out=map(Path,sys.argv[1:])
verts,inds=json.loads((p/'review_mesh.json').read_text())
v=np.asarray(verts,dtype=float); tri=np.asarray(inds,dtype='<u4'); del verts,inds
if len(tri)>1_000_000:
 # Cluster only sketch-display vertices; stay within 0.24 mm in-plane.
 # Preserve relief height on every exterior wall to 0.024 mm.
 axes=np.ones_like(v)*.24
 left=np.abs(v[:,0])>48.8; front=v[:,1]<2.4
 axes[left,0]=.024; axes[front,1]=.024
 keys=np.rint(v/axes)*axes
 lut=np.rint((keys-[0,125,35])/.005).astype('int16')
 order=np.lexsort(lut.T[::-1]); sorted_key=lut[order]
 new=np.r_[True,np.any(sorted_key[1:]!=sorted_key[:-1],axis=1)]
 ids=np.empty(len(v),dtype='int32');ids[order]=np.cumsum(new)-1
 pts=v[order[new]]
 tri=ids[tri].astype('<u4')
else:pts=v
pts=np.rint((pts-[0,125,35])/.005).astype('<i2')
ab=pts[tri[:,1]].astype('int32')-pts[tri[:,0]].astype('int32')
ac=pts[tri[:,2]].astype('int32')-pts[tri[:,0]].astype('int32')
tri=tri[np.any(np.cross(ab.astype('int64'),ac.astype('int64')),axis=1)]
enc=lambda x:base64.b64encode(x.tobytes()).decode()
packet=dict(v=enc(pts),i=enc(tri),n=len(tri),kind='drawer',faces=enc(np.array([0,len(tri)-1],dtype='<u4')),rgb=enc(np.tile(np.array([213,198,163],dtype='uint8'),len(pts))))
entry=dict(name='Frieren_Flower_Field_Basket.step',href='STEP/Frieren_Flower_Field_Basket.step',title='芙莉莲｜花田浮雕',extent=[100,250,70],nSolids=1,quantum=.005,meshes=[packet])
s=(latest/'index.html').read_text()
m=re.search(r'(<script[^>]*id="cad-data"[^>]*>)(.*?)(</script>)',s,re.S);assert m
d=json.loads(m[2]);d['parts']['frieren']=entry
for x in d['trays']:
 if x['id']=='frieren':x['title']=entry['title']
s=s[:m.start(2)]+json.dumps(d,ensure_ascii=False,separators=(',',':')).replace('<','\\u003c')+s[m.end(2):]
section='''<!-- FRIEREN_START --><section id="frieren-style"><h2>花田里的芙莉莲</h2>
<p>左侧人物以确认稿为基准，分别恢复脸、发束、手和花的轮廓与曲面；正面保持无字，取物口加回圆边。篮体为 250 × 100 × 70 mm，取物口 49 × 24 mm。右侧花草参考早期透视稿，不是同一张确认稿的正投影。</p>
<p><a href="STEP/Frieren_Flower_Field_Basket.step">评审 STEP</a> · <a href="Reference/Frieren_Flower_Field_Side.png">确认设计图</a> · <a href="QA/frieren-geometry.json">几何回读</a></p>
<figure><figcaption>同尺度近景｜确认稿、旧版、重塑版</figcaption><a href="QA/Frieren_Sculpt_Comparison.jpg"><img src="QA/Frieren_Sculpt_Comparison.jpg" alt="五官、发束、手与花的同尺度三栏对照"></a></figure>
<figure><figcaption>三面逐面对照</figcaption><a href="QA/Frieren_Three_Faces_Compare.jpg"><img loading="lazy" src="QA/Frieren_Three_Faces_Compare.jpg" alt="正面、左侧、右侧的设计稿、旧版和重塑版"></a></figure>
<figure><figcaption>导出 STEP 的左视、前视、俯视，毫米单位</figcaption><a href="QA/Frieren_STEP_Views.jpg"><img loading="lazy" src="QA/Frieren_STEP_Views.jpg" alt="三视图"></a></figure>
<p>浮雕高度为建模重建值，不是参考图的实测深度。此版用于外观评审，未试打。</p></section><!-- FRIEREN_END -->'''
s,n=re.subn(r'<!-- FRIEREN_START -->.*?<!-- FRIEREN_END -->',lambda _:section,s,count=1,flags=re.S);assert n==1
out.write_text(s)
