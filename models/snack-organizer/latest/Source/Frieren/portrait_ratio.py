"""@entry Keep the approved portrait and nearby flowers isotropic in the new layout."""
from pathlib import Path
import numpy as np,json
from scipy.ndimage import map_coordinates,distance_transform_edt,gaussian_filter
p=Path(__file__).parent
q=np.load(p/'left.npy').astype(float)
h,w=q.shape; Y,X=np.mgrid[:h,:w]
def stroke(points,delta,width_px):
 d2=np.full(q.shape,1.e7)
 for t in np.linspace(0,1,92):
    x,y=sum(k*np.asarray(v) for k,v in zip(((1-t)**3,3*t*(1-t)**2,3*t*t*(1-t),t**3),points))
    np.minimum(d2,(X-x)**2+(Y-y)**2,out=d2)
 a=np.exp(-.5*d2/(width_px**2))
 # Preserve source silhouette; do not introduce any ridge in negative space.
 q[:]=np.clip(q+delta*a*np.clip((q-.075)*9.,0,1),0,.778)
for pts,d,r in [
  ([(468,237),(465,166),(580,164),(626,109)],-.17,2.0),
  ([(489,257),(477,211),(527,190),(586,174)],-.20,2.1),
  ([(514,259),(510,203),(591,204),(627,159)],-.18,2.15),
  ([(540,258),(540,216),(613,211),(638,175)],-.21,1.95),
  ([(568,259),(568,231),(629,209),(642,185)],-.16,1.8),
  ([(479,153),(483,102),(563,94),(592,76)],-.17,1.8),
  ([(528,143),(588,124),(614,72),(652,46)],-.21,2.3),
  ([(588,130),(637,107),(660,61),(692,41)],-.22,2.2),
  ([(686,46),(692,60),(708,71),(724,78)],-.16,1.8),
  ([(711,37),(722,53),(740,65),(754,66)],-.15,1.7),
  ([(684,124),(689,133),(696,142),(700,143)],-.13,1.6),
  ([(645,72),(662,76),(692,87),(715,104)],.23,1.85),
  ([(715,104),(724,124),(719,140),(717,148)],-.17,1.55),
  ([(757,110),(767,111),(780,116),(788,122)],.29,1.8),
  ([(769,114),(762,125),(769,132),(779,133)],-.23,1.72),
  ([(779,133),(783,131),(784,125),(785,122)],-.13,1.6),
  ([(777,94),(783,95),(792,98),(797,102)],.15,1.7),
  ([(780,157),(783,159),(787,159),(790,160)],-.19,1.6),
  ([(666,164),(685,175),(708,181),(729,187)],.17,2.15),
  ([(662,175),(679,185),(709,193),(730,200)],.14,2.1),
  ([(605,237),(631,212),(647,206),(677,206)],.12,2.25),
]:
 stroke(pts,d,r)
# Suppress image-light haze outside supported contours. Preserve rounded raised masses.
q=np.clip(q,0,.779)
np.save(p/'left-clear.npy',q.astype('float32'))
