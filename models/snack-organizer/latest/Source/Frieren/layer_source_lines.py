"""@entry Register chosen strokes to the previously extracted source-line raster.
Use a single smooth center curve per feature, then build a physical shallow groove."""
from pathlib import Path
import sys
import numpy as np,json
from scipy.ndimage import distance_transform_edt,gaussian_filter1d,gaussian_filter,map_coordinates
from PIL import Image,ImageDraw
p=Path(__file__).parent
Z=np.load(p/'left-face-final.npy').astype(float);H,W=Z.shape
e=np.asarray(Image.open(p/'source-linework.png'))<80
assert e.shape==Z.shape
dist=distance_transform_edt(~e)
# Control points only provide semantic corridors. The actual center is selected
# against the extracted original strokes using smooth monotone offsets.
data=[
 ('上眼睑',[(759,107),(768,110),(783,112),(786,120)],.10,.54),
 ('眼睑折线',[(765,105),(769,104),(779,105),(788,112)],.065,.53),
 ('眉毛',[(779,94),(784,94),(790,97),(796,101)],.08,.57),
 ('虹膜左下沿',[(771,115),(767,121),(770,128),(778,129)],.092,.55),
 ('唇缝',[(778,156),(782,158),(788,159),(791,159)],.10,.56),
 ('额前发丝',[(742,96),(761,89),(790,77),(804,64)],.090,.65),
 ('头顶发弧',[(702,41),(716,48),(742,59),(758,60)],.080,.60),
 ('长发内部 1',[(488,161),(537,133),(580,128),(618,80)],.090,.63),
 ('长发内部 2',[(485,226),(498,181),(566,179),(613,151)],.11,.67),
 ('长发内部 3',[(524,246),(532,214),(603,212),(631,172)],.10,.61),
 ('衣领折线',[(668,175),(687,181),(710,189),(735,196)],.080,.58),
 ('手指',[(820,223),(829,223),(841,223),(848,224)],.07,.56),
]
t=np.linspace(0.,1.,110)
def bez(g):return ((1-t)**3)[:,None]*g[0]+(3*t*(1-t)**2)[:,None]*g[1]+(3*t*t*(1-t))[:,None]*g[2]+(t*t*t)[:,None]*g[3]
before=Z.copy(); depths=np.zeros_like(Z); inks=Image.new('L',(W,H)); dr=ImageDraw.Draw(inks)
metrics=[];svg=[]
for name,controls,depth,width in data:
 base=bez(np.array(controls))
 tangent=np.gradient(base,axis=0);normal=tangent[:,[1,0]]*[-1,1]
 normal/=np.maximum(np.linalg.norm(normal,axis=1,keepdims=True),1e-8)
 offsets=np.linspace(-4.2,4.2,25);points=base[:,None,:]+normal[:,None,:]*offsets[None,:,None]
 cost=np.minimum(map_coordinates(dist,[points[:,:,1],points[:,:,0]],order=1),8)**1.7+.075*offsets**2
 dp=np.empty_like(cost);prev=np.zeros(cost.shape,dtype=np.int16);dp[0]=cost[0]
 smooth=(offsets[:,None]-offsets[None,:])**2*.80
 for i in range(1,len(t)):
  m=dp[i-1,:,None]+smooth;prev[i]=np.argmin(m,axis=0);dp[i]=cost[i]+np.min(m,axis=0)
 ids=np.zeros(len(t),int);ids[-1]=np.argmin(dp[-1])
 for i in range(len(t)-1,0,-1):ids[i-1]=prev[i,ids[i]]
 ds=gaussian_filter1d(offsets[ids],3.3)
 ctr=base+normal*ds[:,None]
 support=map_coordinates(dist,[ctr[:,1],ctr[:,0]],order=1)
 # Keep only registration-supported features and record residuals.
 if np.mean(support<3.5)<.50:continue
 YY,XX=np.ogrid[:H,:W];d2=np.full(Z.shape,1.e8)
 for x,y in ctr:
  np.minimum(d2,(XX-x)**2+(YY-y)**2,out=d2)
 g=np.exp(-.5*d2/((width/.22)/2.355)**2)*depth
 g*=np.clip((before-.15)*9,0,1)
 depths=np.maximum(depths,g)
 dr.line([tuple(z) for z in ctr],fill=255,width=2)
 svg.append('<path d="M'+' L'.join(f'{x:.2f} {y:.2f}' for x,y in ctr[::2])+'" />')
 metrics.append({'feature':name,'width_half_max_mm':width,'added_cut_mm':depth,'source_registration_px_median':round(float(np.median(support)),3),'source_supported_fraction':round(float(np.mean(support<3.5)),3)})
assert len(metrics)>=7
final=np.clip(before-gaussian_filter(depths,.32),0,.779)
assert np.max(np.abs(final-before))<=.112
np.save(p/'left-face-final.npy',final.astype('float32'))
np.save(p/'added_stroke_depth.npy',depths.astype('float32'))
inks.save(p/'selected_source_strokes.png')
(p/'Source_Lines_Registered.svg').write_text(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}"><g fill="none" stroke="#282822" stroke-width="1.25" stroke-linecap="round">{"".join(svg)}</g></svg>')
(p/'source_line_registration.json').write_text(json.dumps({'source':'approved drawing extracted left contour','source_pitch_mm':.22,'nominal_change_mm':[0,.11],'strokes':metrics},ensure_ascii=False,indent=2)+'\n')
