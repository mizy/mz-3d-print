"""Generate draft review data from readback STEP BRep, not an approximate sketch."""
import gzip,json,sys
from pathlib import Path
from report_geometry import inspect,meshes,views,to_view
root=Path(sys.argv[1]);step=root/'STEP'
parts={}; panels=[]
files={
 'closed':('00_Top_Drop_Closed_Assembly','上插草案｜单格闭合总成（含原 Kitty 抽屉）',13),
 'frame':('00_Top_Drop_Frame','上插草案｜单格骨架（12 件）',12),
 'two_bay':('00_Top_Drop_Two_Bay_Frame','上插草案｜两格共用中侧板',23),
 'side':('01_Universal_Side_Panel','草案 01｜通用侧板',1),
 'front':('02_Front_Beam','草案 02｜前梁',1),
 'rear':('03_Rear_Board','草案 03｜齐背后板',1),
 'paddle':('04_Original_Drawer_Paddle','共用 04｜原抽屉限位拨片',1),
 'key':('05_Top_Drop_Key','草案 05｜实心上插燕尾键',1),
 'rear_upper_coupon':('09_Rear_Upper_Coupon','草案 09｜后上三件小样',3),
 'front_coupon':('10_Front_Lower_Coupon','草案 10｜前下三件小样',3),
 'rear_lower_coupon':('11_Rear_Lower_Coupon','草案 11｜后下三件小样',3),
}
memo={
 'side':'两面接口一致。每一面有前下、后下、后上三个上插半槽。保留抽屉托轨、可旋拨片及上下叠装接口。',
 'front':'保持 137.40 × 13.50 × 9.80 mm 直梁，两端从上方操作，盲槽底位于 Z2.00。',
 'rear':'外背 Y245.00 不动；屉侧竖面 Y238.80 不动。为了后下燕尾槽口前方不只剩一层薄皮，低处整条托唇内伸 1.40 mm，到 Y232.70；托唇顶不超过 Z9.80。',
 'paddle':'原拨片仍控制抽屉行程，不承担框架燕尾止退；完全取屉时照旧上翻。',
 'key':'六处同一实体截面；上下直插。截面 7.00 × 4.10 mm，长 7.60 mm，实心收腰 2.70 mm；截面转角 R0.28。取消横向穿孔；只在宽头的一端留浅台阶，薄片可从顶端提取。'
}
spec={
 'side':[('side_top','前下半槽','中心 Y11.75，从 +Z 一侧装入；每面相同。',(28.95,13.22,10)),
         ('side_top','后下半槽','中心 Y236.53，先移出抽屉；每面相同。',(28.95,238.00,10)),
         ('side_top','后上半槽','中心 Y241.90，从顶部装入；有上层覆盖时先移开上层。',(25.30,243.37,100)),
         ('side','托轨支撑面','Z10.00，保留原屉滑动基准。',(27.7,64,10)),
         ('side','原限位轴座','原规格保持不变。',(23,125,97.83)),
         ('side','前叠装榫','原定位榫；下侧有配套槽。',(20.3,39,102.7)),
         ('side','后叠装榫','原定位榫；下侧有配套槽。',(20.3,211,102.7))],
 'front':[('top','前下左槽','从顶面装；两半槽和侧板对合。',(32.56,12.30,9.80)),
          ('top','前下右槽','与左端镜像；槽底 Z2.00。',(162.74,12.30,9.80))],
 'rear':[('top','后上左槽','从顶面装，槽底 Z92.20。',(28.91,242.45,100)),
         ('top','后上右槽','与左端镜像。',(166.39,242.45,100)),
         ('top','后下左槽','在内侧托唇上，从屉内上方直插。',(32.56,235.90,9.8)),
         ('top','后下右槽','与左端镜像。',(162.74,235.90,9.8)),
         ('front','下返边','前缘 Y232.70，齐平整条不留旧凸脚。',(97.65,232.7,9.8)),
         ('side','外背基准','Y245.00，外背不加厚或突出。',(97.65,245,75))],
 'paddle':[('side','原轴心','仍沿 X 轴转动。',(20.54,125,97.83))],
 'key':[('top','实体薄腰','宽 2.70 mm，不再有穿过中间的止退孔。',(28.95,13.10,9.60)),
        ('top','提取边','浅台阶在宽头，不切断承力薄腰。',(31.21,11.3,8.95)),
        ('side','导入','底端 0.48 mm 高导坡，装入时向下。',(28.95,13.1,2.48))]
}
for k,(stem,title,n) in files.items():
 q,body=inspect(step/(stem+'.step'),{},'assembly' if n>1 else k);assert body['nSolids']==n,(k,body['nSolids'])
 palette={.72:(254,251,245),1.05:(61,49,53),1.14:(47,37,41),1.02:(243,189,65),1.18:(247,105,151),1.40:(207,64,113)}
 parts[k]=dict(body,title=title,**meshes(q,body['bounds'],.17,(8.,palette) if k=='closed' else None))
 if k not in memo:continue
 axes=['front','side_top' if k=='side' else 'top','side']
 if k in ('side','rear'):axes.append('rear_end')
 vv=views(q,axes)
 ac=[]
 for axis,title,caption,pt in spec[k]:
  view=next(v for v in vv if v['key']==axis);at=to_view(pt,view)
  assert all(-.0003<=x<=e+.0003 for x,e in zip(at,view['extent'])),(k,title,at,view['extent'])
  ac.append(dict(view=axis,name=title,text=caption,at=at,units='mm',placement='bottom' if ('下' in title or '底' in title) else 'top'))
 panels.append(dict(id=k,title=parts[k]['title'],mesh=k,views=vv,anchor=ac,extent=body['extent'],memo=memo[k]))
b=json.dumps(dict(parts=parts,panels=panels),ensure_ascii=False,separators=(',',':')).encode()
(root/'QA'/'review-data.json.gz').write_bytes(gzip.compress(b,mtime=0))
print('PASS',len(parts),'STEP with',sum(len(p['views']) for p in panels),'orthographic views')
