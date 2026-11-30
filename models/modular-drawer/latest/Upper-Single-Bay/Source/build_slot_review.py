"""Generate the offline review from the actual STEP, never from sketch geometry."""
import sys,json,hashlib
from pathlib import Path
from report_geometry import inspect,meshes,views,to_view
root=Path(sys.argv[1]);step=root/'STEP';qa=root/'QA';src=Path(__file__).parent
fit=json.loads((qa/'slot-fit.json').read_text())
parts={};panels=[]
files={
 'assembly':('00_Closed_Assembly','单格 · 含 Kitty 抽屉的闭合总成',19),
 'frame':('00_Slot_Frame_Assembly','单格 · 卡槽骨架',18),
 'side':('01_Universal_Side_Panel','01 通用侧板',1),
 'front':('02_Front_Beam','02 前梁',1),
 'rear':('03_Rear_Board','03 齐背后板',1),
 'paddle':('04_Drawer_Stop_Paddle','04 抽屉限位拨片',1),
 'key':('05_Dovetail_Slide_Key','05 双燕尾滑键',1),
 'keeper':('06_Transverse_Keeper','06 宽头直插止退键',1),
 'drawer':('08_Hello_Kitty_Drawer','08 Hello Kitty 前浮雕抽屉',1),
 'coupon':('09_Upper_Rear_Fit_Coupon','09 后上角 · 四件试配小样',4),
 'lower_coupon':('10_Front_Lower_Fit_Coupon','10 前下面 · 四件试配小样',4),
 'two_bay':('00_Two_Bay_Slot_Frame','两格 · 共用中间侧板',35),
 'expansion':('07_Right_Bay_Expansion','右格 · 新增骨架与配件',17),
}
memo={
 'side':'每面前下一个、后下及后上各一个卡槽。左、右、中间使用同一件。保留原托唇、摆动限位轴座及上下定位接口。',
 'front':'拉直为 13.50 mm 等深的直梁，保留地面平齐。左右均由正面滑入同一款滑键，止退键从上面装。梁顶 Z9.8，承托主基准为侧轨 Z10。',
 'rear':'背面 Y245 齐平，屉侧直立壁 Y238.8，不设上方鼓包。底部两端旧凸脚切平至原中段 Y234.10，保留整条接地返边，后板总深 10.90 mm。后上两处从背面插，后下两处从屉内向后插。六枚直插键都从上方放入，不会从悬空的底面掉。',
 'paddle':'保留机械行程限位，不属于骨架连接件。装入后在取屉时上翻 90°。左右按原配向。',
 'key':'6 个相同的双燕尾截面，沿前端或后端直线滑入。长度 5.36 mm，槽工作面每侧名义 0.10 mm，槽深 5.65 mm。端部有导入坡。',
 'keeper':'横跨板缝同时挡住梁、侧板和滑键。5.90 mm 宽平头，头面内沉 0.14 mm。直杆挡滑键无弹舌，单侧小撬槽可提起。键自身不锁住；本上层版六个键都从正上方放入，竖直放置靠重力就位。',
 'drawer':'底板 2.8 mm、不打孔；两侧蜂窝围栏低于前后板。平直后壁、内嵌前缘抓手空白，浮雕不当作独立拉手。'
}
spec={
 'side':[('front','前下 · 双燕尾槽','正面沿 +Y 插滑键；两面同几何。',(27.5,5,5)),
         ('side','后下 · 双燕尾槽','从屉内插入导入口，沿 +Y 推入后板下方。',(27.5,234.1,4.8)),
         ('rear_end','后上 · 双燕尾槽','背面沿 −Y 插滑键；对接后板上方。',(24.4,245,95)),
         ('side','托唇与滑动基准','坐标 Z10，承托抽屉；双面相同。',(26.8,64,10)),
         ('side','原拨片轴座','沿 X 安装拨片，再通过拨片上下转动切换止挡。',(23,125,97.83)),
         ('side_top','前定位榫','原上下定位，下面配套承插槽。',(20.3,39,102.7)),
         ('side_top','后定位榫','原上下定位，下面配套承插槽。',(20.3,211,102.7)),
         ('side_top','后上止退键半座','与后板顶部的另一半对合后，从上方插片。',(25.03,243.38,100)),
         ('side','前下止退键半座','由上向下装键；显示为隐边。',(28.7,6.62,9.8)),
         ('side','后下止退键顶口','由上向下装键，与后板下部对合；先从屉内放入滑键，再推向后方。',(28.7,235.72,9.8))],
 'front':[('front','左右燕尾口①②','左右同款；滑键同时咬入对应的侧板口。',(30.4,5,5)),
          ('front','右口②','安装深度与左口一致。',(164.9,5,5)),
          ('top','左底止退座','半座与侧板拼成整孔，上面操作。',(29.5,6.62,9.8)),
          ('top','右底止退座','与左侧镜像。',(165.8,6.62,9.8))],
 'rear':[('rear_end','后上左锁③','背面插滑键，再从顶面插止退键。',(26.3,245,95)),
         ('rear_end','后上右锁④','与左同槽深和规格。',(169,245,95)),
         ('front','后下左锁⑤','屉内向 +Y 插滑键，再从上方放止退键。',(29.95,234.1,4.8)),
         ('front','后下右锁⑥','与左同槽深和规格。',(165.35,234.1,4.8)),
         ('side','内侧闭合基准','平直后壁外沿 Y238，间隙 0.80 mm。',(35,238.8,74)),
         ('top','底部齐平返边','沿用原中段 Y234.10，去掉两端台阶。顶面仍为 Z9.8，低于侧托轨 Z10。',(97.65,234.1,9.8))],
 'key':[('front','双燕尾工作肩','卡住两侧的横向与竖向；这不是偏心调紧。',(26,5.14,7.57)),
        ('top','横向止退缺口','两边装好后，止退键穿过此处限位。',(28.95,6.62,2.8))],
 'keeper':[('top','宽平头','可经相邻开口直接挑起，不需按弹舌。',(31.88,7.03,9.66)),
           ('side','原承力杆','和原座孔保持相同的承力支承，跨接两块框板。',(28.95,6.62,5.3))],
 'paddle':[('side','轴心','绕 X 轴转起 90° 后可以移出抽屉。',(20.54,125,97.83))],
 'drawer':[('side','更低侧围板','侧边只负责围挡，保持底板与滑轨接触面。',(26.15,123,81)),
           ('top','横向配合','屉宽 143.00 mm；导向净宽 144.70 mm，左右合计 1.70 mm。',(26.15,100,10)),
           ('side','平后壁','不用为原偏心轮凸台让掉两处后角。',(82,238,77)),
           ('front','Kitty 浮雕','前板实体连续，浮雕为加料而非涂色或贴图。',(97.65,7.8,43))],
}
for k,(stem,title,n) in files.items():
 f=step/(stem+'.step')
 if not f.exists() and k=='lower_coupon':continue
 q,body=inspect(f,{},'assembly' if n>1 else k);assert body['nSolids']==n,(k,body['nSolids'])
 palette={.72:(254,251,245),1.05:(61,49,53),1.14:(47,37,41),1.02:(243,189,65),1.18:(247,105,151),1.40:(207,64,113)}
 parts[k]=dict(body,title=title,**meshes(q,body['bounds'],.18,((0. if k=='drawer' else 8.),palette) if k in ('drawer','assembly') else None))
 if k not in memo:continue
 axes=['side','side_top','front','rear_end'] if k=='side' else ['front','top','side']
 if k=='rear': axes+=['rear_end']
 vv=views(q,axes,include_tangent=k in ['drawer','rear'])
 ac=[]
 for axis,title,caption,pt in spec[k]:
  view=next(v for v in vv if v['key']==axis)
  if k=='drawer':
   x,y,z=pt
   if axis=='side' and title=='更低侧围板':z=float(fit['side_rim_z_mm'])
   pt=(x-26.15,y-8,z-10)
  at=to_view(pt,view)
  assert all(-.0003<=x<=e+.0003 for x,e in zip(at,view['extent'])),(k,title,at,view['extent'])
  ac.append(dict(view=axis,name=title,text=caption,at=at,units='mm',placement='bottom' if '下' in title or '底' in title else 'top'))
 panels.append(dict(id=k,title=parts[k]['title'],mesh=k,views=vv,anchor=ac,extent=body['extent'],memo=memo[k]))
