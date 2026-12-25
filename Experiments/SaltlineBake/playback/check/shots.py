"""SALTLINE: the phone's all-round frame on the CPU, rule by rule as in Playback.swift (chooseShots, sh_*, wt_frag without the waves), out of the phone's own files; for looking at single pictures' shares, marks and the sea's squares.
  gcc -O3 -march=native -ffast-math -fopenmp -shared -fPIC shots.c -o /tmp/shotsc.so -lm; SIMSO=/tmp/shotsc.so SEA=map.png,shore.png python3 -c "from shots import *; c=cam(6314.8,95); pk,t=choose(c,24); mean,mw,cost=shots2(c,pk,t,('tags','tags-1'),20); cv2.imwrite('a.jpg',water(c,mean,mw)[0])"
RULE 7, FARSEA, NEARSEA .85, FLOOR .035, FE 24, shots2(.., 20): as since 25 December, 09:00 (07:00: RULE 3, NEARSEA 0); RULE 0, FLOOR 0, shots2(.., -1): before. The folders are those of the cloud machine (/tmp/ring: packs; FD: the views down the road). Not in it: the road's sheet, wind, waves."""
import sys,os,json,math,ctypes,numpy as np,cv2,collections
os.environ['ASTC_BIN']='/tmp/cab/astcenc'; PB='/home/claude/w/shadow/Experiments/SaltlineBake/playback'; sys.path.insert(0,PB); import ring_c as C, ring as R
QT=C.QT; f=ctypes.c_float; i32=ctypes.c_int; L=ctypes.CDLL(os.environ.get('SIMSO','/tmp/shotsc.so')); P=C.ptr
class Set(ctypes.Structure): _fields_=[('M',f*9),('t',f*3),('pos',f*3),('F',f*3),('R',f*3),('Up',f*3),('tanH',f),('tanV',f),('f',f),('sc',f),('loss',f),('open',f),('openz',f),('ground',f),('VW',i32),('VH',i32),('W',i32),('H',i32),('front',i32),('n',i32),('level',i32),('rule',i32),('clock',f),('cloud',f)]
CLOCK=0.; CLOUD=.8; RULE=0; FARSEA=False; NEARSEA=0.; NF=120.
K_=np.array([[0.6297, 0.5855, 0.5572], [-1.3978, 0.5341, 2.5679], [0.1713, -0.451, -1.2749], [0.0744, 0.0634, 0.0675], [0.2073, 0.2437, 0.3253], [0.0608, 0.0317, -0.0478]])*255
def farsea(v): u=v/np.linalg.norm(v,axis=-1,keepdims=True); el=np.clip(-u[...,2],0,.12); s=u@np.array([-.37489,.55580,.74198]); return np.stack([np.ones_like(el),el,np.sqrt(el),s,s*s,s**3],-1)@K_
S='/mnt/user-data/uploads/game/Reports/local/saltline-small/saltline047c416.stream/playback-car/'; O='/mnt/user-data/outputs/saltline-src/'
J=json.load(open('/tmp/ring/fw/index.all')); FD=lambda n:next((d for d in ('/tmp/ring/fw/',os.environ.get('FW2','/tmp/none/')) if os.path.exists(d+n+'.q')),None); FW=sorted([dict(v,d=FD(v['name']),face=0,size=J['size'],tan=[J['tanH'],J['tanV']]) for v in J['views'] if FD(v['name'])],key=lambda v:v['s'])
RG={}
for d in ('pk','pk61'):
    for v in json.load(open('/tmp/ring/%s/index.json'%d))['views']: RG.setdefault(v['name'],dict(v,d='/tmp/ring/%s/'%d))
RG=list(RG.values()); FAR=[dict(v,d='/tmp/ring/pk60/') for v in json.load(open('/tmp/ring/pk60/index.json'))['views']] if os.path.exists('/tmp/ring/pk60/index.json') else []
TB={}
def tags(d,n,sets):
    if n not in TB: b=np.fromfile((S if n=='tags' else O)+n+'.bin',np.uint8); TB[n]=(b,json.load(open((S if n=='tags' else O)+n+'.json')))
PIC=collections.OrderedDict(); TAGFN=None
def load(v,sets):
    k=v['d']+v['name']
    if k not in PIC: PIC[k]=(np.fromfile(k+'.q',QT),C.picture(k+'.astc'),C.picture(k+'-b.astc')); 
    while len(PIC)>24: PIC.popitem(last=False)
    q,p,b=PIC[k]; q=q.copy(); own=True
    for s in sets:
        if callable(s): m=s(v,q)
        else:
            tags(0,s,0); e=TB[s][1].get(v['name']); m=TB[s][0][e[0]:e[0]+e[1]] if e and e[1]==len(q) else None
        if m is not None: q['flag']=(q['flag']&7)|(m.astype(np.uint16)<<3); own=False
    return np.ascontiguousarray(q),p,b,own
