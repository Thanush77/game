"""patches that jump when the pair of views changes, the camera standing: patch.py SIDE K0 K1 STEP"""
import sys; sys.path.insert(0,'/tmp/shadow/sim'); from drive import *; import cv2,pickle
sd=float(sys.argv[1]); s=Sim(717,330); out=[]
for k in range(int(sys.argv[2]),int(sys.argv[3]),int(sys.argv[4])):
    c,_,_=camera(V[k]['s'],side=sd); pv=abs(sd)>.2; a=s.frame(c,k-1,1.,prev=pv); b=s.frame(c,k,0.,prev=pv); d=np.abs(cv2.blur(a[...,:3].astype(np.float32),(9,9))-cv2.blur(b[...,:3].astype(np.float32),(9,9))).max(-1); e=(d>22).astype(np.uint8); n,l,st,cc=cv2.connectedComponentsWithStats(e)
    big=sorted([(int(st[i,4]),int(st[i,0]),int(st[i,1]),int(st[i,2]),int(st[i,3]),round(float(d[l==i].mean()))) for i in range(1,n) if st[i,4]>=60],reverse=True)[:8]; out.append((k,sum(q[0] for q in big),float((np.maximum(a[...,3],0)<3).mean()),big))
pickle.dump(out,open(f'/tmp/shadow/sim/patch_{sd}.pkl','wb')); t=np.array([o[1] for o in out]); print('side',sd,'patch pixels of %d: median %d, 90%% %d, max %d; holes mean %.3f%%'%(717*330,np.median(t),np.percentile(t,90),t.max(),np.mean([o[2] for o in out])*100))
for o in sorted(out,key=lambda o:-o[1])[:10]: print('  metre',int(V[o[0]]['s']),'patch px',o[1],o[3][:4])
