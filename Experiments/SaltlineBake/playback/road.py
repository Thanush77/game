"""SALTLINE: the road by itself, seen from above, for the whole kilometre (24 December 2026, night): what all the ring's pictures saw of it, 6 mm to a pixel, as slices of 12 m (road.bin: ASTC 8x8, four levels
each; road.json). The phone lays it under a frame that looks sideways or back (Road.swift). python3 road.py RINGFOLDER OUT WORK   (ASTC_BIN: astcenc)
The road is flat across from 3 m right to 7 m left of the lane's middle (measured: within 1 cm), so a place on it is the ring's own road line, turned left. Of every place the picture with the most pixels there
gives the detail, a softer mean of all the light (else the seams of the pictures show); where all saw it from far (the far lane), the grain of the near lane is laid over it."""
import sys, os, json, ctypes, subprocess, time, numpy as np, cv2
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); import ring_c as RC
QT=np.dtype([('x','<u2'),('y','<u2'),('s','<u2'),('flag','<u2'),('w0','<f4'),('wx','<f4'),('wy','<f4')]); PK=sys.argv[1].rstrip('/')+'/'
I=json.load(open(PK+'index.json')); P={}
for v in I['views']: P.setdefault(v['s'],{})[v['face']]=v
FAR=[v for v in I['views'] if v['face']>8]; P={}
for v in I['views']:
    if v['face']<=8: P.setdefault(v['s'],{})[v['face']]=v
S=np.array(sorted(P)); ALL=S; C=np.array([P[s][1]['car'] for s in S]); Yaw=np.unwrap(np.array([P[s][1]['yaw'] for s in S]))
# (a place whose car stood beside its lane does not say where the road runs: at 6072 it stood 1.8 m to the right, the sheet swerved round it and the edge line ran off its rim. 25 December)
_m=lambda k,A: A[k-1]+(A[k+1]-A[k-1])*(S[k]-S[k-1])/(S[k+1]-S[k-1]); _o=[k for k in range(1,len(S)-1) if S[k+1]-S[k-1]<=13 and np.hypot(*(C[k]-_m(k,C))[:2])>.5 and np.hypot(*(C[k]-_m(k,C))[:2])>=max([np.hypot(*(C[j]-_m(j,C))[:2]) for j in (k-1,k+1) if 0<j<len(S)-1])]
if _o: print('beside the lane, left out of the line:',S[_o]); S,C,Yaw=[np.delete(a,_o,0) for a in (S,C,Yaw)]
def pts(v):
    q=np.fromfile(PK+v['name']+'.q',QT)[:v['front']]; q=q[(q['flag']&7)==0]; W,H=v['size']; s=q['s'].astype(float); X=((q['x']+s/2)/W*2-1)*v['tan'][0]; Y=((q['y']+s/2)/H*2-1)*v['tan'][1]; d=np.array(v['forward'])+X[:,None]*np.array(v['right'])-Y[:,None]*np.array(v['up']); return np.array(v['pos'])+d/np.maximum(q['w0'],1e-6)[:,None],s*s
SO='/tmp/roadc-%d.so'%os.getpid(); subprocess.run(['gcc','-O3','-march=native','-ffast-math','-fopenmp','-shared','-fPIC',os.path.join(HERE,'roadc.c'),'-o',SO,'-lm'],check=True); L=ctypes.CDLL(SO); f=ctypes.c_float
class View(ctypes.Structure): _fields_=[('pos',f*3),('r',f*3),('u',f*3),('f',f*3),('tx',f),('ty',f),('W',ctypes.c_int),('H',ctypes.c_int),('pic',ctypes.c_void_p),('h',ctypes.c_void_p)]
L0,DL,M,ROW=-3.5,0.006,1792,2048
def spl(x,Y,t):          # cubic Hermite through the places
    m=np.gradient(Y,x,axis=0); i=np.clip(np.searchsorted(x,t)-1,0,len(x)-2); h=x[i+1]-x[i]; u=(t-x[i])/h; u=u.reshape(-1,*([1]*(Y.ndim-1))); h=h.reshape(u.shape); return (2*u**3-3*u**2+1)*Y[i]+(u**3-2*u**2+u)*h*m[i]+(-2*u**3+3*u**2)*Y[i+1]+(u**3-u**2)*h*m[i+1]
def place(s):          # centre of the lane, the way to its left
    t=np.clip(s,S[0],S[-1]); c=spl(S,C,t); y=spl(S,Yaw,t); w=np.stack([np.cos(y),np.sin(y),0*y],-1); sl=np.gradient(C[:,2],S); c=c+w*(s-t)[:,None]; c[:,2]+=np.where(s>t,sl[-1],sl[0])*(s-t); return np.concatenate([c,np.stack([-np.sin(y),np.cos(y),0*y],-1)],1).astype(np.float32)