class LL: pass
LN=LL(); LN.v=sorted([v for v in RG if v['face']==1],key=lambda v:v['s'])
def cam(X,deg,W=1434,lat=0.,pitch=0.): c=R.camera([LN],X,deg,W,W*1320//2868,lat,pitch); return c
soft=lambda x:(lambda q:q*q*(3-2*q))(max(0,min(1,x)))
TH=.012; FLOOR=0; FE=12.
def choose(c,sharp,far=False,most=5,drop=()):
    p=np.array(c['pos']); fw=c['forward']; H=math.atan2(fw[1],fw[0]); half=math.atan(c['tanH'])+.035; ap=lambda a,b:abs(math.atan2(math.sin(a-b),math.cos(a-b))); hv=lambda v:math.atan2(v['forward'][1],v['forward'][0])
    best=min(range(len(FW)),key=lambda k:np.linalg.norm(np.array(FW[k]['pos'])-p)); sw=ap(H,hv(FW[best])); turned=soft((sw-.10)/.25); A=[]
    for v in RG+(FAR if far else [])+FW[max(0,best-5):best+6]:
        if v['name'] in drop: continue
        d=float(np.linalg.norm(np.array(v['pos'])-p))
        if d>=13 or ap(H,hv(v))>math.atan(v['tan'][0])+half: continue
        A.append((d,v))
    A.sort(key=lambda q:q[0]); seen=[0]*24; taken=lows=0; al=[]
    for d,v in A:
        if v['forward'][2]<-.6: lows+=1; (lows<=2) and al.append((d,v,True)); continue
        dr=H-hv(v); az=math.atan2(math.sin(dr),math.cos(dr)); wide=math.atan(v['tan'][0])-.07; ss=[b for b in range(24) if abs(half*(b/11.5-1)+az)<wide]; news=any(seen[b]<2 for b in ss)
        if taken>=most and (not news or taken>=8): continue
        taken+=1
        for b in ss: seen[b]+=1
        al.append((d,v,False))
    main=[d for d,v,l in al if not l]; cut=main[most] if len(main)>most else 13; cl=lambda d,e:(.8/(d+.4))**e; wl,wf=cl(cut,4),max(cl(main[0],4),1e-20); le,fu=cl(cut,sharp),max(cl(main[0],sharp),1e-20); out=[]
    for d,v,l in al:
        st=max(0,cl(d,4)-wl)/wf; s=min(1,st)*.05 if l else (.97*max(0,cl(d,sharp)-le)/fu+.03*st if sharp>4 else st); s=s if l else max(s,3e-3 if not FLOOR else max(FLOOR*min(1,((main[min(1,len(main)-1)]+.4)/(d+.4))**FE),1e-3))
        if turned<1: pl=2e-2*s; s=pl+(s-pl)*turned          # (the two down the road are not mixed here)
        out.append((s,d,v))
    return sorted(out,key=lambda q:-q[0]),turned
def sett(c,v,n,turned,level=1):
    W,H=c['size']; k=Set(); D=np.stack([np.array(c['right']),-np.array(c['upv']),np.array(c['forward'])]); B=np.stack([np.array(v['right']),-np.array(v['up']),np.array(v['forward'])]); k.M[:]=list((D@B.T).ravel()); k.t[:]=list(D@(np.array(v['pos'])-np.array(c['pos']))); k.pos[:]=v['pos']; k.F[:]=v['forward']; k.R[:]=v['right']; k.Up[:]=v['up']; k.tanH,k.tanV=v['tan']; k.f=W/2/c['tanH']; k.sc=W/2090.; k.loss=turned; k.VW,k.VH=v['size']; k.W,k.H=W,H; k.front=v['front']; k.n=n; k.level=level; k.clock=CLOCK; k.cloud=CLOUD; k.rule=RULE; return k
def shots(c,pk,turned,sets,keep=None):
    W,H=c['size']; mean=np.zeros((H,W,4),np.float32); mw=np.zeros((H,W),np.float32)
    for s,d,v in pk:
        q,p,b,own=load(v,sets); col=np.zeros((H,W,4),np.float32); nr=np.zeros((H,W),np.float32); id=np.zeros((H,W),np.int32); L.shot(P(q),ctypes.byref(sett(c,v,len(q),turned)),P(p),p.shape[1],p.shape[0],P(b),b.shape[1],b.shape[0],P(col),P(nr),P(id))
        if keep is not None: keep.append((v,s,d,own,q,col,nr,id))
        L.lay(W*H,P(col),P(nr),f(s*64),P(mean),P(mw))
    return mean,mw
SEA=os.environ.get('SEA','/tmp/road/seamap.png,/tmp/road/shore.png').split(',')
class Fr(ctypes.Structure): _fields_=[('pos',f*3),('F',f*3),('R',f*3),('U',f*3),('tx',f),('ty',f)]
def fr(v,tx,ty): o=Fr(); o.pos[:]=list(map(float,v['pos'])); o.F[:]=list(map(float,v['forward'])); o.R[:]=list(map(float,v['right'])); o.U[:]=list(map(float,v.get('upv',v.get('up')))); o.tx,o.ty=tx,ty; return o
L.lay2.restype=f
def shots2(c,pk,turned,sets,maxn=2,nearest=.15):
    W,H=c['size']; mean=np.zeros((H,W,4),np.float32); mw=np.zeros((H,W),np.float32); op=np.ones((H,W),np.uint8); B=(Fr*len(pk))(*[fr(v,*(v['tan'] if v['forward'][2]>-.6 else (-1.,1.))) for s,d,v in pk]); C_=fr(c,c['tanH'],c['tanH']*H/W); cost=[]
    for n,(s,d,v) in enumerate(pk):
        q,p,b,own=load(v,sets); col=np.zeros((H,W,4),np.float32); nr=np.zeros((H,W),np.float32); id=np.zeros((H,W),np.int32); L.shot(P(q),ctypes.byref(sett(c,v,len(q),turned)),P(p),p.shape[1],p.shape[0],P(b),b.shape[1],b.shape[0],P(col),P(nr),P(id))
        cost.append(round(float(L.lay2(W,H,P(col),P(nr),f(s*64),f(pk[n+1][0]*64 if n+1<len(pk) else 0),P(mean),P(mw),P(op),ctypes.byref(C_),B,n,f(nearest),maxn)),3))
    return mean,mw,cost
MAP=[cv2.imread(SEA[0]).astype(np.float32)]; SH=cv2.imread(SEA[1],0).astype(np.float32)/255*80
for _ in range(2): MAP.append(cv2.resize(MAP[-1],None,fx=.5,fy=.5,interpolation=cv2.INTER_AREA))
bil=lambda im,x,y:cv2.remap(im,x.astype(np.float32),y.astype(np.float32),cv2.INTER_LINEAR,borderMode=cv2.BORDER_REPLICATE); ss=lambda a,b,x:(lambda t:t*t*(3-2*t))(np.clip((x-a)/(b-a),0,1))
def rays(c): W,H=c['size']; x=((np.arange(W)+.5)/W*2-1)*c['tanH']; y=(1-(np.arange(H)+.5)/H*2)*c['tanH']*H/W; return np.array(c['forward'])+x[None,:,None]*np.array(c['right'])+y[:,None,None]*np.array(c['upv'])
def water(c,mean,mw,rule=None):
    v=rays(c); e=c['pos']; far=(e[2]-.1)/np.maximum(-v[...,2],1e-5); p=np.array(e[:2])+v[...,:2]*far[...,None]; off=np.abs(mw*far-1); is_=np.where(far<150,1-ss(.03,.065,off),np.where(far<400,1-ss(.12,.25,off),1-ss(.0025,.0040,mw))); D=bil(SH,(p[...,0]+254)/.6-.5,(p[...,1]-3440)/.6-.5); D=np.where((p[...,1]<3440)|(p[...,1]>3440+7488*.15),D,D)
    seen=mean[...,:3].copy(); m2=bil(MAP[2],(p[...,0]+254)/.6-.5,(p[...,1]-3440)/.6-.5); wet=np.maximum(ss(.03,.10,(seen[...,0]-seen[...,2])/255),ss(.70,.85,seen.min(-1)/255)); a=mean[...,3]
    if rule: is_,seen=rule(c,locals())
    else:
        own=NEARSEA*(1-ss(NF,2*NF,far)); g=((a<=0)|((a<TH)&(D>8)&(wet*own<.5)))&(v[...,2]<=-1.2e-3); KN=ss(-212,-180,p[...,0])*ss(3442,3455,p[...,1])*(1-ss(4540,4558,p[...,1])); m2=(farsea(v)+(m2-farsea(v))*KN[...,None]) if FARSEA else m2; seen=np.where(g[...,None],m2,seen); is_=np.where(g,1,is_*wet)
    is_=is_*ss(0,1.5,D)*(v[...,2]<=-1.2e-3); kn=ss(-212,-180,p[...,0])*ss(3442,3455,p[...,1])*(1-ss(4540,4558,p[...,1])); m0=bil(MAP[0],(p[...,0]+254)/.15-.5,(p[...,1]-3440)/.15-.5); kn=kn*(1-NEARSEA*(1-ss(NF,2*NF,far))); base=seen+(m0-seen)*kn[...,None]; q=p-np.array([6.2,4.4])*CLOCK; x,y=q[...,0],q[...,1]; n=np.sin(.023*x+1.4*np.sin(.017*y+.6))+np.sin(.027*y-1.2*np.sin(.019*x+1.9))+.45*np.sin(.071*x+.053*y+1.1*np.sin(.041*y)); base=base*(1-(CLOUD*ss(.35,1.25,n))[...,None]*np.array([.20,.26,.30])); return np.clip(seen+(base-seen)*is_[...,None],0,255).astype(np.uint8),is_,D,far
