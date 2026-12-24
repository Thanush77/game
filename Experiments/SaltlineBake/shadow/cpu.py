"""the shader above, run on the processor over the cloud's own pictures"""
import re,subprocess,sys,json,numpy as np,cv2,os
sys.path.insert(0,'/tmp/shadow'); F=os.environ.get('SH','/tmp/shadow/Shadow.head.swift')
s=open(F).read(); i=s.index('static let source = """')+23; P=s[i:s.index('\n    """',i)]
exec(open('/tmp/mc/run.py').read().split("t=H+conv")[0].split("P=src(")[0]); X=open('/tmp/mc/run.py').read(); H=X[X.index("H='''")+5:]; H=H[:H.index("'''")]
def conv(s):
    s=re.sub(r'\[\[.*?\]\]','',s); s=re.sub(r'\b(?:float|half)([234])\s*\(',r'mk\1(',s); s=re.sub(r'(\d+\.\d*(?:e-?\d+)?)h?(?![\w.])',r'\1f',s).replace('CSO r; r.position = u.vp','CSO r; r.position = u.vp'); return s.replace('#include <metal_stdlib>','').replace('using namespace metal;','')
R=H.split('float4 operator*')[0]; 
R=R.replace('#include <math.h>','#include <cmath>\n#include <cstdio>\n#include <cstdlib>\n#include <vector>\n#include <algorithm>\nusing std::sin;using std::cos;using std::abs;using std::sqrt;using std::max;using std::min;using std::pow;')
R+='''float4 operator*(const float4x4&m,float4 v){return m.c[0]*v.x+m.c[1]*v.y+m.c[2]*v.z+m.c[3]*v.w;}
#define C(T) static T max(T a,T b){return __builtin_elementwise_max(a,b);} static T min(T a,T b){return __builtin_elementwise_min(a,b);} static T max(T a,float b){return max(a,(T)(b));} static T min(T a,float b){return min(a,(T)(b));}
C(float2)C(float3)C(float4)
static float dot(float2 a,float2 b){return a.x*b.x+a.y*b.y;} static float dot(float3 a,float3 b){return a.x*b.x+a.y*b.y+a.z*b.z;} static float length(float2 a){return sqrtf(dot(a,a));}
static float2 abs(float2 a){return (float2){fabsf(a.x),fabsf(a.y)};} static float3 pow(float3 a,float3 b){return (float3){powf(a.x,b.x),powf(a.y,b.y),powf(a.z,b.z)};}
static float clamp(float x,float a,float b){return x<a?a:x>b?b:x;} static float smoothstep(float a,float b,float x){float t=clamp((x-a)/(b-a),0,1);return t*t*(3-2*t);} static float2 smoothstep(float a,float b,float2 x){return (float2){smoothstep(a,b,x.x),smoothstep(a,b,x.y)};}
static float3 mix(float3 a,float3 b,float t){return a+(b-a)*t;} static float mix(float a,float b,float t){return a+(b-a)*t;} typedef int bool2_ __attribute__((ext_vector_type(2))); static bool any(bool2_ b){return b.x||b.y;} typedef int b3 __attribute__((ext_vector_type(3)));
static float3 select(float3 a,float3 b,b3 c){return (float3){c.x?b.x:a.x,c.y?b.y:a.y,c.z?b.z:a.z};}
struct sampler{}; template<class T> struct texture2d{ const float*p;int w,h,n; float4 at(int x,int y)const{x=std::clamp(x,0,w-1);y=std::clamp(y,0,h-1);const float*q=p+(y*w+x)*n;return (float4){q[0],n>1?q[1]:0,0,1};}
 float4 gather(sampler,float2 u)const{int i=floorf(u.x*w-.5f),j=floorf(u.y*h-.5f);return (float4){at(i,j).x,at(i+1,j).x,at(i,j+1).x,at(i+1,j+1).x};}
 float4 sample(sampler,float2 u)const{float x=u.x*w-.5f,y=u.y*h-.5f;int i=floorf(x),j=floorf(y);float a=x-i,b=y-j;float4 A=at(i,j)*(1-a)+at(i+1,j)*a,B=at(i,j+1)*(1-a)+at(i+1,j+1)*a;return A*(1-b)+B*b;} };
#define constant const
#define device
#define vertex
#define fragment
'''
M='''
static std::vector<char> rd(const char*n){FILE*f=fopen(n,"rb");fseek(f,0,2);long l=ftell(f);rewind(f);std::vector<char> b(l);(void)!fread(b.data(),1,l,f);fclose(f);return b;}
int main(int c,char**v){ // verts(float4) idx(uint) uni W H pic(rgb float) net TW TH out  thrownout
 auto V=rd(v[1]),I=rd(v[2]),U=rd(v[3]); int W=atoi(v[4]),H=atoi(v[5]); auto P=rd(v[6]),N=rd(v[7]); int tw=atoi(v[8]),th=atoi(v[9]); CSU a; CLU b; memcpy(&a,U.data(),sizeof a); memcpy(&b,U.data()+sizeof a,sizeof b);
 int S=4; std::vector<float> T(tw*th*2,0.f),K((size_t)tw*th*S*2,0.f); static const float ox[4]={.375f,.875f,.125f,.625f},oy[4]={.125f,.375f,.625f,.875f}; const uint*ix=(uint*)I.data(); int n=I.size()/12;
 for(int t=0;t<n;t++){ CSV q[3]; float X[3],Y[3]; for(int k=0;k<3;k++){q[k]=cst_vert(ix[t*3+k],a,(float4*)V.data()); X[k]=(q[k].position.x*.5f+.5f)*tw; Y[k]=(.5f-q[k].position.y*.5f)*th;}
  float A=(X[1]-X[0])*(Y[2]-Y[0])-(X[2]-X[0])*(Y[1]-Y[0]); if(A==0)continue; int x0=std::max(0.f,floorf(std::min({X[0],X[1],X[2]}))),x1=std::min(tw-1.f,std::max({X[0],X[1],X[2]})),y0=std::max(0.f,floorf(std::min({Y[0],Y[1],Y[2]}))),y1=std::min(th-1.f,std::max({Y[0],Y[1],Y[2]}));
  for(int y=y0;y<=y1;y++)for(int x=x0;x<=x1;x++)for(int s=0;s<4;s++){ float px=x+ox[s]-X[0],py=y+oy[s]-Y[0],p1=(px*(Y[2]-Y[0])-(X[2]-X[0])*py)/A,p2=((X[1]-X[0])*py-px*(Y[1]-Y[0]))/A; if(p1<0||p2<0||p1+p2>1)continue; float*k=&K[((size_t)(y*tw+x)*4+s)*2]; k[0]=1; k[1]=q[0].high*(1-p1-p2)+q[1].high*p1+q[2].high*p2; } }
 for(int i=0;i<tw*th;i++)for(int e=0;e<2;e++){float m=0;for(int s=0;s<4;s++)m+=K[((size_t)i*4+s)*2+e]; T[i*2+e]=roundf(m/4*255)/255;}
 texture2d<float> tt{T.data(),tw,th,2},nt{(float*)N.data(),148,52,1}; sampler s; float*pic=(float*)P.data(); 
 auto CE=rd(v[12]); ushort*cells=(ushort*)CE.data(); int nc=CE.size()/2; std::vector<float> kk(64*48*8,0.f); std::vector<uchar> onn(64*48,0);
 for(int i=0;i<nc;i++){onn[cells[i]]=1; for(int q=0;q<4;q++){CLV r=csl_vert(q,i,b,cells); kk[cells[i]*8+q*2]=r.k.x; kk[cells[i]*8+q*2+1]=r.k.y;}}
 for(int i=0;i<W*H;i++){ float*q=pic+i*5; float gx=(q[3]+4.6f)/.14f,gy=(q[4]+3.36f)/.14f; if(!(gx>=0&&gx<64&&gy>=0&&gy<48))continue; int cx=gx,cy=gy,cc=cy*64+cx; if(!onn[cc])continue; float fx=gx-cx,fy=gy-cy; float*K0=&kk[cc*8];
  CLV in; in.p=(float2){q[3],q[4]}; for(int e=0;e<2;e++)in.k[e]=(K0[e]*(1-fx)+K0[2+e]*fx)*(1-fy)+(K0[4+e]*(1-fx)+K0[6+e]*fx)*fy; CLO o=csl_frag(in,b,tt,nt,s,(float4){q[0],q[1],q[2],1}); q[0]=o.colour.x;q[1]=o.colour.y;q[2]=o.colour.z; }
 FILE*f=fopen(v[10],"wb"); fwrite(pic,4,W*H*5,f); fclose(f); f=fopen(v[11],"wb"); fwrite(T.data(),4,T.size(),f); fclose(f); }
'''
open('/tmp/shadow/cpu.cpp','w').write(R.replace('#include <cstdio>','#include <cstdio>\n#include <cstring>')+conv(P)+M)
r=subprocess.run(['clang++','-O2','-std=c++17','-Wno-everything','-ffast-math','/tmp/shadow/cpu.cpp','-o','/tmp/shadow/cpu'],capture_output=True,text=True)
if r.returncode: print(r.stderr[:3000]); sys.exit(1)
SUN=(np.radians(124),np.radians(47.900392))
z=np.load('/tmp/shadow/final.npz'); np.c_[z['P'],np.arange(len(z['P']))>=z['nb']].astype(np.float32).tofile('/tmp/shadow/v.b'); z['T'].astype(np.uint32).tofile('/tmp/shadow/i.b'); (np.round(np.load('/tmp/shadow/H.npy')*255)/255).astype(np.float32).tofile('/tmp/shadow/n.b')
def rect_for(L):
    # the thrown picture's place: the car's box (x -1.95..2.29, y -1.11..1.11) slid by the rays from 0 to 1.3 m of height
    dx,dy=-L[0]/L[2]*1.3,-L[1]/L[2]*1.3; cx=.17+dx/2; cy=dy/2; return cx-2.8,cy-1.8,5.6,3.6
