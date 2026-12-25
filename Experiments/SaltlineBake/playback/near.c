// SALTLINE near.py: how far off (sideways of the road) stands what a camera over the road sees in each direction, from the panoramas alone: at which distance four of them show the same colour (near_), made even by paths in eight
// directions; then what one thing's distance is in the slices before and after must agree (agree: the middle one of several).
#include <math.h>
#include <string.h>
#include <stdlib.h>
#include <omp.h>
typedef unsigned char u8;
static inline void smp(const u8*p,int W,int H,float u,float v,float*o){u=u*W-.5f;v=v*H-.5f;int x=(int)floorf(u),y=(int)floorf(v);float a=u-x,b=v-y;x=((x%W)+W)%W;int x1=x+1==W?0:x+1,y1=y+1;y=y<0?0:y>H-1?H-1:y;y1=y1<0?0:y1>H-1?H-1:y1;const u8*q=p+3*(y*W+x),*r=p+3*(y*W+x1),*s=p+3*(y1*W+x),*t=p+3*(y1*W+x1);for(int c=0;c<3;c++)o[c]=(q[c]*(1-a)+r[c]*a)*(1-b)+(s[c]*(1-a)+t[c]*a)*b;}
static inline void look(const u8*p,int W,int H,float x,float y,float z,float*o){float l=1/sqrtf(x*x+y*y+z*z);smp(p,W,H,.5f-atan2f(y,x)*.15915494f,acosf(z*l)*.31830989f,o);}
static inline float ad(const float*a,const float*b){return (fabsf(a[0]-b[0])+fabsf(a[1]-b[1])+fabsf(a[2]-b[2]))/3;}
// V: 4 panoramas (the two beside the place first), off: 4 x xyz (the place minus theirs); grid w x h over azimuth and elevation e0..e1 (radians); out: index of the best (float, between), n inverse distances
void near_(const u8**V,int W,int H,const float*off,const float*right,const float*inv,int n,float hz,int w,int h,float e0,float e1,float p1,float p2,float far,float pr,float ps,float*out){
 size_t N=(size_t)w*h; float*C=malloc(4*N*n),*S=calloc(N*n,4),*T=malloc(4*N*n);
#pragma omp parallel for schedule(dynamic,4)
 for(int y=0;y<h;y++){float el=e1+(e0-e1)*(y+.5f)/h,sz=sinf(el),sr=cosf(el);for(int x=0;x<w;x++){float az=(.5f-(x+.5f)/w)*2*M_PI,dx=cosf(az)*sr,dy=sinf(az)*sr,la=fabsf(dx*right[0]+dy*right[1]),g=sz<0?-sz/hz:0;float*c=C+n*((size_t)y*w+x);
  for(int k=0;k<n;k++){float q=la*inv[k];if(q<g)q=g;if(q<1e-4f)q=1e-4f;float r=1/q,s[4][3];for(int v=0;v<4;v++)look(V[v],W,H,dx*r+off[3*v],dy*r+off[3*v+1],sz*r+off[3*v+2],s[v]);
   float m[3]={(s[0][0]+s[1][0])/2,(s[0][1]+s[1][1])/2,(s[0][2]+s[1][2])/2};float a=fminf(ad(s[0],s[1]),60),b=fminf(ad(s[2],m),60),d=fminf(ad(s[3],m),60),f=fminf(fminf(ad(s[2],s[0]),ad(s[3],s[1])),60);float L=m[0]*.3f+m[1]*.6f+m[2]*.1f,green=(m[1]-m[2])/fmaxf(m[1],8);float sky=(m[2]>m[1]*.97f&&L>70)||(L>150&&green<.12f)?1:0;if(el<.052f)sky=dx*right[0]+dy*right[1]>0?0:sky;
   int right_=dx*right[0]+dy*right[1]>0;float ed=el*57.3f,i0=right_?(ed<2?1/5.2f:ed<20?1/5.8f+(1/8.f-1/5.8f)*(ed-2)/18:ed<45?1/8.f+(1/10.5f-1/8.f)*(ed-20)/25:1/11.f):1/22.f;
   float pen=sky>.5f?ps*k:pr*fminf(fabsf(inv[k]-i0)/i0,1)*(right_?1:.35f);if(ed<-1.5f)pen=0;
   c[k]=.55f*a+.2f*fminf(b,d)+.25f*f+far*k+pen;}}}
 // a little box first
#pragma omp parallel for
 for(int y=0;y<h;y++)for(int x=0;x<w;x++)for(int k=0;k<n;k++){float s=0,q=0;for(int j=-1;j<=1;j++){int yy=y+j;if(yy<0||yy>=h)continue;for(int i=-1;i<=1;i++){int xx=(x+i+w)%w;float g=(i?.5f:1)*(j?.5f:1);s+=g*C[n*((size_t)yy*w+xx)+k];q+=g;}}T[n*((size_t)y*w+x)+k]=s/q;}
 int dirs[8][2]={{1,0},{-1,0},{0,1},{0,-1},{1,1},{-1,-1},{1,-1},{-1,1}};
#pragma omp parallel for schedule(dynamic,1)
 for(int D=0;D<8;D++){int dx=dirs[D][0],dy=dirs[D][1];float*L=malloc(4*N*n);int rounds=dy?1:2;
  for(int rr=0;rr<rounds;rr++)for(int yy=0;yy<h;yy++){int y=dy<0?h-1-yy:yy;for(int xx=0;xx<w;xx++){int x=dx<0?w-1-xx:xx,py=y-dy,px=(x-dx+w)%w;float*c=T+n*((size_t)y*w+x),*l=L+n*((size_t)y*w+x);
    if(py<0||py>=h||(!dy&&rr==0&&xx==0)){memcpy(l,c,4*n);continue;}float*p=L+n*((size_t)py*w+px),mn=1e9;for(int k=0;k<n;k++)if(p[k]<mn)mn=p[k];
    for(int k=0;k<n;k++){float b=p[k];if(k&&p[k-1]+p1<b)b=p[k-1]+p1;if(k<n-1&&p[k+1]+p1<b)b=p[k+1]+p1;if(mn+p2<b)b=mn+p2;l[k]=c[k]+b-mn;}}}
#pragma omp critical
  for(size_t i=0;i<N*n;i++)S[i]+=L[i];
  free(L);}
 for(size_t i=0;i<N;i++){float*s=S+n*i;int b=0;for(int k=1;k<n;k++)if(s[k]<s[b])b=k;float o=b;if(b>1&&b<n-1){float a=s[b-1],c=s[b+1],d=a-2*s[b]+c;if(d>1e-3f)o+=.5f*(a-c)/d;}out[i]=o;}
 free(C);free(S);free(T);}
