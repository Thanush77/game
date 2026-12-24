"""SALTLINE: the car as the phone draws it (Body.swift), on the CPU: the shader itself is read out of Body.swift, turned into C++ and run over the phone's own files.
  ASTC_BIN=... python3 carmesh_phone.py BODYDIR TURNDIR OUT DEG[:PITCH] [...]    BODYDIR: carmesh.py's OUT (h*.astc or .png); TURNDIR: the ring's d*.astc (or .png)
Also a module: Phone(BODYDIR, TURNDIR).frame(eye, at, tan, W, H, ...). CARDIR (environment): the pictures from behind (k*-c.astc, k*.m) with INDEX (their index.json)."""
import numpy as np, cv2, json, os, sys, re, math, ctypes, subprocess, struct
HERE = os.path.dirname(os.path.abspath(__file__)); SW = os.path.join(HERE, '..', '..', 'JSNOWCells', 'Sources'); TMP = os.environ.get('CM_TMP', '/tmp')
HEAD = r'''
#include <cmath>
#include <cstdio>
#include <vector>
#include <algorithm>
typedef unsigned int uint; typedef unsigned char uchar; typedef unsigned short ushort; typedef float half; using std::abs; using std::sqrt; using std::sin; using std::cos; using std::floor; using std::max; using std::min;
#define V(T,N) typedef T T##N __attribute__((ext_vector_type(N)));
V(float,2) V(float,3) V(float,4)
typedef float2 half2; typedef float3 half3; typedef float4 half4; struct packed_short4{short x,y,z,w;}; struct packed_char4{signed char x,y,z,w;}; struct bool3_{bool x,y,z;};
static float2 mk2(float a){return (float2){a,a};} static float2 mk2(float a,float b){return (float2){a,b};} static float3 mk3(float a){return (float3){a,a,a};} static float3 mk3(float a,float b,float c){return (float3){a,b,c};} static float3 mk3(float3 a){return a;}
static float4 mk4(float a){return (float4){a,a,a,a};} static float4 mk4(float a,float b,float c,float d){return (float4){a,b,c,d};} static float4 mk4(float3 a,float b){return (float4){a.x,a.y,a.z,b};}
struct float4x4{float4 c[4];}; static float4 operator*(const float4x4&m,float4 v){return m.c[0]*v.x+m.c[1]*v.y+m.c[2]*v.z+m.c[3]*v.w;}
static float dot(float2 a,float2 b){return a.x*b.x+a.y*b.y;} static float dot(float3 a,float3 b){return a.x*b.x+a.y*b.y+a.z*b.z;} static float dot(float4 a,float4 b){return a.x*b.x+a.y*b.y+a.z*b.z+a.w*b.w;} static float length(float2 a){return sqrtf(dot(a,a));} static float length(float3 a){return sqrtf(dot(a,a));}
static float3 normalize(float3 a){return a/sqrtf(dot(a,a));} static float clamp(float x,float a,float b){return x<a?a:x>b?b:x;} static float smoothstep(float a,float b,float x){float t=clamp((x-a)/(b-a),0,1);return t*t*(3-2*t);} static float mix(float a,float b,float t){return a+(b-a)*t;} static float3 mix(float3 a,float3 b,float t){return a+(b-a)*t;} static half3 mix(float3 a,float3 b,float3 t){return a+(b-a)*t;}
static float max(float a,double b){return fmaxf(a,b);} static float min(float a,double b){return fminf(a,b);} static float3 min(float3 a,float b){return (float3){fminf(a.x,b),fminf(a.y,b),fminf(a.z,b)};} static float3 max(float3 a,float b){return (float3){fmaxf(a.x,b),fmaxf(a.y,b),fmaxf(a.z,b)};} static float3 pow(float3 a,float3 b){return (float3){powf(a.x,b.x),powf(a.y,b.y),powf(a.z,b.z)};}
struct sampler{}; struct level{level(float){}}; static thread_local bool gone; static void discard_fragment(){gone=true;}
template<class T> struct texture2d{const uchar*p=nullptr;int w=1,h=1; float4 at(int x,int y)const{if(!p)return mk4(1);x=std::clamp(x,0,w-1);y=std::clamp(y,0,h-1);const uchar*q=p+((long)y*w+x)*4;return (float4){q[2]/255.f,q[1]/255.f,q[0]/255.f,q[3]/255.f};}
 float4 sample(sampler,float2 u,level)const{float x=u.x*w-.5f,y=u.y*h-.5f;int i=floorf(x),j=floorf(y);float a=x-i,b=y-j;return (at(i,j)*(1-a)+at(i+1,j)*a)*(1-b)+(at(i,j+1)*(1-a)+at(i+1,j+1)*a)*b;}};
template<class T> struct depth2d{const float*p=nullptr;int w=1,h=1; float one(int x,int y,float r)const{x=std::clamp(x,0,w-1);y=std::clamp(y,0,h-1);return r<=p[(long)y*w+x]?1:0;}
 float sample_compare(sampler,float2 u,float r,level)const{float x=u.x*w-.5f,y=u.y*h-.5f;int i=floorf(x),j=floorf(y);float a=x-i,b=y-j;return (one(i,j,r)*(1-a)+one(i+1,j,r)*a)*(1-b)+(one(i,j+1,r)*(1-a)+one(i+1,j+1,r)*a)*b;}};
template<class T,int N> struct array{T t[N];const T&operator[](int i)const{return t[i];}};
#define constant const
#define device
#define vertex
#define fragment
#define thread
static thread_local float3 FACE,NX,NY;
'''
DRIVE = r'''
extern "C" void depthmap(const void*corners,const ushort*tri,int n,const float*says,float*out,int W,int H,float w,float h,float y0){          // one draw of bz_map into a viewport
 const BZC*c=(const BZC*)corners;const BZS&s=*(const BZS*)says; for(int t=0;t<n;t+=3){float4 p[3];float X[3],Y[3],Z[3];bool bad=false;for(int k=0;k<3;k++){p[k]=bz_map(tri[t+k],c,s).position;if(p[k].w<1.0f)bad=true;X[k]=(p[k].x/p[k].w*.5f+.5f)*w;Y[k]=(.5f-p[k].y/p[k].w*.5f)*h+y0;Z[k]=p[k].z/p[k].w;}if(bad)continue;float A=(X[1]-X[0])*(Y[2]-Y[0])-(X[2]-X[0])*(Y[1]-Y[0]);if(fabsf(A)<1e-9f)continue;
  int x0=std::max(0.f,floorf(std::min({X[0],X[1],X[2]}))),x1=std::min(W-1.f,ceilf(std::max({X[0],X[1],X[2]}))),y1=std::max(y0,floorf(std::min({Y[0],Y[1],Y[2]}))),y2=std::min(H-1.f,ceilf(std::max({Y[0],Y[1],Y[2]})));
  for(int y=y1;y<=y2;y++)for(int x=x0;x<=x1;x++){float u=x+.5f-X[0],v=y+.5f-Y[0],b=(u*(Y[2]-Y[0])-(X[2]-X[0])*v)/A,d=((X[1]-X[0])*v-u*(Y[1]-Y[0]))/A;if(b<0||d<0||b+d>1)continue;float z=Z[0]+b*(Z[1]-Z[0])+d*(Z[2]-Z[0]);z=floorf(z*65535+.5f)/65535;float&o=out[(long)y*W+x];if(z<o)o=z;}}}
struct Tex{const uchar*p;int w,h;}; struct Dep{const float*p;int w,h;};
extern "C" void car(const void*corners,int nv,const ushort*tri,int n,const float*says,const Tex*tx,const Dep*dp,int W,int H,float*out){          // four samples a pixel, the shader once a pixel and triangle
 const BZC*c=(const BZC*)corners;const BZU&u=*(const BZU*)says;std::vector<BZV> v(nv);for(int k=0;k<nv;k++)v[k]=bz_vert(k,c,u);array<texture2d<half>,6> pic;array<depth2d<float>,6> map;for(int k=0;k<6;k++){pic.t[k]={tx[k].p,tx[k].w,tx[k].h};map.t[k]={dp[k].p,dp[k].w,dp[k].h};}
 const float SX[4]={.375f,.875f,.125f,.625f},SY[4]={.125f,.375f,.625f,.875f};std::vector<float> Z((size_t)W*H*4,1e9f);std::vector<int> I((size_t)W*H*4,-1);struct T3{float x[3],y[3],z[3],w[3],A;};std::vector<T3> tt(n/3);
 for(int t=0;t<n/3;t++){T3&q=tt[t];bool bad=false;for(int k=0;k<3;k++){float4 p=v[tri[3*t+k]].position;if(p.w<4)bad=true;q.x[k]=(p.x/p.w*.5f+.5f)*W;q.y[k]=(.5f-p.y/p.w*.5f)*H;q.z[k]=p.z/p.w;q.w[k]=1/p.w;}q.A=(q.x[1]-q.x[0])*(q.y[2]-q.y[0])-(q.x[2]-q.x[0])*(q.y[1]-q.y[0]);if(bad||fabsf(q.A)<1e-9f)continue;
  int x0=std::max(0.f,floorf(std::min({q.x[0],q.x[1],q.x[2]}))),x1=std::min(W-1.f,ceilf(std::max({q.x[0],q.x[1],q.x[2]}))),y0=std::max(0.f,floorf(std::min({q.y[0],q.y[1],q.y[2]}))),y1=std::min(H-1.f,ceilf(std::max({q.y[0],q.y[1],q.y[2]})));
  for(int y=y0;y<=y1;y++)for(int x=x0;x<=x1;x++)for(int s=0;s<4;s++){float a=x+SX[s]-q.x[0],b=y+SY[s]-q.y[0],e=(a*(q.y[2]-q.y[0])-(q.x[2]-q.x[0])*b)/q.A,f=((q.x[1]-q.x[0])*b-a*(q.y[1]-q.y[0]))/q.A;if(e<0||f<0||e+f>1)continue;float z=q.z[0]+e*(q.z[1]-q.z[0])+f*(q.z[2]-q.z[0]);size_t k=((size_t)y*W+x)*4+s;if(z<Z[k]){Z[k]=z;I[k]=t;}}}
 #pragma omp parallel for schedule(dynamic,8)
 for(int y=0;y<H;y++)for(int x=0;x<W;x++){float4 sum=mk4(0);int*id=&I[((size_t)y*W+x)*4];for(int s=0;s<4;s++){int t=id[s];if(t<0)continue;bool had=false;for(int k=0;k<s;k++)if(id[k]==t)had=true;if(had)continue;int cnt=0;float mx=0,my=0;for(int k=0;k<4;k++)if(id[k]==t){cnt++;mx+=SX[k];my+=SY[k];}mx/=cnt;my/=cnt;if(cnt==4)mx=my=.5f;T3&q=tt[t];float a=x+mx-q.x[0],b=y+my-q.y[0],e=(a*(q.y[2]-q.y[0])-(q.x[2]-q.x[0])*b)/q.A,f=((q.x[1]-q.x[0])*b-a*(q.y[1]-q.y[0]))/q.A,g=1-e-f;
   float i0=g*q.w[0],i1=e*q.w[1],i2=f*q.w[2],S=i0+i1+i2;const BZV&A=v[tri[3*t]],&B=v[tri[3*t+1]],&C=v[tri[3*t+2]];BZV in;in.part=A.part;in.at=(A.at*i0+B.at*i1+C.at*i2)/S;in.loc=in.at;in.tint=(A.tint*i0+B.tint*i1+C.tint*i2)/S;float3 p=B.at-A.at,r=C.at-A.at;FACE=(float3){p.y*r.z-p.z*r.y,p.z*r.x-p.x*r.z,p.x*r.y-p.y*r.x};
   auto nat=[&](float X,float Y){float a=X-q.x[0],b=Y-q.y[0],e=(a*(q.y[2]-q.y[0])-(q.x[2]-q.x[0])*b)/q.A,f=((q.x[1]-q.x[0])*b-a*(q.y[1]-q.y[0]))/q.A,g=1-e-f,i0=g*q.w[0],i1=e*q.w[1],i2=f*q.w[2];return (A.n*i0+B.n*i1+C.n*i2)/(i0+i1+i2);}; in.n=nat(x+.5f,y+.5f);NX=nat(x+1.5f,y+.5f).xyz-in.n.xyz;NY=nat(x+.5f,y+1.5f).xyz-in.n.xyz;
   half4 o=bz_look(in,u,pic,map,{},{},{},{});sum+=(float4){std::min(1.f,std::max(0.f,o.x)),std::min(1.f,std::max(0.f,o.y)),std::min(1.f,std::max(0.f,o.z)),1}*(cnt*.25f);}float*o=out+((size_t)y*W+x)*4;o[0]=sum.z;o[1]=sum.y;o[2]=sum.x;o[3]=sum.w;}}
'''
def shader():
    P = open(os.path.join(SW, 'Playback.swift')).read(); B = open(os.path.join(SW, 'Body.swift')).read(); b = re.search(r'static let source = """\n(.*?)\n    """', B, re.S).group(1); part = lambda a, z: P[P.index(a):P.index(z, P.index(a))]
    s = part('struct PZU { float4 nowU', 'static inline float4 pz_sun(') + '\n' + b[:b.index('struct BZO { half4')] + b[b.index('static inline half4 bz_look'):b.index('fragment BZO bz_frag(')] ; s = re.sub(r'\[\[.*?\]\]', '', s); s = s.replace('cross(dfdx(in.loc), dfdy(in.loc))', 'FACE'); s = s.replace('dfdx(in.n.xyz)', 'NX').replace('dfdy(in.n.xyz)', 'NY'); s = re.sub(r'\b(?:float|half)([234])\s*\(', r'mk\1(', s)
    s = re.sub(r'(?<![\w.])(\d+\.\d*(?:e-?\d+)?|\d+e-?\d+)h?(?![\w.])', r'\1f', s); s = re.sub(r'(?<=[a-z])\((\d+\.\d+f), ', r'(\1, ', s); s = re.sub(r'\bhalf\(', 'float(', s)
    # select(a, b, condition a component)
    s = 'static float3 select(float3 a,float3 b,float3 x,float e){return (float3){x.x<=e?b.x:a.x,x.y<=e?b.y:a.y,x.z<=e?b.z:a.z};}\n' + re.sub(r'(select\(.*?), c <= (0\.\d+f)\)', r'\1, c, \2)', s); return s
