"""Build the offline project guide, using actual BRep STEP for previews and drawings."""
import json,sys
from pathlib import Path
from math import radians,cos,sin
import review_geometry as G
r=Path(sys.argv[1]).resolve()
src=Path(__file__).resolve().parent
mode=all((r/b/'Latest'/f'{b}_CAD_Check.json').exists() for b in ('LV','Chanel'))
groups=[]; parts={}; trays=[]
def link(title,href):
    assert (r/href).is_file(),href
    return {'title':title,'href':href}
for brand,label,stem,detail in [
    ('Shared','共享基准','Shared/Models/OfficialBaseline/BAMBU_OFFICIAL_REFERENCE_NATIVE_BASELINE',
     '基于官方参考的轴孔、筒径、卡扣和定位键。用于装配尺寸比对。'),
    ('Chanel','香奈儿','Chanel/Models/ChanelLight/CHANEL_REINFORCED_CONNECTED_SELF_SUPPORT_A',
     '加厚盘面，保留双 C 镂空和主加强筋。'),
    ('LV','LV','LV/Models/StaggeredThickWall/LV_OPEN_ARCH_A',
     '保留 LV 镂空、尖拱开窗和内外筒错位结构。')]:
    keys=[]; links=[]
    trial=f'{brand}/Latest'
    if brand!='Shared' and mode:
        qa=f'{trial}/{brand}_CAD_Check.json'
        cfg=json.loads((r/qa).read_text())
        links.append(link('尺寸与几何检查',qa))
    if brand=='LV':
        links.append(link('原版筒与卡扣装配检查','LV/Models/StaggeredThickWall/assembly_checks.json'))
        links.append(link('内外筒剖切图','LV/Models/StaggeredThickWall/LV_OPEN_ARCH_CUTAWAY.png'))
    if brand=='Chanel':
        links.append(link('原 3MF（非本次刻度窗版本）','Chanel/Models/ChanelLight/PARKING_A_WINDOW_TRIAL.3mf'))
    for hand,zh in [('wide','宽半盘'),('narrow','窄半盘')]:
        latest=brand!='Shared' and mode
        old=f'{stem}_{hand}.step'
        href=f'{trial}/{brand}_Scale_QuarterParking_{hand}.step' if latest else old
        links.append(link(f'{zh} STEP'+(' · 刻度窗 / 四槽' if latest else ''),href))
        q,info=G.inspect(r/href,{},f'{brand}_{hand}')
        a=radians(cfg['parameters']['window_angle_deg'] if latest else 22.5)
        # Look from outside toward the drum, rotating the scale axis to point up.
        G.AXES['outside']=((-sin(a),cos(a),0),(cos(a),sin(a),0),(0,0,-1))
        G.TITLES['outside']=('盘面外侧','沿轴线看向筒')
        G.TITLES['front']=('径向侧视','沿 −Y 方向观察')
        G.TITLES['side']=('正交侧视','沿 +X 方向观察')
        vv=G.views(q,['outside','front','side'])
        if latest:
            v=vv[0]
            cx,cy=q.BoundBox.Center.x,q.BoundBox.Center.y
            p=lambda radius,t=0:(cx+radius*cos(a)-t*sin(a),cy+radius*sin(a)+t*cos(a),0)
            pa=radians(cfg['parameters']['parking_phase_deg'])
            mark=float(cfg['tick_radii_mm'].get('500',next(iter(cfg['tick_radii_mm'].values()))))
            v['callouts']=[
             {'title':'克数刻度','at':G.to_view(p(mark,8),v),'to':[255,20]},
             {'title':'余量视窗','at':G.to_view(p(65),v),'to':[65,20]},
             {'title':'卡线槽 ×4','at':G.to_view((cx+92*cos(pa),cy+92*sin(pa),0),v),'to':[255,242]}]
        key='assembly' if brand=='LV' and hand=='wide' else f'{brand}_{hand}'
        info.update(G.meshes(q,info['bounds'],.13),title=f'{label} · {zh}',short=zh,href=href,views=vv)
        parts[key]=info; keys.append(key)
        if latest:links.append(link(f'{zh} STEP · 上一版',old))
        print('verified',key,info['extent'],flush=True)
    groups.append(dict(title=label,desc=detail,keys=keys,links=links))
for key,v in parts.items():
    if key!='assembly':
        trays.append(dict(id=key,mesh=key,title=v['title']))
parts={'assembly':parts.pop('assembly'),**parts}
d=dict(parts=parts,panels=[],trays=trays,groups=groups)
runtime=(src/'mz-viewer.runtime.js').read_text()
before='let r=[...i.panels,...i.trays??[],...i.handles??[]];for(let M of r)e.add(new Option(M.title+"\\uFF08\\u5355\\u4EF6\\uFF09",M.id));'
assert runtime.count(before)==1
runtime=runtime.replace(before,'let r=i.trays??[];for(let M of r)e.add(new Option(M.title,M.id));').replace('四偏心轮 · 关合总成','LV · 宽半盘')
runtime=runtime.replace('+" mm \\xB7 mz-3d-viewer / "+a.backend.toUpperCase()','+" mm"')
runtime=runtime.replace('"\\u60AC\\u505C\\u9AD8\\u4EAE \\xB7 \\u5355\\u51FB\\u9009\\u4E2D \\xB7 \\u53F3\\u952E\\u64CD\\u4F5C"','""')
runtime=runtime.replace('t.dataset.error="true",t.textContent="3D \\u9700\\u8981\\u652F\\u6301 WebGPU \\u7684\\u6D4F\\u89C8\\u5668\\u548C\\u56FE\\u5F62\\u52A0\\u901F\\uFF1B\\u4E09\\u89C6\\u56FE\\u4E0E STEP \\u4ECD\\u7136\\u53EF\\u7528\\u3002"+(s instanceof Error?" "+s.message:"")','t.dataset.error="true",t.textContent="暂时无法显示 3D 模型，仍可查看三视图和 STEP。"')
s=(src/'guide-template.inc').read_text()
if not mode:
    s=s.replace('<h2>看余量、收线头</h2>','<h2>看余量、收线头</h2><p class="note">下述功能为设计方案；待新版 STEP 回读通过后才会列为可下载模型。</p>')
s=s.replace('<!-- CAD_DATA -->',json.dumps(d,ensure_ascii=False,separators=(',',':')).replace('<','\\u003c')).replace('<!-- CAD_RUNTIME -->',runtime)
(r/'index.html').write_text(s)
print('PASS',len(parts),'STEP models and',sum(len(x['views']) for x in parts.values()),'orthographic views')