static inline float g(const float*r,int w,int h,float u,float v){int x=(int)floorf(u+.5f),y=(int)floorf(v+.5f);x=((x%w)+w)%w;y=y<0?0:y>h-1?h-1:y;return r[y*w+x];}
void agree(const float*R,int n,int w,int h,float e0,float e1,const float*pos,const float*right,float*out,int reach){
 size_t N=(size_t)w*h;
#pragma omp parallel for schedule(dynamic,2)
 for(int i=0;i<n;i++)for(int y=0;y<h;y++){float el=e1+(e0-e1)*(y+.5f)/h,sz=sinf(el),sr=cosf(el);for(int x=0;x<w;x++){float az=(.5f-(x+.5f)/w)*2*M_PI,dx=cosf(az)*sr,dy=sinf(az)*sr,la=fabsf(dx*right[2*i]+dy*right[2*i+1]),c=R[N*i+y*w+x];
  float v[16];int m=0;v[m++]=c;float q=fmaxf(la*c,1e-4f);for(int j=-reach;j<=reach;j++){if(!j||i+j<0||i+j>=n)continue;float X=dx/q+pos[3*i]-pos[3*(i+j)],Y=dy/q+pos[3*i+1]-pos[3*(i+j)+1],Z=sz/q+pos[3*i+2]-pos[3*(i+j)+2],l=sqrtf(X*X+Y*Y+Z*Z);
   v[m++]=g(R+N*(i+j),w,h,(.5f-atan2f(Y,X)/(2*M_PI))*w-.5f,(e1-asinf(Z/l))/(e1-e0)*h-.5f);}
  for(int a=1;a<m;a++){float t=v[a];int b=a;while(b&&v[b-1]>t){v[b]=v[b-1];b--;}v[b]=t;}out[N*i+y*w+x]=m&1?v[m/2]:.5f*(v[m/2]+v[m/2-1]);}}
}