def lib():
    src = HEAD + shader() + DRIVE; so = os.path.join(TMP, 'carmesh-phone-%d.so' % os.getuid()); cpp = so[:-3] + '.cpp'
    if not os.path.exists(so) or not os.path.exists(cpp) or open(cpp).read() != src:
        open(cpp, 'w').write(src); r = subprocess.run([os.environ.get('CXX', 'clang++'), '-O2', '-march=native', '-ffast-math', '-std=c++17', '-Wno-everything', *(['-fopenmp'] if os.environ.get('OMP') else []), '-shared', '-fPIC', cpp, '-o', so], capture_output=True, text=True)
        if r.returncode: os.remove(cpp); sys.exit(r.stderr[:4000])
    return ctypes.CDLL(so)
class Tex(ctypes.Structure): _fields_ = [('p', ctypes.c_void_p), ('w', ctypes.c_int), ('h', ctypes.c_int)]
def image(f):
    """f without its ending: the .astc decoded, or the .png"""
    if os.path.exists(f + '.astc'): t = os.path.join(TMP, 'cp-%d.png' % os.getpid()); subprocess.run([os.environ['ASTC_BIN'], '-dl', f + '.astc', t, '-silent'], check=True); a = cv2.imread(t, -1); os.remove(t); return np.ascontiguousarray(a)
    return np.ascontiguousarray(cv2.imread(f + '.png', -1))
