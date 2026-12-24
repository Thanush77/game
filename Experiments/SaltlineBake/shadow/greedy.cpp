// keep the fewest triangles whose flattened shapes cover the same ground from every heading. tris ntri dirs ndir X0 Y0 S W H order(int) out(uc keep)
#include <cstdio>
#include <cstdlib>
#include <vector>
#include <cmath>
#include <algorithm>
typedef unsigned char uc;
int main(int c,char**v){ int n=atoi(v[2]),m=atoi(v[4]); std::vector<float> T(n*9),D(m*3); FILE*f=fopen(v[1],"rb"); (void)!fread(T.data(),36,n,f); fclose(f); f=fopen(v[3],"rb"); (void)!fread(D.data(),12,m,f); fclose(f);
 float X0=atof(v[5]),Y0=atof(v[6]),S=atof(v[7]); int W=atoi(v[8]),H=atoi(v[9]); std::vector<uc> K(n,0); int need=atoi(v[11]);
 std::vector<std::vector<uc>> B(m,std::vector<uc>(W*H,0));
 for(int i=0;i<n;i++){ const float*t=&T[i*9]; int fresh=0; for(int pass=0;pass<2;pass++){ if(pass==1&&!K[i])break; for(int k=0;k<m;k++){ float dx=D[k*3],dy=D[k*3+1]; uc*b0=B[k].data(); float x[3],y[3]; for(int j=0;j<3;j++){x[j]=(t[j*3]+dx*t[j*3+2]-X0)*S; y[j]=(t[j*3+1]+dy*t[j*3+2]-Y0)*S;}
   float a=(x[1]-x[0])*(y[2]-y[0])-(x[2]-x[0])*(y[1]-y[0]); if(a==0)continue; float ia=1/a;
   int x0=std::max(0.f,ceilf(std::min({x[0],x[1],x[2]})-.5f)),x1=std::min(W-1.f,floorf(std::max({x[0],x[1],x[2]})-.5f)),y0=std::max(0.f,ceilf(std::min({y[0],y[1],y[2]})-.5f)),y1=std::min(H-1.f,floorf(std::max({y[0],y[1],y[2]})-.5f));
   for(int yy=y0;yy<=y1;yy++){ uc*b=b0+yy*W; for(int xx=x0;xx<=x1;xx++){ if(b[xx])continue; float X=xx+.5f-x[0],Y=yy+.5f-y[0]; float p=(X*(y[2]-y[0])-(x[2]-x[0])*Y)*ia,q=((x[1]-x[0])*Y-X*(y[1]-y[0]))*ia; if(p>=0&&q>=0&&p+q<=1){ if(pass)b[xx]=1; else fresh++; } } } } if(!pass&&fresh>=need)K[i]=1; } }
 f=fopen(v[10],"wb"); fwrite(K.data(),1,n,f); fclose(f); }
