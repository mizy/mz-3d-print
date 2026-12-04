#include <fstream>
#include <vector>
#include <algorithm>
#include <cmath>
#include <limits>
#include <cstdint>
using namespace std;
int main(int argc,char**argv){
 ifstream f(argv[1],ios::binary); int n=1401,k=911; uint32_t count; f.seekg(80); f.read((char*)&count,4);
 vector<float> front(n*k,-1e6),rear(n*k,1e6);
 for(uint32_t t=0;t<count;++t){
 float q[12]; uint16_t e; f.read((char*)q,48); f.read((char*)&e,2);
 double u[3],v[3],w[3];
 for(int j=0;j<3;++j){u[j]=(q[3+j*3]+.505948186)/1.0064376*(n-1); v[j]=(q[5+j*3]+4.80525841e-10)/.65354562*(k-1); w[j]=q[4+j*3];}
 double a=u[1]-u[0],b=u[2]-u[0],c=v[1]-v[0],d=v[2]-v[0],det=a*d-b*c;
 if(abs(det)<1e-12)continue;
 for(int y=max(0,(int)ceil(min({v[0],v[1],v[2]})));y<=min(k-1,(int)floor(max({v[0],v[1],v[2]})));y++)
 for(int x=max(0,(int)ceil(min({u[0],u[1],u[2]})));x<=min(n-1,(int)floor(max({u[0],u[1],u[2]})));x++){
 double p=((x-u[0])*d-(y-v[0])*b)/det,r=((y-v[0])*a-(x-u[0])*c)/det;
 if(p< -1e-7 || r< -1e-7 || p+r>1.0000001)continue;
 float z=w[0]+p*(w[1]-w[0])+r*(w[2]-w[0]); int i=y*n+x; front[i]=max(front[i],z);rear[i]=min(rear[i],z);
 }}
 ofstream o("raster.bin",ios::binary);o.write((char*)front.data(),front.size()*4);o.write((char*)rear.data(),rear.size()*4);
}
