import sys; sys.path.insert(0,'/tmp/shadow'); from truth import *; import cv2,subprocess
need=int(sys.argv[1]); cellb=float(sys.argv[2]); S=int(sys.argv[3])
j,V,T0,O0,(WP,WT)=truth(); T0=T0[O0<0]; I=np.frombuffer(open(D+'car.bin','rb').read()[j['vertexCount']*32:],np.uint32); low=lambda m:m['name'].lower()
def sel(f): return np.concatenate([I[p['first']:p['first']+p['count']].reshape(-1,3) for p in j['parts'] if p['wheel']<0 and f(j['materials'][p['material']])])
body=sel(lambda m:m['kind'] in('paint','glass','light') or low(m) in('mechanical','mirror','material_2','exhaust')); carb=sel(lambda m:low(m)=='carbon'); carb=carb[~(V[carb,2]>.9).any(1)]; wing=WT+len(V)-len(WP)
G=(-3.8,-3.0,S,int(7.6*S),int(6*S)); dirs=np.concatenate([sundirs(y,1) for y in np.arange(0,2*np.pi,2*np.pi/36)]); rng=np.random.default_rng(1)
def cluster(T,cell):
    if cell==0: u,inv=np.unique(T,return_inverse=True); return V[u],inv.reshape(-1,3)
    q=np.round(V[T.ravel()]/cell).astype(np.int64)+500; key=q[:,0]*1000000+q[:,1]*1000+q[:,2]; u,inv=np.unique(key,return_inverse=True); P=V[T.ravel()]; c=np.stack([np.clip(P[:,0]-.17,-1.2,1.2)+.17,P[:,1]*0,np.full(len(P),.45)],1); r=np.linalg.norm(P-c,axis=1); o=np.lexsort((r,inv)); lastk=np.r_[inv[o][1:]!=inv[o][:-1],True]; C=P[o[lastk]]
    # the outermost point of each cell along its own way out keeps the shape from shrinking
    t=inv.reshape(-1,3); t=t[(t[:,0]!=t[:,1])&(t[:,1]!=t[:,2])&(t[:,0]!=t[:,2])]; return C,np.unique(np.sort(t,1),axis=0)
PV=[];PT=[];n0=0
for T,c in((np.concatenate([wing,carb]),0),(body,cellb)): C,t=cluster(T,c); PV.append(C); PT.append(t+n0); n0+=len(C)
M=np.stack([(cast(V[T0],d[None],*G,'m')>0) for d in dirs]).astype(np.uint8); M.tofile('m.b'); dirs.tofile('g.d')
far=rng.integers(0,len(C),(2500,3)); C[far].astype(np.float32).tofile('g.t'); a=['g.t',str(len(far)),'g.d',str(len(dirs))]+[str(x) for x in G]; subprocess.run(['./inside']+a+['m.b','g.k'],check=True); PT.append(far[np.fromfile('g.k',np.uint8)>0]+n0-len(C))
C=np.concatenate(PV); T=np.concatenate(PT); e=C[T]; T=T[np.argsort(-np.linalg.norm(np.cross(e[:,1]-e[:,0],e[:,2]-e[:,0]),axis=1))]; C[T].astype(np.float32).tofile('g.t'); a[1]=str(len(T)); subprocess.run(['./greedy']+a+['g.k',str(need)],check=True); T=T[np.fromfile('g.k',np.uint8)>0]
u,inv=np.unique(T,return_inverse=True); C=C[u]; T=inv.reshape(-1,3); print('kept',len(C),len(T),'base64',(len(C)*6+len(T)*6)*4//3); np.savez('small.npz',V=C,T=T,W=C[:,0]*0)