soft = lambda x: (lambda q: q * q * (3 - 2 * q))(max(0.0, min(1.0, x)))
def oval(deg, pitch=0.0, back=5.98, left=7.05, right=3.45, near=1.0):
    """Drive.swift's camera: Playback.oval, lifted by the finger -> the eye, what it looks at, half the frame across"""
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg)); n = s * s; room = right if s > 0 else left; wide = max(3.0, min(4.6, room)); tight = min(1.2, (4.6 - wide) / 1.15); r = near / math.sqrt((c / back) ** 2 + (s / wide) ** 2)
    return np.array([-r * c * math.cos(pitch), -r * s * math.cos(pitch), 1.9 - (0.2 + 0.2 * tight) * n + 5.98 * math.sin(pitch)]), np.array([0, 0, 0.75 - 0.08 * n]), 0.75 + (0.07 + 0.18 * tight) * n
class Phone:
    def __init__(s, body, turns, cars=None, index=None):
        s.L = lib(); s.second = os.path.exists(body + '/body2.json'); f = body + ('/body2' if s.second else '/body'); s.J = json.load(open(f + '.json')); b = open(f + '.bin', 'rb').read(); nv = s.J['corners']; s.nv = nv; s.C = np.frombuffer(b[:nv * 32], np.uint8).copy(); s.T = np.frombuffer(b[nv * 32:], np.uint16).copy(); s.body, s.turns, s.cars, s.pics, s.maps = body, turns, cars, {}, {}; s.low = sorted(s.J['low'], key=lambda p: p['deg']); s.high = sorted(s.J['high'], key=lambda p: p['deg']); s.I = json.load(open(index)) if index else None
    def pic(s, n):
        if n not in s.pics: s.pics[n] = image(os.path.join(s.body if n[0] in 'hei' else s.turns if n[0] == 'd' else s.cars, n + ('-c' if n[0] == 'k' else '')))
        return s.pics[n]
    def say(s, p, m, share, scale):
        W, H = p['size']; tx, ty = p['tan']; x, y, w, h = p['rect']; fx, fy = W / 2 / tx, H / 2 / ty; e, r, u, f = [np.array(p[k], float) for k in ('eye', 'right', 'up', 'forward')]; d, part, tex = m; th, tw = d.shape
        return np.array([[*e, share], [*(r * fx / w), (W / 2 - x) / w], [*(u * -fy / h), (H / 2 - y) / h], [*f, 1 / (fx * tex)], [*part, 1 / tw, 1 / th], [*scale, 0, 0], [x / W, y / H, w / W, h / H]], np.float32)
    def map(s, p, behind):
        if p['name'] in s.maps: return s.maps[p['name']]
        x, y, w, h = p['rect']; tw, th = (640, 1024) if behind else (1312, 512); down = th // 2 if behind else th; k = min(0.5, tw / w, down / h); d = np.ones((th, tw), np.float32); m = (d, (w * k / tw, h * k / th), k); q = np.ascontiguousarray(s.say(p, m, 1, (1, 1))); v = lambda a: a.ctypes.data_as(ctypes.c_void_p); F = ctypes.c_float; n0, n1, n2 = s.J['most'], s.J['wing'], s.J.get('slow', 0)
        s.L.depthmap(v(s.C), v(s.T), n0 if behind else n0 + n1 + n2, v(q), v(d), tw, down, F(w * k), F(h * k), F(0))
        if behind and n2: t = np.ascontiguousarray(s.T[n0 + n1:n0 + n1 + n2]); s.L.depthmap(v(s.C), v(t), n2, v(q), v(d), tw, down, F(w * k), F(h * k), F(0))
        if behind: t = np.ascontiguousarray(s.T[n0:]); s.L.depthmap(v(s.C), v(t), n1, v(q), v(d), tw, th, F(w * k), F(h * k), F(down))
        s.maps[p['name']] = m; return m
    def rear(s, n):
        c = next(q for q in s.I['car']['views'] if q['name'] == n); y = c['yaw']; O = np.array([[math.cos(y), math.sin(y), 0], [-math.sin(y), math.cos(y), 0], [0, 0, 1]]); W, H = s.I['size']; tx, ty = s.I['tanH'], s.I['tanV']; e = O @ (np.array(c['pos']) - np.array(c['car'])); r, u, f = [O @ np.array(c[k]) for k in ('right', 'up', 'forward')]; P = []
        for x in (-1.95, 2.32):
            for yy in (-1.13, 1.13):
                for z in (0, 1.26): d = np.array([x, yy, z]) - e; far = max(d @ f, 0.5); P.append(((0.5 + 0.5 * (d @ r) / far / tx) * W, (0.5 - 0.5 * (d @ u) / far / ty) * H))
        P = np.array(P); x0, y0 = np.floor(P.min(0)) - 8; x1, y1 = np.ceil(P.max(0)) + 8; b = open(os.path.join(s.cars, n + '.m'), 'rb').read(); nv, ni, np_ = struct.unpack('<3I', b[4:16]); off = {}
        for k in range(np_):
            nm, first, _ = struct.unpack('<8sII', b[16 + 16 * k:32 + 16 * k]); i = struct.unpack('<H', b[16 + 16 * np_ + nv * 16 + first * 2:][:2])[0]; o = struct.unpack('<2h', b[16 + 16 * np_ + i * 16 + 12:][:4])
            for q in {'body': [0], 'wing': [1], 'far0': [2], 'far1': [3], 'left': [4, 10], 'right': [5, 11]}.get(nm.rstrip(b'\0').decode(), []): off.setdefault(q, o)
        return dict(name=n, deg=0, eye=e, right=r, up=u, forward=f, rect=[x0, y0, x1 - x0, y1 - y0], size=[W, H], tan=[tx, ty]), off
    def frame(s, e, at, tanH, W, H, places=None, wheels=(0, 0, 0), steer=(0, 0), brake=0.0, bg=(105, 110, 112), lean=np.eye(4), lift=0.0, tune=0.0, near=(3, 4), sun=(math.cos(math.radians(30.12)) * math.cos(math.radians(47.9)), math.sin(math.radians(30.12)) * math.cos(math.radians(47.9)), math.sin(math.radians(47.9))), glint=None, heat=(0, 0)):
        """places: (name behind, name ahead, how far between)"""
        glint = s.J.get('clean', 0) if glint is None else glint; e = np.array(e, float); d = math.degrees(math.atan2(-e[1], -e[0])) % 360; off = min(d, 360 - d); rearw = 0 if places is None else 1 - soft((off - 6) / 10); tex = (Tex * 6)(); dep = (Tex * 6)(); says = np.zeros((6, 7, 4), np.float32); offs = np.full((12, 4), -9, np.float32); keep = []; dummy = np.ones((1, 1), np.float32)
        for k in range(6): dep[k] = Tex(dummy.ctypes.data, 1, 1)
        def put(k, p, share, behind=False, off=None):
            m = s.map(p, behind); q = s.pic(p['name']); keep.append((m, q)); tex[k] = Tex(q.ctypes.data, q.shape[1], q.shape[0]); dep[k] = Tex(m[0].ctypes.data, m[0].shape[1], m[0].shape[0]); one = (1 / q.shape[1], 1 / q.shape[0]); x, y, w, h = p['rect']; says[k] = s.say(p, m, share, (w * one[0], h * one[1]) if off else (1, 1))
            for c, o in (off or {}).items(): offs[c, 2 * k:2 * k + 2] = (x + o[0]) * one[0], (y + o[1]) * one[1]
        if places:
            for k in (0, 1):
                share = rearw * (places[2] if k else 1 - places[2])
                if share >= 0.002: p, o = s.rear(places[k]); put(k, p, share, True, o)
        def beside(l):
            a = max([i for i, p in enumerate(l) if p['deg'] <= d], default=len(l) - 1); b = (a + 1) % len(l); t = ((d - l[a]['deg']) % 360) / (((l[b]['deg'] - l[a]['deg']) % 360) or 360); return a, b, t if s.second else soft(t)
        lifted = 0
        if len(s.high) > 1: z = [l[a]['eye'][2] * (1 - t) + l[b]['eye'][2] * t for l in (s.low, s.high) for a, b, t in [beside(l)]]; lifted = soft((e[2] - z[0]) / max(z[1] - z[0], 0.2))
        for g, l in enumerate((s.low, s.high)):
            if len(l) < 2: continue
            a, b, t = beside(l)
            for k, i in enumerate((a, b)):
                share = max(0.02, 1 - rearw) * (t if k else 1 - t) * (max(0.02, 1 - lifted) if g == 0 else 1)
                if share >= 0.002: put(2 + 2 * g + k, l[i], share)
        fw = np.array(at) - e; fw /= np.linalg.norm(fw); r = np.array([fw[1], -fw[0], 0]); r /= np.linalg.norm(r); u = np.cross(r, fw); k = 39.37; tv = tanH * H / W; M = np.zeros((4, 4)); M[0, :3], M[0, 3] = r / tanH, -(r @ e) / tanH * k; M[1, :3], M[1, 3] = u / tv, -(u @ e) / tv * k; M[2, :3], M[2, 3] = fw, -(fw @ e) * k; M[3] = M[2]; place = np.diag([k, k, k, 1.0]); fr = M @ place; bo = fr @ lean
        cs = [math.cos(steer[0]), math.sin(steer[0]), math.cos(steer[1]), math.sin(steer[1])]; quick = soft((wheels[2] - 0.05) / 0.07); n0, n1, n2, n3 = [s.J.get(q, 0) for q in ('most', 'wing', 'slow', 'fast')]; T_ = np.ascontiguousarray(np.concatenate([s.T[:n0 + n1], s.T[n0 + n1:n0 + n1 + n2] if quick < 0.5 else s.T[n0 + n1 + n2:]])); ax = np.c_[np.array(s.J['axles']), np.zeros(4)]; S = np.concatenate([bo.T, fr.T, [[*e, d / 60], [0, 0, 0, 0], [*wheels, quick], cs, [brake, 0, 0 if 1 - rearw <= 0.02 else lifted, 1 if 1 - rearw <= 0.02 else 0], [*sun, glint], [*heat, 0, 0]], ax, says.reshape(-1, 4), offs, np.zeros((21, 4))]).astype(np.float32); S = np.ascontiguousarray(S)
        out = np.zeros((H, W, 4), np.float32); v = lambda a: a.ctypes.data_as(ctypes.c_void_p); s.L.car(v(s.C), s.nv, v(T_), len(T_), v(S), tex, dep, W, H, v(out)); s.alpha = out[..., 3]; base = bg if isinstance(bg, np.ndarray) else np.full((H, W, 3), bg, np.float32); return (base * (1 - out[..., 3:]) + out[..., :3] * 255).clip(0, 255).round().astype(np.uint8)
if __name__ == '__main__':
    A = sys.argv[1:]; P = Phone(A[0], A[1], os.environ.get('CARDIR'), os.environ.get('INDEX')); W, H = int(os.environ.get('W', 2868)), int(os.environ.get('H', 1320))
    for q in A[3:]: d, p = (q + ':0').split(':')[:2]; cv2.imwrite('%s-%03d-%s.jpg' % (A[2], float(d), p), P.frame(*oval(float(d), float(p)), W, H), [1, 94])
