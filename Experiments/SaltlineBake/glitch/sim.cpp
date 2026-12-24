// The phone's drawing of the cloud's pictures (Playback.swift, 24 December: sorted, one, soft, sheen, mix 0..0.45), on the processor, without wind and car.
// stdin: lines "k NAME" load view into slot; "f a b w lone px py pz rx ry rz ux uy uz fx fy fz tan out extra..." : see main
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <cmath>
#include <vector>
#include <string>
#include <map>
#include <algorithm>
#include <cstdint>
#include <iostream>
#include <sstream>
struct V3{float x,y,z;}; static V3 operator+(V3 a,V3 b){return{a.x+b.x,a.y+b.y,a.z+b.z};} static V3 operator-(V3 a,V3 b){return{a.x-b.x,a.y-b.y,a.z-b.z};} static V3 operator*(V3 a,float s){return{a.x*s,a.y*s,a.z*s};} static float dot(V3 a,V3 b){return a.x*b.x+a.y*b.y+a.z*b.z;} static V3 norm(V3 a){return a*(1/sqrtf(dot(a,a)));}
#pragma pack(push,1)
struct Q{uint16_t x,y,s,k;float h,hx,hy;};
#pragma pack(pop)
struct Pic{int w=0,h=0;std::vector<uint8_t>d;};
struct View{V3 pos,r,u,f;int front,back;std::vector<Q>q;std::vector<int>order;Pic p,b;};
static float SW=3264,SH=1536,TH=.86f,TV=.4047058823529412f,GROW=.75f; static bool SHEEN=true;
static std::vector<uint8_t> rd(const std::string&n){FILE*f=fopen(n.c_str(),"rb");std::vector<uint8_t>b;if(!f)return b;fseek(f,0,2);b.resize(ftell(f));rewind(f);if(fread(b.data(),1,b.size(),f)!=b.size())b.clear();fclose(f);return b;}
static Pic pic(const std::string&n){Pic p;auto b=rd(n);if(b.size()<8)return p;int32_t s[2];memcpy(s,b.data(),8);p.w=s[0];p.h=s[1];p.d.assign(b.begin()+8,b.end());return p;}
static float ss(float a,float b,float x){float t=(x-a)/(b-a);t=t<0?0:t>1?1:t;return t*t*(3-2*t);}
static float sheen(V3 d){const V3 sun{-.37489f,.55580f,.74198f};float g=1-std::clamp(-d.z,0.f,1.f),n=std::clamp(norm(sun-d).z,0.f,1.f),s=dot(d,sun);float g2=g*g,n4=n*n;n4*=n4;float n16=n4*n4;n16*=n16;float n64=n16*n16;n64*=n64;return .4523f*g2-.2659f*g2*g2*g+.1771f*n4+.3415f*n16-.0947f*n64-.1492f*s+.4567f*s*s+.9262f*s*s*s;}
struct Px{float r,g,b,a;}; struct Cam{V3 p,r,u,f;float t;};
static void look(const Pic&p,float u,float v,float*o){float x=u*p.w-.5f,y=v*p.h-.5f;int i=floorf(x),j=floorf(y);float a=x-i,b=y-j;int i0=std::clamp(i,0,p.w-1),i1=std::clamp(i+1,0,p.w-1),j0=std::clamp(j,0,p.h-1),j1=std::clamp(j+1,0,p.h-1);const uint8_t*A=&p.d[(size_t)(j0*p.w+i0)*4],*B=&p.d[(size_t)(j0*p.w+i1)*4],*C=&p.d[(size_t)(j1*p.w+i0)*4],*D=&p.d[(size_t)(j1*p.w+i1)*4];float w0=(1-a)*(1-b),w1=a*(1-b),w2=(1-a)*b,w3=a*b;for(int e=0;e<4;e++)o[e]=(A[e]*w0+B[e]*w1+C[e]*w2+D[e]*w3)*(1/255.f);}
static float rim(float u,float v){float a=ss(0,.04f,u)*ss(0,.04f,1-u),b=ss(0,.04f,v)*ss(0,.04f,1-v);return std::max(a*b,.002f);}
struct Out{int W,H;std::vector<Px>a,b;std::vector<float>z;};
// cls: kinds 0 still 1 wind 2 water 3 cut 4 cut wind (from q.k), rims 0/1/2; to 0: a, b cleared; 1: b; 2: a. back: what lies behind
static bool WEDGE; static float WX; static const View*SEEN=0;
static void pass(Out&o,const View&v,const Cam&c,float nearer,bool back,int rims,int to){
  const Pic&P=back?v.b:v.p; if(P.w==0)return; float F=o.W*.5f/c.t; V3 d0=v.pos-c.p; const float rx=.04f*SW+2,ry=.04f*SH+2; int n0=back?v.front:0,n1=back?v.front+v.back:v.front; bool softw=!back&&to==1;
  for(int qi=n0;qi<n1;qi++){const Q&q=v.q[back?qi:v.order[qi]];float s=q.s,x0=q.x,y0=q.y;bool inside=x0>rx&&x0+s<SW-rx&&y0>ry&&y0+s<SH-ry;if(rims==0&&!inside)continue;if(rims==1&&inside)continue;
    if(WEDGE&&q.h>.27f&&!back)continue;if(WEDGE){float mx=x0+s*.5f-SW*.5f,my=y0+s*.5f-SH*.5f;if(getenv("FILT")&&(my<.1f*SH||mx*WX<.16f*SW))continue;}
    float hm=q.h+(fabsf(q.hx)+fabsf(q.hy))*s*.5f;if(!back&&hm>.09f&&!getenv("NOCLOSE")){float cx=x0+s*.5f-SW*.5f,cy=y0+s*.5f-SH*.5f;V3 dir=v.f+v.r*(cx*2/SW*TH)-v.u*(cy*2/SH*TV);V3 at=v.pos+dir*(1/hm);float d=dot(at-c.p,c.f);if(d<2.8f&&at.z-(v.pos.z-1.9f)>1.f)continue;}int kk=q.k&7;float Hh[4];float X[4],Y[4],Zv[4],Wv[4],U[4],Vv[4],G[4];bool ok=true;
    for(int i=0;i<4;i++){float ox=(i==1||i==2)?s+GROW:-GROW,oy=i>=2?s+GROW:-GROW,px=x0+ox,py=y0+oy;float h=std::max(q.h+q.hx*(ox-s*.5f)+q.hy*(oy-s*.5f),0.f);U[i]=px/SW;Vv[i]=py/SH;V3 dir=v.f+v.r*((U[i]*2-1)*TH)-v.u*((Vv[i]*2-1)*TV);Hh[i]=h;V3 p=d0*h+dir;float w=dot(p,c.f);if(w<=1e-4f){ok=false;break;}X[i]=o.W*.5f+dot(p,c.r)/w*F;Y[i]=o.H*.5f-dot(p,c.u)/w*F;Zv[i]=1-.8f*(.3048f*nearer)*h/w;Wv[i]=1/w;
      G[i]=1;if(SHEEN&&!back&&h>.03f){V3 at=v.pos+dir*(1/h);float ww=(1-ss(.35f,.6f,fabsf(at.z-(v.pos.z-1.9f))))*ss(.03f,.06f,h);if(ww>0)G[i]=std::clamp(expf((sheen(norm(at-c.p))-sheen(norm(dir)))*ww),.7f,1.4f);}}
    if(!ok)continue;float mnx=std::min({X[0],X[1],X[2],X[3]}),mxx=std::max({X[0],X[1],X[2],X[3]}),mny=std::min({Y[0],Y[1],Y[2],Y[3]}),mxy=std::max({Y[0],Y[1],Y[2],Y[3]});if(mxx<0||mxy<0||mnx>o.W||mny>o.H)continue;
    float bx0=(x0+.5f)/SW,by0=(y0+.5f)/SH,bx1=(x0+s-.5f)/SW,by1=(y0+s-.5f)/SH;bool cut=!back&&(kk==1||kk==2);float side=kk==1?1:-1,tr=back?(kk==3?.004f:kk==4?.0005f:1):1;
    static const int T[2][3]={{0,1,2},{0,2,3}};
    for(auto&t:T){int A=t[0],B=t[1],C=t[2];float ar=(X[B]-X[A])*(Y[C]-Y[A])-(X[C]-X[A])*(Y[B]-Y[A]);if(fabsf(ar)<1e-7f)continue;float ia=1/ar;int xa=std::max(0.f,floorf(std::min({X[A],X[B],X[C]}))),xb=std::min(o.W-1.f,ceilf(std::max({X[A],X[B],X[C]}))),ya=std::max(0.f,floorf(std::min({Y[A],Y[B],Y[C]}))),yb=std::min(o.H-1.f,ceilf(std::max({Y[A],Y[B],Y[C]})));
      float ru=0,rv=0;if(softw){float ax=(X[C]-X[A])*ia,ay=(Y[C]-Y[A])*ia,bx=(X[B]-X[A])*ia,by=(Y[B]-Y[A])*ia;float dudx=(U[B]-U[A])*ay-(U[C]-U[A])*by,dudy=-(U[B]-U[A])*ax+(U[C]-U[A])*bx,dvdx=(Vv[B]-Vv[A])*ay-(Vv[C]-Vv[A])*by,dvdy=-(Vv[B]-Vv[A])*ax+(Vv[C]-Vv[A])*bx;ru=std::max(fabsf(dudx)+fabsf(dudy)-1/SW,0.f)*.75f+.18f/SW;rv=std::max(fabsf(dvdx)+fabsf(dvdy)-1/SH,0.f)*.75f+.18f/SH;}
      for(int y=ya;y<=yb;y++)for(int x=xa;x<=xb;x++){float fx=x+.5f-X[A],fy=y+.5f-Y[A],l1=(fx*(Y[C]-Y[A])-(X[C]-X[A])*fy)*ia,l2=((X[B]-X[A])*fy-fx*(Y[B]-Y[A]))*ia,l0=1-l1-l2;if(l0<0||l1<0||l2<0)continue;size_t i=(size_t)y*o.W+x;float z=Zv[A]*l0+Zv[B]*l1+Zv[C]*l2;if(z>o.z[i])continue;
        float w0=l0*Wv[A],w1=l1*Wv[B],w2=l2*Wv[C],w=1/(w0+w1+w2);float u=(U[A]*w0+U[B]*w1+U[C]*w2)*w,vv=(Vv[A]*w0+Vv[B]*w1+Vv[C]*w2)*w,g=(G[A]*w0+G[B]*w1+G[C]*w2)*w;float c4[4];
        if(back){if((to==2?o.a[i].a:o.b[i].a)>.3f)continue;look(P,u,vv,c4);}
        else if(cut){look(P,std::clamp(u,bx0,bx1),std::clamp(vv,by0,by1),c4);if((c4[3]-.5f)*side<0)continue;if(softw){float e[4],f[4];look(P,std::clamp(u-ru,bx0,bx1),std::clamp(vv-rv,by0,by1),e);look(P,std::clamp(u+ru,bx0,bx1),std::clamp(vv+rv,by0,by1),f);for(int k=0;k<3;k++)c4[k]=(e[k]+f[k])*.5f;}}
        else if(softw){float f[4];look(P,u-ru,vv-rv,c4);look(P,u+ru,vv+rv,f);for(int k=0;k<3;k++)c4[k]=(c4[k]+f[k])*.5f;}else look(P,u,vv,c4);
        float ta=tr;if(!inside)ta*=rim(u,vv);ta=sqrtf(ta);if(back)ta=roundf(ta*255)/255;{float q=ss(.5f,.8f,c4[1]);g=g+(1-g)*q;}Px r{std::min(c4[0]*g,1.f),std::min(c4[1]*g,1.f),std::min(c4[2]*g,1.f),ta};o.z[i]=z;if(to==0){o.a[i]=r;o.b[i]={0,0,0,0};}else if(to==1)o.b[i]=r;else o.a[i]=r;if(SEEN&&!back){float hh=std::max((Hh[A]*w0+Hh[B]*w1+Hh[C]*w2)*w,1e-5f);V3 dir=v.f+v.r*((u*2-1)*TH)-v.u*((vv*2-1)*TV);V3 at=v.pos+dir*(1/hh)-SEEN->pos;float d=dot(at,SEEN->f),ax=fabsf(dot(at,SEEN->r))/TH*1.02f,ay=fabsf(dot(at,SEEN->u))/TV*1.02f;o.b[i].a=(d<=0||ax>d||ay>d)?1.f:0.f;}}}}}
