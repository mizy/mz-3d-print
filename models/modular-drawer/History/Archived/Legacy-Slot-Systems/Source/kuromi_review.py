"""Render the current official-image Kuromi STEP preview into the project page."""
import base64,json
from report_geometry import inspect,meshes,views,to_view
def install_kuromi(root,parts,panels,menu,downloads):
 folder=root/'Kuromi'
 qa=json.loads((folder/'QA/art-qa.json').read_text())
 colors=[(220,212,229)]+[tuple(c) for c,n in zip(qa['rgb'],qa['color_region_counts']) for _ in range(n)]
 entries=[('kuromi','00_Kuromi_Assembled','库洛米头像 · 完整抽屉',0),('kuromi_frame','05_Kuromi_In_Frame','库洛米头像 · 装入单格骨架',12),('kuromi_relief','06_Kuromi_Official_Relief','库洛米头像 · 独立浮雕',-1),('kuromi_pocket','07_Kuromi_Drawer_Pocket','库洛米 · 梯形后挡及定位槽',0)]
 for j,(id,n,title,skip) in enumerate(entries):
  f=folder/'STEP'/(n+'.step')
  q,body=inspect(f,{},'assembly')
  assert body['nSolids']==(qa['step_counts'][j] if j<3 else 1)
  mes=meshes(q,body['bounds'],.06)
  for i,m in enumerate(mes['meshes']):
   if i>=skip:
    c=colors[i-skip];m['rgb']=base64.b64encode(bytes(c)*(len(base64.b64decode(m['v']))//6)).decode()
  parts[id]=dict(body,title=title,href='Kuromi/STEP/'+f.name,**mes)
  menu.append(dict(id=id,mesh=id,title=title))
  print('Viewer reviewed',id,flush=True)
  if id=='kuromi_pocket':
   vv=views(q,['front','top','side'])
   features=[('front','徽章盲槽','深 0.45 mm，轮廓单边名义放宽 0.20 mm。',(71.3,.45,38)),('front','后挡斜收','斜边从 74 mm 侧壁上沿直接起坡，无竖直段；中间限位高度仍为 86 mm。',(3,230,80.059406)),('top','后挡限位面','保留上版的后挡主体和止挡高度，只修两端斜坡起点。',(71.3,229.52,86))]
   anchors=[dict(view=k,name=n,text=t,at=to_view(pos,next(z for z in vv if z['key']==k)),units='mm',placement='top') for k,n,t,pos in features]
   panels.append(dict(id=id,title=title,mesh=id,extent=body['extent'],views=vv,memo='抽屉本体不含徽章。左右总滑动间隙仍为 2.10 mm。',anchor=anchors))
   continue
  if id!='kuromi_relief':continue
  vv=views(q,['front','top','side'])
  v=next(z for z in vv if z['key']=='front')
  panels.append(dict(id=id,title=title,mesh=id,extent=body['extent'],views=vv,
   memo='官图头部等比例描摹，独立平底粘贴。深线底 1.20 mm、灰色 1.60 mm、白粉 2.00 mm，均从胶面计。图纸 Y 为安装后的浮雕厚度。',
   anchor=[dict(view='front',name='官图轮廓',text='帽兜、五官、粉骷髅来自原图，颈部以下已去除。',at=to_view((71.3,-2,49),v),units='mm',placement='top')]))
 return '''<section id="kuromi"><p class="kicker">上层抽屉 / 官图浮雕</p><h2>库洛米 · 官图头像徽章</h2><p>只保留三丽鸥官图头部，沿原脸型分离领口。耳朵、五官和色块等比例描摹，不拉伸。徽章压进 0.45 mm 深的浅定位槽，单边名义放宽 0.20 mm，装好后仍凸出 1.55 mm。后挡两角去掉块状加强筋，改成两端直接从侧壁上沿斜收的梯形，不再留竖直段，中间限位高度不变。左右总滑动间隙保持 2.10 mm。</p><div style="display:flex;gap:16px;align-items:center;flex-wrap:wrap"><img src="Kuromi/Reference/head-reference.png" width="230" height="230" alt="三丽鸥官方库洛米头部裁切预览" style="object-fit:contain;background:white;border-radius:12px"><div><p>参考：Sanrio 角色页，图为从全身原图中分离出的头部。</p><p><a href="Kuromi/STEP/00_Kuromi_Assembled.step">完整抽屉 STEP</a> · <a href="#sheet-kuromi_relief">浮雕实际三视图</a> · <a href="#sheet-kuromi_pocket">抽屉实际三视图</a></p><p><button type="button" data-show="kuromi">看完整抽屉</button> <button type="button" data-show="kuromi_relief">看独立浮雕</button> <button type="button" data-show="kuromi_frame">看骨架总装</button> <button type="button" data-show="kuromi_pocket">看未装徽章的浅槽和后挡</button></p></div></div></section>'''
