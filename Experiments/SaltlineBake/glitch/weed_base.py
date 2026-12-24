import sys,json,glob,os,numpy as np,cv2
sys.path.insert(0,'/home/claude/w/shadow/Experiments/SaltlineBake/playback'); os.environ['PB_BASE']='5400'
import layers as LY
D='/tmp/shadow/weed/v'; N=sorted(os.path.basename(f)[:-5] for f in glob.glob(D+'/v*.json')); M={n:json.load(open(f'{D}/{n}.json')) for n in N}; S={n:int(n[1:])/100-5400 for n in N}
W,H=3264,1536; F=W/2/.86; AX={n:LY.axes(M[n]) for n in N}; PO={n:np.array(M[n]['pos']) for n in N}
J=json.load(open('/mnt/user-data/uploads/game/Reports/local/saltline-small/saltline047c416.stream/playback/index.json'))['views']; P=np.array([v['pos'] for v in J]); SS=np.array([v['s'] for v in J]); G=np.gradient(P[:,:2],axis=0); G/=np.linalg.norm(G,axis=1)[:,None]
gx,gy=np.meshgrid((np.arange(W)+.5-W/2)/F,(np.arange(H)+.5-H/2)/F)
def world(n,w,sel=None):
    x,y=(gx,gy) if sel is None else (gx[sel],gy[sel]); d=np.stack([x,y,np.ones_like(x)],-1)@AX[n]; ww=w if sel is None else w[sel]; return PO[n]+d/np.maximum(ww,1e-5)[...,None]
def road(p,k0,k1):
    """along, left, height over the road"""
    b=np.full(len(p),1e9); al=np.zeros(len(p)); le=np.zeros(len(p))
    for k in range(k0,k1):
        e=p[:,:2]-P[k,:2]; t=e@G[k]; m=abs(t)<b; b[m]=abs(t[m]); al[m]=SS[k]+t[m]; le[m]=(G[k,0]*e[:,1]-G[k,1]*e[:,0])[m]
    return al,le,p[:,2]-(np.interp(al,SS,P[:,2])-1.9)
def load(n): z=np.load(f'{D}/{n}.z.npz'); return cv2.imread(f'{D}/{n}.png',-1),LY.inv_depth(z['q']),z
K0=int(np.argmin(abs(SS-456)))