def away(x,y): y=np.abs(y); return np.maximum.reduce([y-1.06,-2.04-x,x-2.2,.9830*y-.1837*x-1.2073,.584*x+.811*y-1.853])
def cells(L):
    """the cells of 14 cm the car takes light from: near its outline, and where its outline (and its wing) slid down the sun's rays comes to lie"""
    x,y=np.meshgrid(-4.6+.14*(np.arange(64)+.5),-3.36+.14*(np.arange(48)+.5)); on=away(x,y)<1.05
    for k in range(11): h=.1*k; on|=away(x+L[0]/L[2]*h,y+L[1]/L[2]*h)<.18
    for h in(1.08,1.16,1.24): u,w=x+L[0]/L[2]*h,y+L[1]/L[2]*h; on|=(u>-2.1)&(u<-1.35)&(np.abs(w)<1.0)
    return np.nonzero(on.ravel())[0].astype(np.uint16)
def lay(pic,pxy,yaw,eye,body=np.eye(4),lie=(0,0,0),tilt=(0,0),tw=896,th=576,mirror=1):
    """pic: float rgb 0..1; pxy: road point of every pixel (car's axes)"""
    a=SUN[0]-yaw; L=np.array([math.cos(a)*math.cos(SUN[1]),math.sin(a)*math.cos(SUN[1]),math.sin(SUN[1])]); x0,y0,w,h=rect_for(L)
    lieu=[*lie,2.0]; U=[body.T,[*L,0],lieu,[x0,y0,1/w,1/h],[*tilt,0,0], np.eye(4),[0]*4,[0]*4,[0]*4,[*L,0],lieu,[x0,y0,1/w,1/h],[*eye,1],[.2,.8,14.8,0],[mirror,0,0,0],body.T,[0]*4]
    p='/tmp/shadow/%d'%os.getpid(); np.concatenate([np.asarray(q,np.float32).ravel() for q in U]).astype(np.float32).tofile(p+'u'); H,W=pic.shape[:2]; np.concatenate([pic,pxy],-1).astype(np.float32).tofile(p+'p'); cells(L).tofile(p+'c')
    subprocess.run(['/tmp/shadow/cpu','/tmp/shadow/v.b','/tmp/shadow/i.b',p+'u',str(W),str(H),p+'p','/tmp/shadow/n.b',str(tw),str(th),p+'o',p+'t',p+'c'],check=True); o=np.fromfile(p+'o',np.float32).reshape(H,W,5)[...,:3]; t=np.fromfile(p+'t',np.float32).reshape(th,tw,2)
    for e in 'upotc': os.remove(p+e)
    return o,t