cache={}
def load(v):
    n=v['name']
    if n in cache: return cache[n]
    p=RC.picture(v.get('d',PK)+n+'.astc'); W,H=v['size']; q=np.fromfile(v.get('d',PK)+n+'.q',QT)[:v['front']]; h=np.zeros((H,W),np.float32)
    for a in q[np.argsort(q['w0'],kind='stable')]:
        x,y,s=int(a['x']),int(a['y']),int(a['s']); t=np.arange(s)+.5-s/2; k=(a['w0']+a['wx']*t[None]+a['wy']*t[:,None])[:H-y,:W-x]; h[y:y+s,x:x+s]=k
    cache[n]=(p,h); 
    while len(cache)>130: cache.pop(next(iter(cache)))
    return cache[n]
def finish(o,w,soft):
    d=np.maximum(w,1e-12)**(1/6)*200; b=lambda a,s:cv2.GaussianBlur(a,(0,0),s,borderType=cv2.BORDER_REPLICATE); k=((b(soft,14)+4)/(b(o,14)+4)).clip(.75,1.33); o=o*k
    xs=L0+np.arange(o.shape[1])*DL; a,z=np.searchsorted(xs,-1.55),np.searchsorted(xs,1.45); hp=o-b(o,2.5); src=hp[:,a:z]; t=np.concatenate([src,src[:,::-1]],1); g=t[:,np.arange(o.shape[1])%t.shape[1]]; g=np.where(np.abs(g)>40,0,g); need=((95-d)/70).clip(0,1); need=b(need.astype(np.float32),6)
    lum=b(o,3).mean(-1); o=o+g*(need*(lum/110).clip(.25,1.1)*(lum<165))[...,None]
    i0,i1=np.searchsorted(xs,-3.18),np.searchsorted(xs,6.85); o[:,:i0]=o[:,i0:i0+1]; o[:,i1:]=o[:,i1-1:i1]; return o.clip(3,255),w
def strip(s0,n,dl=DL,m=M,reach=9.0):
    s=s0+np.arange(n)*dl; cen=place(s); mid=s0+n*dl/2; A=[]
    for q in ALL[np.abs(ALL-mid)<n*dl/2+reach]: A+=[P[q][k] for k in sorted(P[q]) if k<=8]
    A+=[v for v in FAR if abs(v['s']-mid)<n*dl/2+reach]          # (from the far lane)
    V=(View*len(A))(); keep=[]
    for w,v in zip(V,A): p,h=load(v); keep.append((p,h)); w.pos[:]=v['pos']; w.r[:]=v['right']; w.u[:]=v['up']; w.f[:]=v['forward']; w.tx,w.ty=v['tan']; w.W,w.H=v['size']; w.pic=p.ctypes.data; w.h=h.ctypes.data
    out=np.zeros((n,m,3),np.float32); ws=np.zeros((n,m),np.float32); soft=np.zeros((n,m,3),np.float32); ref=np.array([1,0,-.35],np.float32); ref/=np.linalg.norm(ref); L.ortho(V,len(A),RC.ptr(cen),n,m,f(L0),f(dl),RC.ptr(out),RC.ptr(ws),RC.ptr(ref),RC.ptr(soft)); return finish(out,ws,soft)
FROM,STEP,N,LV=5428.0,12.0,83,4
def comp(img,t): cv2.imwrite(t+'.png',img); subprocess.run([os.environ.get('ASTC_BIN','astcenc-avx2'),'-cl',t+'.png',t+'.astc','8x8','-medium','-silent'],check=True); return open(t+'.astc','rb').read()[16:]
if __name__=='__main__':
    OUT,WORK=sys.argv[2:4]; os.makedirs(WORK,exist_ok=True); os.makedirs(OUT,exist_ok=True)
    for k in (range(N) if len(sys.argv)<5 else [int(x) for x in sys.argv[4].split(',')]):          # (a fourth word: only these slices, comma between)
        n=WORK+'/%03d'%k
        if os.path.exists(n+'.bin'): continue
        o,w=strip(FROM+STEP*k,ROW); d=b''; im=o.astype(np.uint8)
        for l in range(LV): d+=comp(im,n); im=cv2.resize(im,(im.shape[1]//2,im.shape[0]//2),interpolation=cv2.INTER_AREA)
        open(n+'.bin','wb').write(d); print(k,flush=True)
    if len(sys.argv)<5:
     with open(OUT+'/road.bin','wb') as f:
        for k in range(N): f.write(open(WORK+'/%03d.bin'%k,'rb').read())
    s=np.arange(FROM-1,FROM+STEP*N+1.5,1.5); p=place(s); json.dump({'across':M,'along':ROW,'levels':LV,'slices':N,'from':FROM,'step':STEP,'long':ROW*DL,'right':L0,'wide':M*DL,'first':float(s[0]),'apart':1.5,'places':[round(float(x),4) for x in p[:,[0,1,2,3,4]].ravel()]},open(OUT+'/road.json','w'))
