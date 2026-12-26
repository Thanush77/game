"""SALTLINE: what the vote of 25 December (clean.py, tags-8, tags-9) took from the pictures round the car, put right (26 December, 19:10, on the Mac).
First (not in this file, done once on the old tags-9, md5 c60ecc12): every piece of the FRONT layer the vote had struck out was given back its mark from before (573,719: trunks, palms, fences, huts), and the plates of the removed signs (mark 4) went.
Then this: the layer behind (guessed and blurred: the smudges) keeps, over the horizon and far off, only what looks like sky, by its colour in NAME-b.astc; under the horizon as the vote had it.   python3 sky_layer.py [FROM TO]   needs /tmp/astcenc"""
import json,numpy as np,collections,sys,os,subprocess,cv2
from multiprocessing import Pool
S=os.environ['HOME']+'/mnt/game/Reports/local/saltline-small/saltline047c416.stream/'; OLD=os.environ['HOME']+'/mnt/game/Reports/local/saltline-lane/in/tags-9-c60ecc12.bin'
R=json.load(open(S+'playback-ring/index.json'))['views']; T=json.load(open(S+'playback-car/tags-9.json')); QT=np.dtype([('x','<u2'),('y','<u2'),('s','<u2'),('flag','<u2'),('w0','<f4'),('wx','<f4'),('wy','<f4')])
old=np.memmap(OLD,np.uint8,'r')
def one(v):
    nm=v['name']; f=v['front']; c=f+v['back']
    if nm not in T or T[nm][1]!=c or v['back']==0: return nm,None,{}
    m=np.array(old[T[nm][0]:T[nm][0]+c]); q=np.fromfile(S+'playback-ring/%s.q'%nm,QT); g=np.arange(f,c); p=S+'playback-ring/%s-b.astc'%nm; t='/tmp/sk-%d.bmp'%os.getpid()
    if not os.path.exists(p): return nm,None,{'nob':1}
    subprocess.run(['/tmp/astcenc','-dl',p,t,'-silent'],check=True); im=cv2.imread(t,-1)[...,:3].astype(np.float32); os.remove(t)
    W,H=v['size']; k=im.shape[1]/W; I=cv2.integral(im); I2=cv2.integral((im.mean(2)-0)**2)
    x0=np.clip((q['x'][g]*k).astype(int),0,im.shape[1]-1); y0=np.clip((q['y'][g]*k).astype(int),0,im.shape[0]-1); n=np.maximum((q['s'][g]*k).astype(int),1); x1=np.minimum(x0+n,im.shape[1]); y1=np.minimum(y0+n,im.shape[0]); A=np.maximum((x1-x0)*(y1-y0),1)[:,None]
    col=(I[y1,x1]-I[y0,x1]-I[y1,x0]+I[y0,x0])/A; b,gg,r=col.T; mid=col.mean(1); var=np.maximum((I2[y1,x1]-I2[y0,x1]-I2[y1,x0]+I2[y0,x0])/A[:,0]-mid**2,0)**.5
    s=q['s'][g].astype(float); X=((q['x'][g]+s/2)/W*2-1)*v['tan'][0]; Y=(1-(q['y'][g]+s/2)/H*2)*v['tan'][1]; F,Rr,U=[np.array(v[z]) for z in('forward','right','up')]; d=F+X[:,None]*Rr+Y[:,None]*U; el=d[:,2]/np.hypot(d[:,0],d[:,1]); far=q['w0'][g]<1/60
    sky=(mid>118)&(b>=r-6)&(b>=gg-10)&(var<26); up=el>0.004; gone=m[f:]==3
    # over the horizon: only what looks like sky and stands far off; the vote's word does not count there. Under it: as the vote had it
    # (only toward the sea, to the road's left: on the land's side what stands far off behind the leaves is a green hill, no sky: left out, clouds stood in the jungle at 690 m)
    az=np.degrees(np.arctan2(d[:,1],d[:,0])-np.degrees(v['yaw']))%360; land=(az>196)&(az<346)          # (yaw is in radians: until 21:45 it was taken for degrees, and the jungle's side kept its pale sky and lost its leaves)
    keep=np.where(up&far&~land,sky,~gone&~(up&land&sky&(el<.35))); keep&=~(up&~far&~land&(mid<118)&(s*k>=8))
    o=np.where(keep,np.where(gone,0,m[f:]),3).astype(np.uint8); return nm,o,{'back':len(g),'kept':int(keep.sum()),'voted out':int(gone.sum()),'far up':int((up&far).sum()),'far up kept':int((up&far&sky).sum())}
if __name__=='__main__':
    new=np.fromfile(S+'playback-car/tags-9.bin',np.uint8); tot=collections.Counter()          # (its front is right already: the pieces given back, the signs' plates gone)
    V=R if len(sys.argv)<2 else R[int(sys.argv[1]):int(sys.argv[2])]
    with Pool(2) as P:
        for nm,o,c in P.imap_unordered(one,V,8):
            tot.update(c)
            if o is not None: v0=T[nm]; new[v0[0]+v0[1]-len(o):v0[0]+v0[1]]=o
    print(dict(tot)); new.tofile(S+'playback-car/tags-9.bin')