notes=['本轮彻底移除六颗偏心轮、拉杆和针孔；只有滑键与横置止退键。旧四偏心轮 3MF 不适用。后板保留上一轮的齐平返边。本轮改为同一种宽头直插键及浅座，不用弹舌、按压窗或过盈；上层版六个止退键都从顶面落入，竖直正常使用不靠柜板挡；搬运倾斜前仍应取下或托住。双燕尾工作面位置和抽屉不改。','横向间隙 0.85 mm/边；这是回到有记录的宽松规格，不是把旧偏心轮版按比例放大。','3D 和三视图从各实际 STEP 回读生成。刚性 CAD 仿真仅验证采样位置与正向拦截；插入手感、长期晃动和承载需用 PETG 小样确认。未切片。']
mf=root/'Print/Hello_Kitty_Drawer_P1S_PETG_UNSLICED.3mf'
print_data={}
if mf.exists():print_data['drawer']=dict(title='Kitty 抽屉单盘 3MF（P1S / PETG，未切片）',href='Print/'+mf.name,sha256=hashlib.sha256(mf.read_bytes()).hexdigest())
upper=root/'Print/Upper_Single_Bay_Frame_P1S_PETG_UNSLICED.3mf'
if upper.exists():print_data['upper']=dict(title='上层单格骨架和配件 · 18 件 / 1 盘 P1S PETG 未切片',href='Print/'+upper.name,sha256=hashlib.sha256(upper.read_bytes()).hexdigest())
trays=[dict(id=k,mesh=k,title=v['title']) for k,v in parts.items() if k not in memo and k!='assembly']
d=dict(parts=parts,panels=panels,trays=trays,meta=dict(build_notes=notes),fit=fit,print=print_data)
import gzip
blob=json.dumps(d,ensure_ascii=False,separators=(',',':')).encode()
(root/'QA'/'review-data.json.gz').write_bytes(gzip.compress(blob,mtime=0))
print('PASS',len(parts),'upper STEP datasets and',sum(len(p['views']) for p in panels),'exact orthographic views.')
