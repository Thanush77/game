// SALTLINE world.py: a panorama's ten metres beside it seen straight from the side (tile), the road from above (ground), where to change from one to the next (seam)
#include <math.h>
#include <stdlib.h>
#include <string.h>
typedef unsigned char u8;
static inline float cl(float v,float a,float b){return v<a?a:v>b?b:v;} static inline float ss(float a,float b,float x){float t=cl((x-a)/(b-a),0,1);return t*t*(3-2*t);}
static inline void smp(const u8*p,int W,int H,float u,float v,float*o){u=u*W-.5f;v=v*H-.5f;int x=(int)floorf(u),y=(int)floorf(v);float a=u-x,b=v-y;x=((x%W)+W)%W;int x1=x+1==W?0:x+1;y=y<0?0:y>H-2?H-2:y;b=cl(b,0,1);const u8*q=p+3*(y*W+x),*r=p+3*(y*W+x1),*s=q+3*W,*t=r+3*W;for(int c=0;c<3;c++)o[c]=(q[c]*(1-a)+r[c]*a)*(1-b)+(s[c]*(1-a)+t[c]*a)*b;}
static inline float near_(const u8*m,int N,float x,float y,float z){float l=sqrtf(x*x+y*y+z*z),zz=fmaxf(z/l+.1f,0)*l,s=fabsf(x)+fabsf(y)+zz,u=((x+y)/s*.5f+.5f)*N-.5f,v=((x-y)/s*.5f+.5f)*N-.5f;u=cl(u,0,N-1.001f);v=cl(v,0,N-1.001f);int i=u,j=v;float a=u-i,b=v-j;const u8*q=m+j*N+i;return ((q[0]*(1-a)+q[1]*a)*(1-b)+(q[N]*(1-a)+q[N+1]*a)*b)/255*.3f;}
// one tile: I,F panoramas; m near map 96; fwd,right xy; side +1 right -1 left; x0: first texel's metres from the camera; out w*h*4 floats
void tile(const u8*I,const u8*F0,const u8*F1,float ft,const u8*m,const float*fw,const float*rt,float side,float x0,float zt,float ppm,int w,int h,float dref,float lo,float hi,float*out){
#pragma omp parallel for schedule(dynamic,8)
 for(int j=0;j<h;j++){float z=zt-(j+.5f)/ppm-.75f;for(int i=0;i<w;i++){float x=x0+(i+.5f)/ppm,d=dref;
  for(int k=0;k<8;k++){float X=fw[0]*x+rt[0]*side*d,Y=fw[1]*x+rt[1]*side*d,n=near_(m,96,X,Y,z);float e=cl(1/fmaxf(n,1e-3f),lo,hi);d=.5f*(d+e);}
  float X=fw[0]*x+rt[0]*side*d,Y=fw[1]*x+rt[1]*side*d,l=sqrtf(X*X+Y*Y+z*z),u=.5f-atan2f(Y,X)*.15915494f,v=acosf(z/l)*.31830989f,c[3],a0[3],a1[3];smp(I,1536,768,u,v,c);smp(F0,1536,768,u,v,a0);smp(F1,1536,768,u,v,a1);
  float df=0;for(int k=0;k<3;k++){a0[k]+=(a1[k]-a0[k])*ft;df=fmaxf(df,fabsf(c[k]-a0[k]));}
  float a=ss(4,18,df),zz=z+.75f; if(side<0)a=fmaxf(a,1-ss(.85f,1.05f,zz));else{float g=ss(-.05f,.05f,(c[1]-c[0])/fmaxf(c[1],20));a=fmaxf(a,g);a=fmaxf(a,1-ss(1.f,1.6f,zz));}
  a*=1-ss(zt-1.5f,zt-.2f,zz);          // (nothing is cut off at the strip's upper edge)
  float*o=out+4*(j*w+i);for(int k=0;k<3;k++)o[k]=cl(c[k]-(1-a)*a0[k],0,255*a);o[3]=a*255;}}}
void ground(const u8*I,const float*fw,const float*rt,float x0,float yl,float ppm,int w,int h,float*out){
#pragma omp parallel for
 for(int j=0;j<h;j++){float y=yl-(j+.5f)/ppm;for(int i=0;i<w;i++){float x=x0+(i+.5f)/ppm,X=fw[0]*x+rt[0]*y,Y=fw[1]*x+rt[1]*y,z=-.75f,l=sqrtf(X*X+Y*Y+z*z);float*o=out+4*(j*w+i);smp(I,1536,768,.5f-atan2f(Y,X)*.15915494f,acosf(z/l)*.31830989f,o);o[3]=255;}}}
// where to change from a to b within an overlap of w columns: for each row a column, the cheapest way down
void seam(const float*a,const float*b,int w,int h,float*mask){float*C=malloc(4*(size_t)w*h);int*P=malloc(4*(size_t)w*h);
 for(int j=0;j<h;j++)for(int i=0;i<w;i++){float e=0;for(int c=0;c<4;c++)e+=fabsf(a[4*(j*w+i)+c]-b[4*(j*w+i)+c]);e=e+2+.02f*fabsf(i-w*.5f);if(!j){C[i]=e;continue;}int q=i;float m=1e30;for(int k=-2;k<=2;k++){int x=i+k;if(x<0||x>=w)continue;float t=C[(j-1)*w+x]+abs(k)*.5f;if(t<m){m=t;q=x;}}C[j*w+i]=e+m;P[j*w+i]=q;}
 int x=0;for(int i=1;i<w;i++)if(C[(h-1)*w+i]<C[(h-1)*w+x])x=i;for(int j=h-1;j>=0;j--){for(int i=0;i<w;i++)mask[j*w+i]=ss(x-3.5f,x+3.5f,i);x=P[j*w+x];}free(C);free(P);}