int main(int argc,char**argv){std::map<std::string,View>vs;std::string line,dir=argv[1];SHEEN=!getenv("NOSHEEN");
  while(std::getline(std::cin,line)){std::istringstream in(line);std::string c;in>>c;
    if(c=="v"){std::string n;View v;in>>n>>v.front>>v.back>>v.pos.x>>v.pos.y>>v.pos.z>>v.r.x>>v.r.y>>v.r.z>>v.u.x>>v.u.y>>v.u.z>>v.f.x>>v.f.y>>v.f.z;auto b=rd(dir+"/"+n+".q");v.q.resize(b.size()/20);memcpy(v.q.data(),b.data(),v.q.size()*20);v.front=std::min<int>(v.front,v.q.size());v.p=pic(dir+"/"+n+".raw");v.b=pic(dir+"/"+n+"-b.raw");
      v.order.resize(v.front);for(int i=0;i<v.front;i++)v.order[i]=i;/* near to far: fewer looks */std::sort(v.order.begin(),v.order.end(),[&](int a,int b){int ca=(v.q[a].k&7)>0,cb=(v.q[b].k&7)>0;return ca!=cb?ca<cb:v.q[a].h>v.q[b].h;});vs[n]=std::move(v);}
    else if(c=="x"){std::string n;in>>n;vs.erase(n);}
    else if(c=="f"){ // f A B prev(or -) prev2(or -) w W H cam(12) tan out
      std::string A,B,p1,p2,out;float w;Out o;Cam m;in>>A>>B>>p1>>p2>>w>>o.W>>o.H>>m.p.x>>m.p.y>>m.p.z>>m.r.x>>m.r.y>>m.r.z>>m.u.x>>m.u.y>>m.u.z>>m.f.x>>m.f.y>>m.f.z>>m.t>>out;size_t n=(size_t)o.W*o.H;o.a.assign(n,{0,0,0,0});o.b=o.a;o.z.assign(n,1.f);const View&a=vs[A],&b=vs[B];
      WEDGE=false;if(w<=.0005f){pass(o,a,m,1,false,0,0);pass(o,a,m,.8036f,false,1,0);pass(o,b,m,.9f,false,2,1);pass(o,b,m,.9f,true,2,1);pass(o,a,m,.8036f,true,2,2);}
      else if(w>=.9995f){pass(o,b,m,1.12f,false,0,1);pass(o,a,m,1,false,2,0);pass(o,b,m,1.12f,false,1,1);pass(o,b,m,1.12f,true,2,1);pass(o,a,m,1,true,2,2);}
      else{pass(o,a,m,1,false,2,0);pass(o,b,m,1.12f,false,2,1);pass(o,b,m,1.12f,true,2,1);pass(o,a,m,1,true,2,2);}
      std::vector<uint8_t>img(n*4);auto so=[](float x){x=std::clamp(x,0.f,1.f);return x*x*(3-2*x);};float mw=.03f,my=.03f*(1-so((w-.9f)*10)),mz=.03f*so(w*10);
      if(p1!="-"){ // the pictures before the one behind fill what neither shows (what stood at the frame's rim)
        WEDGE=true;V3 off=m.p-a.pos;WX=dot(off,a.r)>0?1:-1;Out e;e.W=o.W;e.H=o.H;e.a.assign(n,{0,0,0,0});e.b=e.a;e.z.assign(n,1.f);SEEN=getenv("NOOVER")?0:&a;pass(e,vs[p1],m,.7f,false,2,0);if(p2!="-"){Out g;g.W=o.W;g.H=o.H;g.a.assign(n,{0,0,0,0});g.b=g.a;g.z.assign(n,1.f);pass(g,vs[p2],m,.6f,false,2,0);for(size_t i=0;i<n;i++)if(e.a[i].a<.02f||(g.b[i].a>.5f&&g.a[i].a>.02f&&g.z[i]<e.z[i])){e.a[i]=g.a[i];e.b[i]=g.b[i];e.z[i]=g.z[i];}}SEEN=0;
        Out h;h.W=o.W;h.H=o.H;h.a.assign(n,{0,0,0,0});h.b=h.a;h.z.assign(n,1.f);pass(h,vs[p1],m,1,true,2,2);if(p2!="-"){Out g;g.W=o.W;g.H=o.H;g.a.assign(n,{0,0,0,0});g.b=g.a;g.z.assign(n,1.f);pass(g,vs[p2],m,1,true,2,2);for(size_t i=0;i<n;i++)if(h.a[i].a<.002f)h.a[i]=g.a[i];}for(size_t i=0;i<n;i++)if(e.a[i].a<.02f&&std::max(o.a[i].a,o.b[i].a)<.004f&&h.a[i].a>.002f){o.a[i]=h.a[i];o.a[i].a=.5f;o.b[i]={0,0,0,0};}
        WEDGE=false;for(size_t i=0;i<n;i++)if(((o.a[i].a<.3f&&o.b[i].a<.3f)||(e.b[i].a>.5f&&e.z[i]<o.z[i]))&&e.a[i].a>.02f){o.a[i]=e.a[i];o.b[i]={0,0,0,0};}}
      for(size_t i=0;i<n;i++){Px&p=o.a[i],&q=o.b[i];float wa=(1-w+(q.a>.998f?my:mw))*p.a*p.a,wb=(w+(p.a>.998f?mz:mw))*q.a*q.a,k=wb/std::max(wa+wb,1e-9f);img[i*4]=(uint8_t)std::clamp((p.b+(q.b-p.b)*k)*255+.5f,0.f,255.f);img[i*4+1]=(uint8_t)std::clamp((p.g+(q.g-p.g)*k)*255+.5f,0.f,255.f);img[i*4+2]=(uint8_t)std::clamp((p.r+(q.r-p.r)*k)*255+.5f,0.f,255.f);float m2=std::max(p.a,q.a);if(m2<.004f){img[i*4]=36;img[i*4+1]=51;img[i*4+2]=43;}img[i*4+3]=(uint8_t)(m2*255);}
      FILE*f=fopen(out.c_str(),"wb");fwrite(img.data(),1,img.size(),f);fclose(f);printf("%s\n",out.c_str());fflush(stdout);}
  }}
