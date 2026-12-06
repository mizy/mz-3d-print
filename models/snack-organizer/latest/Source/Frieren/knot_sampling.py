"""Shared Greville control grid with extra resolution for the face."""
import math
def grid(samples,band=None):
 if band:
  bound0,bound1=band
  base=[i/(samples-1) for i in range(samples)]
  count=math.ceil((bound1-bound0)*(samples-1)*2.0)
  xs=sorted(set(round(x,7) for x in base+[bound0+(bound1-bound0)*i/count for i in range(1,count)]))
  xs=[x for i,x in enumerate(xs) if i in (0,len(xs)-1) or min(x-xs[i-1],xs[i+1]-x)>1e-6]
 else:xs=[i/(samples-1) for i in range(samples)]
 mult=[4]+[1]*(len(xs)-2)+[4]
 full=[x for x,m in zip(xs,mult) for _ in range(m)]
 return xs,mult,[sum(full[i+1:i+4])/3 for i in range(len(full)-4)]
def walls():
 return {
  'left': (grid(365,(.439,.645)),grid(128,(.305,.755))),
  'right':(grid(365),grid(128)),
  'front':(grid(135),grid(77))
 }
