import numpy as np, json, ctypes, cv2, sys, subprocess, os
D='/home/claude/game/Experiments/SaltlineBake/area-results/look-20/'
so='/tmp/phoneview-raster.so'
if not os.path.exists(so): subprocess.run(['gcc','-O3','-march=native','-ffast-math','-shared','-fPIC','/home/claude/game/Experiments/SaltlineBake/phoneview/raster.c','-o',so],check=True)
lib=ctypes.CDLL(so)
def load(k):
    j=json.load(open(D+f'view-{k}.json')); z=np.load(D+f'view-{k}.npz'); im=cv2.imread(D+f'view-{k}.jpg')[...,::-1]
    return j, z['rel'].astype(np.float32), z['seen'], im
def mesh(j, rel, seen, cut=1.10):
    H,W=seen.shape; c=np.array(j['at'],np.float32)
    P=np.concatenate([rel, rel[:, :1]],1)+c; S=np.concatenate([seen, seen[:, :1]],1); d=np.linalg.norm(np.concatenate([rel, rel[:, :1]],1),axis=-1)
    uu,vv=np.meshgrid(np.arange(W+1)+0.5, np.arange(H)+0.5)
    idx=np.arange(H*(W+1)).reshape(H,W+1)
    a=idx[:-1,:-1]; b=idx[:-1,1:]; cc=idx[1:,:-1]; e=idx[1:,1:]
    T=np.concatenate([np.stack([a,cc,b],-1).reshape(-1,3), np.stack([b,cc,e],-1).reshape(-1,3)])
    dv=d.reshape(-1); sv=S.reshape(-1)
    dt=dv[T]; ok=sv[T].all(1)&(dt.max(1)/np.maximum(dt.min(1),1e-3)<cut)
    return P.reshape(-1,3), np.stack([uu,vv],-1).reshape(-1,2).astype(np.float32), T[ok].astype(np.uint32)
def render(cam, meshes, W, H, focal):
    M=np.array(cam['matrix_world'],np.float32); eye=M[:3,3]; R=np.stack([M[:3,0],M[:3,1],-M[:3,2]]).astype(np.float32)
    zb=np.full(W*H,1e30,np.float32); om=np.full(W*H,-1,np.int32); ot=np.full(W*H,-1,np.int32); oa=np.zeros((W*H,7),np.float32)
    al=(ctypes.c_void_p*1)(); aw=np.zeros(1,np.int32); ah=np.zeros(1,np.int32)
    for k,(P,UV,T) in enumerate(meshes):
        Pv=np.ascontiguousarray((P-eye)@R.T,dtype=np.float32); A=np.zeros((len(P),7),np.float32); A[:,:2]=UV; A=np.ascontiguousarray(A); T=np.ascontiguousarray(T); tm=np.zeros(len(T),np.int32)
        lib.raster(W,H,ctypes.c_float(focal),Pv.ctypes.data_as(ctypes.c_void_p),A.ctypes.data_as(ctypes.c_void_p),T.ctypes.data_as(ctypes.c_void_p),len(T),tm.ctypes.data_as(ctypes.c_void_p),al,aw.ctypes.data_as(ctypes.c_void_p),ah.ctypes.data_as(ctypes.c_void_p),k,zb.ctypes.data_as(ctypes.c_void_p),om.ctypes.data_as(ctypes.c_void_p),ot.ctypes.data_as(ctypes.c_void_p),oa.ctypes.data_as(ctypes.c_void_p))
    return zb.reshape(H,W), ot.reshape(H,W), oa.reshape(H,W,7)
def shade(ot, oa, ims):
    H,W=ot.shape; out=np.zeros((H,W,3),np.float32)
    for k,im in enumerate(ims):
        m=ot==k
        if not m.any(): continue
        u=oa[...,0][m]-0.5; v=oa[...,1][m]-0.5; ih,iw=im.shape[:2]
        x0=np.floor(u).astype(int); y0=np.clip(np.floor(v).astype(int),0,ih-2); fx=(u-x0)[:,None]; fy=np.clip(v-y0,0,1)[:,None]; f=im.astype(np.float32)
        out[m]=(f[y0,x0%iw]*(1-fx)+f[y0,(x0+1)%iw]*fx)*(1-fy)+(f[y0+1,x0%iw]*(1-fx)+f[y0+1,(x0+1)%iw]*fx)*fy
    return out
