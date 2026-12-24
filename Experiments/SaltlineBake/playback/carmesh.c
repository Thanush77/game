// SALTLINE carmesh.py: the car drawn and coloured on the CPU. gcc -O3 -ffast-math -shared -fPIC
#include <math.h>
#include <stdint.h>
#include <string.h>
// P: camera-space (x right,y down,z ahead) corner positions; f, cx, cy; draws nearest: z buffer (1/z), id
void ras(const float *P,const int32_t *F,int nf,float f,float cx,float cy,int W,int H,float *iz,int32_t *id,int base){
 for(int t=0;t<nf;t++){const float *a=P+3*F[3*t],*b=P+3*F[3*t+1],*c=P+3*F[3*t+2]; if(a[2]<0.05f||b[2]<0.05f||c[2]<0.05f)continue;
  float A=1/a[2],B=1/b[2],C=1/c[2],ax=cx+f*a[0]*A,ay=cy+f*a[1]*A,bx=cx+f*b[0]*B,by=cy+f*b[1]*B,dx=cx+f*c[0]*C,dy=cy+f*c[1]*C;
  float det=(bx-ax)*(dy-ay)-(dx-ax)*(by-ay); if(fabsf(det)<1e-9f)continue; float inv=1/det;
  int x0=(int)ceilf(fminf(ax,fminf(bx,dx))-0.5f),x1=(int)floorf(fmaxf(ax,fmaxf(bx,dx))-0.5f),y0=(int)ceilf(fminf(ay,fminf(by,dy))-0.5f),y1=(int)floorf(fmaxf(ay,fmaxf(by,dy))-0.5f);
  if(x0<0)x0=0; if(y0<0)y0=0; if(x1>=W)x1=W-1; if(y1>=H)y1=H-1;
  for(int y=y0;y<=y1;y++)for(int x=x0;x<=x1;x++){float px=x+0.5f-ax,py=y+0.5f-ay; float u=(px*(dy-ay)-(dx-ax)*py)*inv,v=((bx-ax)*py-px*(by-ay))*inv; if(u<-1e-5f||v<-1e-5f||u+v>1.00001f)continue; float w=A+u*(B-A)+v*(C-A); int k=y*W+x; if(w>iz[k]){iz[k]=w; id[k]=base+t;}}}
}
typedef struct{float e[3],r[3],d[3],f[3];float fpx,cx,cy;int w,h;const uint8_t*rgba;const float*dep;int dw,dh;float ds;float share;const float*depw;float off[12][2];int atlas;int group;} Src;   // d: down; dep: 1/z of the mesh from there, at ds of the size
static inline float clampf(float x,float a,float b){return x<a?a:x>b?b:x;}
static inline float sm(float a,float b,float x){float t=clampf((x-a)/(b-a),0,1);return t*t*(3-2*t);}
static inline float cmp(const Src*s,const float*D,float x,float y,float iz){          // like sample_compare, linear: 1 where nothing nearer stands
 x=x*s->ds-0.5f;y=y*s->ds-0.5f;int i=(int)floorf(x),j=(int)floorf(y);float a=x-i,b=y-j,v=0;for(int k=0;k<4;k++){int X=i+(k&1),Y=j+(k>>1);X=X<0?0:X>=s->dw?s->dw-1:X;Y=Y<0?0:Y>=s->dh?s->dh-1:Y;v+=((k&1)?a:1-a)*((k>>1)?b:1-b)*(D[Y*s->dw+X]<=iz);}return v;}
static inline void samp(const Src*s,float x,float y,float*c){x-=0.5f;y-=0.5f;int i=(int)floorf(x),j=(int)floorf(y);float a=x-i,b=y-j;c[0]=c[1]=c[2]=c[3]=0;for(int k=0;k<4;k++){int X=i+(k&1),Y=j+(k>>1);X=X<0?0:X>=s->w?s->w-1:X;Y=Y<0?0:Y>=s->h?s->h-1:Y;float w=((k&1)?a:1-a)*((k>>1)?b:1-b);const uint8_t*p=s->rgba+4*(Y*s->w+X);for(int m=0;m<4;m++)c[m]+=w*p[m];}}
static inline void sampA(const Src*s,float x,float y,float*c){if(s->atlas&&(x<0||y<0||x>s->w||y>s->h)){c[0]=c[1]=c[2]=c[3]=0;return;}samp(s,x,y,c);}
// how well source s sees the point: 0 to 1
float sees(const Src*s,int cl,const float*p,const float*n,float*xy,float soft,float bias,float cc){float q[3]={p[0]-s->e[0],p[1]-s->e[1],p[2]-s->e[2]};float z=q[0]*s->f[0]+q[1]*s->f[1]+q[2]*s->f[2];if(z<0.3f)return 0;float x=s->cx+s->fpx*(q[0]*s->r[0]+q[1]*s->r[1]+q[2]*s->r[2])/z,y=s->cy+s->fpx*(q[0]*s->d[0]+q[1]*s->d[1]+q[2]*s->d[2])/z;xy[0]=x;xy[1]=y;if(!s->atlas&&(x<0||y<0||x>s->w||y>s->h))return 0;
 float l=sqrtf(q[0]*q[0]+q[1]*q[1]+q[2]*q[2]);float c=-(q[0]*n[0]+q[1]*n[1]+q[2]*n[2])/l;float g=sm(0.0f,0.03f,c)*(cc>0?sm(0.2f,0.5f,c/fmaxf(cc,0.02f)):1);if(g<=0)return 0;
 float t=sqrtf(fmaxf(0,1-c*c))/fmaxf(c,0.08f);float b=bias+soft/s->ds*z/s->fpx*t*1.2f;if(b>0.09f)b=0.09f;float iz=1/(z-b);float v=1;float o=soft/s->ds;for(int k=0;k<4;k++){float a=cmp(s,(s->depw&&cl==1)?s->depw:s->dep,x+((k&1)?o:-o),y+((k>>1)?o:-o),iz);v=v<a?v:a;}
 return v*g;}
// a colour for every corner, looked for in one picture: sum and weight are added to (nv x 4)
void base(const float*V,const int32_t*F,int nf,const float*tn,const int32_t*VK,const Src*S,float share,float*acc){for(int t=0;t<nf;t++){float n0[3]={tn[3*t],tn[3*t+1],tn[3*t+2]};for(int k=0;k<3;k++){float p[3];for(int m=0;m<3;m++)p[m]=0.8f*V[3*F[3*t+k]+m]+0.1f*V[3*F[3*t+(k+1)%3]+m]+0.1f*V[3*F[3*t+(k+2)%3]+m];
 float n[3]={n0[0],n0[1],n0[2]},d=0,l=0;for(int m=0;m<3;m++){float q=p[m]-S->e[m];d+=q*n[m];l+=q*q;}if(d>0)for(int m=0;m<3;m++)n[m]=-n[m];float c=fabsf(d)/sqrtf(l);float xy[2];float v=sees(S,VK[F[3*t]],p,n,xy,1.0f,0.010f,0);if(v<=0)continue;float q[4];samp(S,xy[0],xy[1],q);if(q[3]<250)continue;float w=v*share*c;float*a=acc+4*F[3*t+k];for(int m=0;m<3;m++)a[m]+=w*q[m];a[3]+=w;}}}
