"""Generate strictly projected drawings and interactive data from directed-insertion STEP."""
import gzip,json,sys
from pathlib import Path
from report_geometry import inspect,meshes,views,to_view
root=Path(sys.argv[1]); step=root/'STEP';parts={};panels=[]
files={
 'frame':('00_Integrated_Tenon_Frame','单格骨架总装',6),
 'two_bay':('00_Integrated_Tenon_Two_Bay_Frame','双格骨架总装 · 共用中侧板',11),
 'side':('01_Universal_Side_Sockets','通用侧板',1),
 'front':('02_Front_Integrated_Tenons','前梁 · 一体燕尾榫',1),
 'rear':('03_Rear_Integrated_Tenons','后板 · 一体燕尾榫',1),
 'paddle':('04_Original_Drawer_Paddle','抽屉限位拨片',1),
}
memo={
 'side':'两面接口一致。同一块侧板可用在左右外侧，也可同时连接两个抽屉格。托轨、拨片轴座和叠装接口保持。',
 'front':'一体前梁自带两端燕尾榫，齐头从上方插入侧板；不再向梁里塞独立连接键。',
 'rear':'同一后板带四个一体燕尾榫，对准两边的后上槽和后下槽后整块向下就位，外背包络保持。',
 'paddle':'原拨片仍用于限制抽屉拉出行程，不承担骨架连接。',
}
spec={
 'side':[('side_top','前下槽','Y11.75，两面共用同一槽形。',(28.95,13.22,10)),
         ('side_top','后下槽','Y236.53，配后板下榫。',(28.95,238.00,10)),
         ('side_top','后上槽','Y241.90，配后板上榫。',(25.30,243.37,100)),
         ('side','托轨支撑面','Z10.00，保持抽屉的滑动基准。',(27.7,64,10)),
         ('side','限位轴座','原尺寸保持。',(23,125,97.83)),
         ('side','前叠装榫','原定位榫和底部配套槽保留。',(20.3,39,102.7)),
         ('side','后叠装榫','原定位榫和底部配套槽保留。',(20.3,211,102.7))],
 'front':[('top','前下左榫','与梁一体，导入斜面在底端。',(25.53,11.75,9.60)),
          ('top','前下右榫','左右镜像，可共用同一款侧板。',(169.77,11.75,9.60))],
 'rear':[('top','后上左榫','直接进入侧板后上槽。',(21.88,241.90,99.80)),
         ('top','后上右榫','与后上左榫镜像。',(173.42,241.90,99.80)),
         ('top','后下左榫','和上榫同时下插，无附加小件。',(25.53,236.53,9.60)),
         ('top','后下右榫','与后下左榫镜像。',(169.77,236.53,9.60)),
         ('front','下返边','保留托唇下沿及其抽屉净隙。',(97.65,232.70,9.80)),
         ('side','外背基准','Y245.00，不向背后加厚。',(97.65,245,75))],
 'paddle':[('side','限位轴心','沿 X 轴转动。',(20.54,125,97.83))],
}
for k,(stem,title,n) in files.items():
 q,info=inspect(step/(stem+'.step'),{},'assembly' if n>1 else k)
 assert info['nSolids']==n,(k,info)
 parts[k]=dict(info,title=title,**meshes(q,info['bounds'],.17))
 if k not in memo:continue
 axes=['front','side_top' if k=='side' else 'top','side']
 if k in ('side','rear'):axes.append('rear_end')
 vv=views(q,axes)
 marks=[]
 for axis,name,caption,p in spec[k]:
  v=next(v for v in vv if v['key']==axis);at=to_view(p,v)
  assert all(-.0003<=x<=e+.0003 for x,e in zip(at,v['extent'])),(k,name,at,v['extent'])
  marks.append(dict(view=axis,name=name,text=caption,at=at,units='mm',placement='bottom' if '下' in name else 'top'))
 panels.append(dict(id=k,title=title,mesh=k,views=vv,anchor=marks,extent=info['extent'],memo=memo[k]))
(root/'QA'/'review-data.json.gz').write_bytes(gzip.compress(json.dumps(dict(parts=parts,panels=panels),ensure_ascii=False,separators=(',',':')).encode(),mtime=0))
print('PASS',len(parts),'STEP models and',sum(len(p['views']) for p in panels),'orthographic views')
