// @entry Orthographic z-buffer for STEP tessellations. Input coordinates are projected pixel x/y and physical depth.
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cassert>
#include <limits>
#include <vector>
struct P{double x,y,z;};
struct T{int32_t i,j,k;};
int main(){
  int32_t hdr[4]; if(fread(hdr,4,4,stdin)!=4) return 2;
  int w=hdr[0],h=hdr[1];std::vector<P> v(hdr[2]);std::vector<T> tris(hdr[3]);
  if(fread(v.data(),sizeof(P),v.size(),stdin)!=v.size()||
     fread(tris.data(),sizeof(T),tris.size(),stdin)!=tris.size())return 3;
  std::vector<double> d((size_t)w*h,-std::numeric_limits<double>::infinity());
  for(const auto I:tris){
    const P a=v[I.i],b=v[I.j],c=v[I.k];
    const double ux=b.x-a.x,uy=b.y-a.y,vx=c.x-a.x,vy=c.y-a.y,det=ux*vy-uy*vx;
    if(std::abs(det)<1e-12) continue;
    const int x0=std::max(0,(int)std::ceil(std::min({a.x,b.x,c.x}))), x1=std::min(w-1,(int)std::floor(std::max({a.x,b.x,c.x})));
    const int y0=std::max(0,(int)std::ceil(std::min({a.y,b.y,c.y}))), y1=std::min(h-1,(int)std::floor(std::max({a.y,b.y,c.y})));
    for(int y=y0;y<=y1;y++)for(int x=x0;x<=x1;x++){
      double s=((x-a.x)*vy-(y-a.y)*vx)/det,t=(ux*(y-a.y)-uy*(x-a.x))/det;
      if(s>=-1e-8&&t>=-1e-8&&s+t<=1+1e-8) d[y*w+x]=std::max(d[y*w+x],(1-s-t)*a.z+s*b.z+t*c.z);
    }
  }
  return fwrite(d.data(),sizeof(double),d.size(),stdout)==d.size()?0:4;
}
