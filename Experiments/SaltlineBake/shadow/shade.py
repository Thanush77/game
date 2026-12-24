"""How much sun lies on the road, every 25 cm along and across it, read from the cloud's pictures. usage: shade.py  -> /tmp/shadow/shade.npy"""
import sys,os,json,subprocess,glob,shutil,numpy as np,cv2
sys.path.insert(0,'/tmp/shadow'); from tone import *; import astc
J=json.load(open('/mnt/user-data/uploads/game/Reports/local/saltline-small/saltline047c416.stream/playback/index.json')); V=J['views']; P=np.array([v['pos'] for v in V]); 
d=np.r_[0,np.cumsum(np.hypot(*np.diff(P[:,:2],axis=0).T))]; ST=.25; NS=int((d[-1]+14)/ST); LAT=np.arange(-5.,8.01,ST); NL=len(LAT)     # lat: metres to the left of the pictures' line
F=np.array([v['forward'] for v in V]); hd=np.unwrap(np.arctan2(F[:,1],F[:,0]))
def path(s):
    k=np.clip(np.searchsorted(d,s,'right')-1,0,len(d)-2); t=(s-d[k])/(d[k+1]-d[k]); p=P[k]+(P[k+1]-P[k])*t[...,None]; h=hd[k]+(hd[k+1]-hd[k])*np.clip(t,0,1.5); return p,h
S=(np.arange(NS)+.5)*ST; PP,HH=path(S)
W=np.zeros((NS,NL)); A=np.zeros((NS,NL,3))
def LUT(b): return cv2.resize(inv(cv2.resize(b,None,fx=.25,fy=.25,interpolation=cv2.INTER_AREA).astype(np.float32)).astype(np.float32),(b.shape[1],b.shape[0]),interpolation=1)
def add(k,im):
    v=V[k]; e=np.array(v['pos']); r,u,f=[np.array(v[x]) for x in('right','up','forward')]; i0=max(0,int((d[k]+2.6)/ST)); i1=min(NS,int((d[k]+11)/ST)); 
    if i1<=i0: return
    c=PP[i0:i1,None]+np.stack([-np.sin(HH[i0:i1])[:,None]*LAT,np.cos(HH[i0:i1])[:,None]*LAT,np.full((i1-i0,NL),-1.9)],-1); q=c-e; z=q@f; x=(q@r)/z/J['tanH']; y=(q@u)/z/J['tanV']; ok=(z>1)&(abs(x)<.98)&(y>-.99)&(y<.99)
    H,Wd=im.shape[:2]; T=780; L=np.zeros((H,Wd,3),np.float32); L[T:]=cv2.blur(LUT(im[T:]),(41,25)); s=cv2.remap(L.astype(np.float32),((x*.5+.5)*Wd-.5).astype(np.float32),((.5-y*.5)*H-.5).astype(np.float32),1); w=ok/np.maximum(z,1); W[i0:i1]+=w; A[i0:i1]+=s*w[...,None]
if __name__=='__main__':
    R='51405502225514058896275148473026151484801902'; names={v['name']:k for k,v in enumerate(V)}; done=0
    for j in range(60):
        T='/tmp/shadow/kmt'; shutil.rmtree(T,ignore_errors=True)
        if subprocess.run(['git','clone','-q','--depth','1','-b',f'saltline-kmp-{R}-{j}','https://github.com/Thanush77/game',T],capture_output=True).returncode: print('no part',j,flush=True); continue
        for f in sorted(glob.glob(T+'/playback/v*.astc')):
            n=os.path.basename(f)[:-5]
            if n.endswith('-b') or n not in names: continue
            im=astc.read(f)[...,:3]; add(names[n],im); done+=1
        if j%10==0: print(j,done,flush=True)
    shutil.rmtree(T,ignore_errors=True); np.savez('/tmp/shadow/shade.npz',A=A/np.maximum(W,1e-9)[...,None],W=W,LAT=LAT,S=S,d=d); print('views',done)
