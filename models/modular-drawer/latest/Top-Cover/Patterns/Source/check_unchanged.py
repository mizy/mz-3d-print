from pathlib import Path
import sys,json
import numpy as np
old,new=map(Path,sys.argv[1:3])
proof=json.loads((new/'validation.json').read_text())
dt=np.dtype([('n','<f4',(3,)),('v','<f4',(3,3)),('a','<u2')])
for key,row in proof.items():
 a,b=(np.memmap(folder/row['file'],mode='r',offset=84,dtype=dt) for folder in (old,new))
 def rim(q):
  p=q['v'].reshape(-1,3);p=np.unique(p,axis=0)
  x=np.abs(p[:,0]-154.3/2)-(154.3/2-4.6);y=np.abs(p[:,1]-120)-(120-4.6)
  d=4.6-np.hypot(np.maximum(x,0),np.maximum(y,0))-np.minimum(np.maximum(x,y),0)
  return p[(d<=2.6+1e-5)&(p[:,2]>=4.20-1e-5)]
 ra,rb=rim(a),rim(b)
 assert np.array_equal(ra,rb),(key,len(ra),len(rb))
 assert np.array_equal(a[:490],b[:490]),key
 row['unchanged_rim_vertices']=len(ra)
 row['unchanged_stock_shell_triangles']=490
 print(key,'rim unchanged:',len(ra),'coordinates; stock underside unchanged; edge gain',row['upper_decile_edge_gradient_gain_on_relief_heightfield'])
(new/'validation.json').write_text(json.dumps(proof,indent=2)+'\n')
