"""SALTLINE: the map of the sea from above for the live sea (Sea.swift): python3 sea.py step by step as on 24 December 2026: 1 all pictures laid on the sea level (seamap.c), 2 boats and gaps filled, the shore and the distance from it, 3 packed for the phone. Paths as used in the cloud machine (/tmp/ring: the packs, /tmp/road: work)."""
STEP1 = r'''
import sys,os,json,ctypes,time,numpy as np,cv2
os.environ['ASTC_BIN']='/tmp/cab/astcenc'; sys.path.insert(0,'/home/claude/w/merge/Experiments/SaltlineBake/playback'); import ring_c as RC, tags as T
QT=T.QT; f=ctypes.c_float; L=ctypes.CDLL('/tmp/road/seamapc.so')
class View(ctypes.Structure): _fields_=[('pos',f*3),('r',f*3),('u',f*3),('f',f*3),('tx',f),('ty',f),('W',ctypes.c_int),('H',ctypes.c_int),('pic',ctypes.c_void_p),('h',ctypes.c_void_p)]
X0,Y0,DX,M,N=-254.0,3440.0,0.15,2560,7488
J=json.load(open('/tmp/ring/fw/index.json')); todo=[('/tmp/ring/fw/',v,*J['size'],J['tanH'],J['tanV']) for v in J['views']]
for d in ('/tmp/ring/pk/','/tmp/ring/pk60/'): todo+=[(d,v,*v['size'],*v['tan']) for v in json.load(open(d+'index.json'))['views'] if v['forward'][2]>-.6 and (v['forward'][0]<.35)]
acc=np.zeros((N,M,4),np.float32); t0=time.time(); print(len(todo),flush=True)
for n,(d,v,W,H,tx,ty) in enumerate(todo[::int(sys.argv[1]) if len(sys.argv)>1 else 1]):
    q=np.fromfile(d+v['name']+'.q',QT); _,m=T.one((d+v['name']+'.q',v,W,H,tx,ty)); q=q[:v['front']]; m=m[:v['front']]; h=np.zeros((H,W),np.float32)
    # the sea's pieces, then whatever stands before them
    k=q['flag']&7
    for a in q[(m==2)&(k!=1)]: h[a['y']:a['y']+a['s'],a['x']:a['x']+a['s']]=1
    for a in q[(m!=2)&((k==0)|(k==1))]: h[a['y']:a['y']+a['s'],a['x']:a['x']+a['s']]=0
    if h.max()==0: continue
    p=RC.picture(d+v['name']+'.astc'); w=View(); w.pos[:]=v['pos']; w.r[:]=v['right']; w.u[:]=v['up']; w.f[:]=v['forward']; w.tx,w.ty=tx,ty; w.W,w.H=W,H; w.pic=p.ctypes.data; w.h=h.ctypes.data
    L.sea(ctypes.byref(w),f(X0),f(Y0),f(DX),M,N,f(.1),f(300),RC.ptr(acc))
    if n%50==0: print(n,round(time.time()-t0),flush=True)
np.save('/tmp/road/sea.npy',acc); c=acc[...,:3]/np.maximum(acc[...,3:],1e-12); cv2.imwrite('/tmp/road/sea.jpg',cv2.resize(np.where(acc[...,3:]>0,c,(255,0,255)).astype(np.uint8),None,fx=.25,fy=.25,interpolation=cv2.INTER_AREA)[::-1],[1,88])
'''
STEP2 = r'''
import numpy as np,cv2
a=np.load('/tmp/road/sea.npy',mmap_mode='r'); N,M=a.shape[:2]; w=np.array(a[...,3]); c=(np.array(a[...,:3])/np.maximum(w,1e-12)[...,None]).astype(np.float32); have=w>0; del a
q=lambda x:cv2.resize(x,(M//4,N//4),interpolation=cv2.INTER_AREA)
C=q(c*have[...,None]); H=q(have.astype(np.float32)); C=C/np.maximum(H,1e-3)[...,None]; H=H>.5; b,g,r=C[...,0],C[...,1],C[...,2]
wet=H&((b-r>9)|(C.min(-1)>175)); wet=cv2.morphologyEx(wet.astype(np.uint8),cv2.MORPH_OPEN,np.ones((5,5))); wet=cv2.morphologyEx(np.pad(wet,40),cv2.MORPH_CLOSE,cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(9,9)))[40:-40,40:-40]
n,l,st,_=cv2.connectedComponentsWithStats(wet); wet=(l==1+np.argmax(st[1:,4])).astype(np.uint8)
# fill to the left edge and holes: everything seaward of the last wet cell of a row is sea; smooth the shore
sh=np.array([np.max(np.nonzero(x)[0]) if x.any() else -1 for x in wet]).astype(np.float32); sh=cv2.medianBlur(sh[:,None].astype(np.float32),5)[:,0]; k=np.isfinite(sh)
from numpy import convolve
s2=convolve(np.pad(sh,12,'edge'),np.hanning(25)/np.hanning(25).sum(),'same')[12:-12]; mask=(np.arange(M//4)[None]<s2[:,None]).astype(np.uint8)
D=cv2.distanceTransform(mask,cv2.DIST_L2,5)*.6; print('shore x',(-254+s2*.6)[::200].round(1))
# the map: only water in it; boats, buoys and gaps filled from round about
dry=((C[...,0]-C[...,2]<14)&(C.min(-1)<170))|(C.max(-1)<70)|~H; dry=cv2.dilate(dry.astype(np.uint8),np.ones((3,3))); xx=np.arange(M//4)[None]; far=xx<100
# in the deep part compare with a wide median
med=cv2.medianBlur(C.clip(0,255).astype(np.uint8),5); med=cv2.blur(med,(61,61)); dev=np.abs(C-med).max(-1)>26; deep=(D>70); dry=dry|((dev&deep).astype(np.uint8)); dry=cv2.dilate(dry,np.ones((3,3)))
ok=(1-dry).astype(np.float32); F=C*ok[...,None]; W=ok.copy(); out=C.copy(); fill=np.zeros_like(C); fw=np.zeros_like(W)
for s in (2,5,12,30,80): B=cv2.GaussianBlur(F,(0,0),s); V=cv2.GaussianBlur(W,(0,0),s); t=(V>.02)&(fw==0); fill[t]=(B/np.maximum(V,1e-6)[...,None])[t]; fw[t]=1
big=cv2.resize(fill,(M,N),interpolation=cv2.INTER_LINEAR); d2=cv2.GaussianBlur(cv2.resize(cv2.dilate(dry,np.ones((3,3))).astype(np.float32),(M,N)),(0,0),4)[...,None]; d2=np.maximum(d2,(~have)[...,None].astype(np.float32)); full=c*(1-d2)+big*d2; full=np.where(np.isfinite(full),full,big)
cv2.imwrite('/tmp/road/seamap.png',full.clip(0,255).astype(np.uint8)); cv2.imwrite('/tmp/road/shore.png',(D/80*255).clip(0,255).astype(np.uint8)); v=q(full); v=np.hstack([v,cv2.applyColorMap((D*3).clip(0,255).astype(np.uint8),cv2.COLORMAP_TURBO).astype(np.float32)]); cv2.imwrite('/tmp/road/seav.jpg',v[::-1].clip(0,255).astype(np.uint8),[1,88])
'''
STEP3 = r'''
import cv2,json,subprocess,numpy as np
im=cv2.imread('/tmp/road/seamap.png'); sh=cv2.imread('/tmp/road/shore.png',0); h,w=im.shape[:2]; d=b''; x=im; L=6
for l in range(L): cv2.imwrite('/tmp/road/t.png',x); subprocess.run(['/tmp/cab/astcenc','-cl','/tmp/road/t.png','/tmp/road/t.astc','6x6','-medium','-silent'],check=True); d+=open('/tmp/road/t.astc','rb').read()[16:]; x=cv2.resize(x,(x.shape[1]//2,x.shape[0]//2),interpolation=cv2.INTER_AREA)
open('/tmp/road/out/sea.bin','wb').write(d+sh.tobytes()); json.dump(dict(w=w,h=h,levels=L,x0=-254.0,y0=3440.0,dx=.15,sw=sh.shape[1],sh=sh.shape[0]),open('/tmp/road/out/sea.json','w')); print(len(d),w,h,sh.shape)
'''
if __name__ == '__main__':
    import sys; exec({'1': STEP1, '2': STEP2, '3': STEP3}[sys.argv.pop(1)])
