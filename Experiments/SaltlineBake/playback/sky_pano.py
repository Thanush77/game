"""SALTLINE: one clean sky, for every place that no picture shows (26 December 2026, 21:00). The sky stands at infinity: every picture round the car that sees a direction free sees the same clouds there. For each direction the
middle one of up to K of them (so that a leaf, a wire or a cut edge in one of them does not count). A level map: across the way round (from world x, against the clock), up from -1 to 41 degrees above the horizon.
   python3 sky_pano.py STREAM OUT.png [every nth view]     needs /tmp/astcenc"""
import json,numpy as np,sys,os,subprocess,cv2
from multiprocessing import Pool
W,H,LO,HI,K=4096,768,-1.0,41.0,13; S=sys.argv[1]+'/'; OUT=sys.argv[2]; STEP=int(sys.argv[3]) if len(sys.argv)>3 else 5
QT=np.dtype([('x','<u2'),('y','<u2'),('s','<u2'),('flag','<u2'),('w0','<f4'),('wx','<f4'),('wy','<f4')])
def one(v):
    nm=v['name']; p=S+'playback-ring/%s.astc'%nm; t='/tmp/pano-%d.bmp'%os.getpid()
    if not os.path.exists(p): return None
    subprocess.run(['/tmp/astcenc','-dl',p,t,'-silent'],check=True); im=cv2.imread(t,-1)[...,:3]; os.remove(t); w,h=v['size']; k=im.shape[1]/w
    q=np.fromfile(S+'playback-ring/%s.q'%nm,QT)[:v['front']]; m=np.zeros((int(round(h/2)),int(round(w/2))),np.uint8)
    for a in q[(q['w0']<1/8000)&(abs(q['wx'])<1e-6)&(abs(q['wy'])<1e-6)&(q['s']>=4)]: m[a['y']//2:(a['y']+a['s'])//2,a['x']//2:(a['x']+a['s'])//2]=1
    m=cv2.erode(m,np.ones((7,7),np.uint8))          # (three steps from any edge: no leaf's rim)
    F,R,U=[np.array(v[z]) for z in('forward','right','up')]; tx,ty=v['tan']; az0=np.degrees(np.arctan2(F[1],F[0])); half=np.degrees(np.arctan(tx*1.45))
    ci=np.arange(int(np.floor((az0-half)/360*W)),int(np.ceil((az0+half)/360*W))+1); az=np.radians((ci+.5)/W*360); el=np.radians(HI-(np.arange(H)+.5)/H*(HI-LO)); A,E=np.meshgrid(az,el)
    d=np.stack([np.cos(E)*np.cos(A),np.cos(E)*np.sin(A),np.sin(E)],-1); f=d@F; f[f<.05]=np.nan; X=(d@R/f/tx+1)/2*w; Y=(1-d@U/f/ty)/2*h; ok=(X>4)&(X<w-5)&(Y>4)&(Y<h-5); X=np.nan_to_num(X,nan=-9).astype(np.float32); Y=np.nan_to_num(Y,nan=-9).astype(np.float32)
    g=cv2.remap(im,X*k-.5,Y*k-.5,cv2.INTER_LINEAR); mm=cv2.remap(m,X/2,Y/2,cv2.INTER_NEAREST); r,c=np.nonzero(ok&(mm>0)); return r.astype(np.int32),(ci[c]%W).astype(np.int32),g[r,c]
if __name__=='__main__':
    # (in slices of 150 seconds, each call goes on where the last one stopped; "end" as the first word of OUT's place writes the map)
    import time; t0=time.time(); V=json.load(open(S+'playback-ring/index.json'))['views'][::STEP]; np.random.default_rng(1).shuffle(V); A='/tmp/pano-st.npy'
    if os.path.exists(A): st=np.load(A,mmap_mode='r+'); n=np.load('/tmp/pano-n.npy'); at=int(open('/tmp/pano-at').read())
    else: st=np.lib.format.open_memmap(A,'w+',np.uint8,(K,H,W,3)); n=np.zeros((H,W),np.uint8); at=0
    with Pool(3) as P:
        while at<len(V) and time.time()-t0<140:
            for o in P.imap(one,V[at:at+24]):
                if o is None: continue
                r,c,g=o; a=n[r,c]<K; r,c,g=r[a],c[a],g[a]; st[n[r,c],r,c]=g; n[r,c]+=1
            at+=24
    st.flush(); np.save('/tmp/pano-n.npy',n); open('/tmp/pano-at','w').write(str(at)); print('views',at,'of',len(V),'seen',round(float((n>0).mean()),3),'whole',round(float((n>=7).mean()),3))
    if at>=len(V):
        lum=st.astype(np.float32)@np.float32([.13,.62,.25]); lum[np.arange(K)[:,None,None]>=n[None]]=1e9; o=np.argsort(lum,0); pick=np.take_along_axis(o,(np.maximum(n,1).astype(np.int64)//2)[None],0)[0]
        rr,cc=np.mgrid[0:H,0:W]; out=np.array(st)[pick,rr,cc]; out[n==0]=0; cv2.imwrite(OUT,np.dstack([out,n*19])); print('written')
