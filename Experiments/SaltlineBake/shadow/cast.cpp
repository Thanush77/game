// cast mesh.bin(float xyz per tri corner, n) dirs.bin(float dx,dy = ground shift per metre height) grid -> average cover
#include <cstdio>
#include <cstdlib>
#include <vector>
#include <cmath>
#include <algorithm>
#include <cstring>
typedef unsigned char uc;
int main(int c,char**v){ // tris ntri dirs(dx,dy,w) ndir X0 Y0 S GW GH out
 int n=atoi(v[2]),m=atoi(v[4]); std::vector<float> T(n*9),D(m*3); FILE*f=fopen(v[1],"rb"); fread(T.data(),36,n,f); fclose(f); f=fopen(v[3],"rb"); fread(D.data(),12,m,f); fclose(f);
 float X0=atof(v[5]),Y0=atof(v[6]),S=atof(v[7]); int W=atoi(v[8]),H=atoi(v[9]); std::vector<float> A(W*H,0.f); std::vector<uc> B(W*H);
 for(int k=0;k<m;k++){ memset(B.data(),0,B.size()); float dx=D[k*3],dy=D[k*3+1],w=D[k*3+2];
  for(int i=0;i<n;i++){ const float*t=&T[i*9]; float x[3],y[3]; for(int j=0;j<3;j++){x[j]=(t[j*3]+dx*t[j*3+2]-X0)*S; y[j]=(t[j*3+1]+dy*t[j*3+2]-Y0)*S;}
   float a=(x[1]-x[0])*(y[2]-y[0])-(x[2]-x[0])*(y[1]-y[0]); if(a==0)continue; float ia=1/a;
   int x0=std::max(0.f,ceilf(std::min({x[0],x[1],x[2]})-.5f)),x1=std::min(W-1.f,floorf(std::max({x[0],x[1],x[2]})-.5f)),y0=std::max(0.f,ceilf(std::min({y[0],y[1],y[2]})-.5f)),y1=std::min(H-1.f,floorf(std::max({y[0],y[1],y[2]})-.5f));
   for(int yy=y0;yy<=y1;yy++){ uc*b=&B[yy*W]; for(int xx=x0;xx<=x1;xx++){ if(b[xx])continue; float X=xx+.5f-x[0],Y=yy+.5f-y[0]; float p=(X*(y[2]-y[0])-(x[2]-x[0])*Y)*ia,q=((x[1]-x[0])*Y-X*(y[1]-y[0]))*ia; if(p>=0&&q>=0&&p+q<=1)b[xx]=1; } } }
  for(size_t i=0;i<A.size();i++)A[i]+=w*B[i]; }
 f=fopen(v[10],"wb"); fwrite(A.data(),4,A.size(),f); fclose(f); }