import math
if __name__=='__main__':
    from data import place,N
    tot=[]
    for n in N:
        D=place(n); v=D['v'][...,::-1]/255.; hit=D['P'].copy(); o,t=lay(v,hit[...,:2],D['yaw'],D['E']); road=np.abs(hit[...,2])<.03; out=(np.where(road[...,None],o,v)*255).clip(0,255).round()[...,::-1]
        a=D['a'][...,None]/255.; d=cv2.imread(f'/tmp/v/d{n}.png',-1)[...,:3]; comp=(out*(1-a)+d*a).astype(np.uint8); vis=(cv2.dilate(D['a'],np.ones((3,3)))==0)&road&(np.abs(hit[...,0])<4)&(np.abs(hit[...,1])<2.6)
        c=D['c'].astype(float); e=comp.astype(float)-c; sh=vis&(c.mean(-1)<.6*D['v'].mean(-1)); near=vis&~sh; rep=lambda k:'mean %+.2f abs %.2f 50/95/99%% %s'%(e[k].mean(),np.abs(e[k]).mean(),np.percentile(np.abs(e[k]),[50,95,99]).round(1))
        print(n,'shadow',sh.sum(),rep(sh),'| lit',rep(near)); tot.append(np.abs(e[sh]).mean()); cv2.imwrite(f'/tmp/shadow/o{n}.png',comp); cv2.imwrite(f'/tmp/shadow/e{n}.png',np.where(vis[...,None],np.clip(128+e*4,0,255),128).astype(np.uint8))
    print('all',np.mean(tot)); cv2.imwrite('/tmp/shadow/thrown.png',(np.dstack([t*0+0,t])[...,1:]*255).clip(0,255).astype(np.uint8))
