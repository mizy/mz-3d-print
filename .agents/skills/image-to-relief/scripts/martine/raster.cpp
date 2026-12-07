#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <limits>
#include <vector>
struct V {float x,y,r;};
int main(int argc,char**argv){
 if(argc!=8) return 2;
 int nv=atoi(argv[3]),nf=atoi(argv[4]),w=atoi(argv[5]),h=atoi(argv[6]);
 std::vector<V> verts(nv);
 FILE *in=fopen(argv[1],"rb"),*faces=fopen(argv[2],"rb");
 if(!in||!faces||fread(verts.data(),sizeof(V),nv,in)!=(size_t)nv) return 3;
 fclose(in);
 std::vector<float> z(w*h,0.f);
 std::vector<unsigned char> buf(13*65536);
 for(int first=0;first<nf;first+=65536){
  int len=std::min(65536,nf-first);
  if(fread(buf.data(),13,len,faces)!=(size_t)len) return 4;
  for(int j=0;j<len;j++){
   auto p=buf.data()+13*j;
   if(p[0]!=3) return 5;
   int idx[3]; for(int i=0;i<3;i++){auto q=p+1+4*i;idx[i]=q[0]|q[1]<<8|q[2]<<16|(uint32_t(q[3])<<24);if(idx[i]<0||idx[i]>=nv) return 6;}
   V a=verts[idx[0]],b=verts[idx[1]],c=verts[idx[2]];
   if (a.r<=0||b.r<=0||c.r<=0) continue;
   int x0=std::max(0,int(std::ceil(std::min({a.x,b.x,c.x})))), x1=std::min(w-1,int(std::floor(std::max({a.x,b.x,c.x}))));
   int y0=std::max(0,int(std::ceil(std::min({a.y,b.y,c.y})))), y1=std::min(h-1,int(std::floor(std::max({a.y,b.y,c.y}))));
   if (x0>x1||y0>y1) continue;
   double bx=b.x-a.x,by=b.y-a.y,cx=c.x-a.x,cy=c.y-a.y;
   double d=bx*cy-by*cx; if (std::abs(d)<1e-10) continue;
   for (int y=y0;y<=y1;y++) for (int x=x0;x<=x1;x++){
    double dx=x-a.x,dy=y-a.y,t=(dx*cy-dy*cx)/d,u=(bx*dy-by*dx)/d;
    if(t>=-1e-8 && u>=-1e-8 && t+u<=1.+1e-8)
     z[y*w+x]=std::max(z[y*w+x],float((1-t-u)*a.r+t*b.r+u*c.r));
   }
  }
 }
 fclose(faces);
 for (auto &r:z) r=r>0 ? 1/r : std::numeric_limits<float>::quiet_NaN();
 FILE*out=fopen(argv[7],"wb");
 return !out || fwrite(z.data(),sizeof(float),z.size(),out)!=z.size() || fclose(out);
}
