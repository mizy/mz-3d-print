"""Review at true calibrated STEP heights (not model appearance alone)."""
import json
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
from scipy.ndimage import gaussian_filter,binary_erosion
import numpy as np
d=np.load('tier-audit-fields.npz')
src=Image.open('source.png').convert('RGB')
I=np.array(src.convert('L'),dtype=float)/255
z=np.array(json.loads(Path('step-height.json').read_text()))
assert z.shape==I.shape
before=d['prev']; audit={}
for name,level in [('face',1.04),('hair',1.84)]:
 m=binary_erosion(d['inner'+name],iterations=3)
 clean=m&(d['line']<.035)
 dark=m&(I<=np.quantile(I[m],.25))
 lit=m&(I>=np.quantile(I[m],.75))
 audit[name]={'target_mm':level,'safe_interior_points':int(m.sum()),'unengraved_points':int(clean.sum()),
 'readback_extent_unengraved_mm':[round(float(v),4) for v in np.quantile(z[clean],[.02,.5,.98])],
 'readback_max_excess_mm':round(float((z[m]-(level+.015)).max()),4),
 'dark_quartile_median_mm':round(float(np.median(z[dark])),4),'bright_quartile_median_mm':round(float(np.median(z[lit])),4)}
 assert audit[name]['unengraved_points']>500
 assert audit[name]['readback_max_excess_mm']<.028,(name,audit)
 assert abs(audit[name]['readback_extent_unengraved_mm'][1]-level-.015)<.045,(name,audit)
print(audit,flush=True)
Path('two-tier-report.json').write_text(json.dumps(dict(geometry='sampled from reopened STEP on the registered pixel grid',tiers=audit,grooves='negative-only, caps .23 mm face/.20 mm hair; border bevels not included in plateau checks'),indent=2)+'\n')
def shade(h,sgn):
 y,x=np.gradient(h,.34,.34);n=np.stack([-x,y,np.ones_like(x)],-1);n/=np.linalg.norm(n,axis=-1,keepdims=True)
 v=np.clip(.31+.69*(n@np.array([sgn*.54,.49,.683])),.1,1)
 return Image.fromarray(np.uint8(v**.79*255)).convert('RGB')
p=np.array(src);f=d['face'];g=d['hair'];p[f]=(p[f]*.48+np.array([253,172,108])*.52).astype('uint8');p[g]=(p[g]*.48+np.array([83,185,240])*.52).astype('uint8')
v=[('原设计图',src),('原图自动分区 · 橙色脸部 / 蓝色头发',Image.fromarray(p)),('旧连续深度 · 参考',shade(before,-1)),('两档模型 · STEP 回读 · 同向打光',shade(z,-1)),('两档模型 · STEP 回读 · 反向打光',shade(z,1))]
board=Image.new('RGB',(1230,1340),'#f7f6f2');draw=ImageDraw.Draw(board)
font=ImageFont.truetype('/System/Library/Fonts/STHeiti Medium.ttc',21)
for k,(name,img) in enumerate(v):
 y=53+k*253
 draw.text((24,y-28),name,font=font,fill='#282e2b')
 board.paste(img.resize((780,218),Image.Resampling.LANCZOS),(24,y))
 board.paste(img.crop((325,20,514,165)).resize((389,209),Image.Resampling.LANCZOS),(820,y))
board.save('two-tier-exact.jpg',quality=94,optimize=True)
