import sys; sys.path.insert(0,'/tmp/shadow'); import numpy as np,cv2,json,rect; from mesh import *; from data import N
rect.X0,rect.Y0,rect.S,rect.GW,rect.GH=-3.6,-2.6,200,1440,1040
j,V,T,O=load(True); P=V[T].copy(); P[...,0]+=.1662
A=np.load('/tmp/shadow/ao.npy'); rows=[]
for n in N:
    yaw=json.load(open(f'/tmp/v/c{n}.json'))['yaw']; c,v,ok=rect.rect(n); m=1-cast(P,sundirs(yaw,32),-3.6,-2.6,200,1440,1040,'s')
    red=lambda a:a.reshape(260,4,360,4,-1).mean((1,3)); f=red(ok.astype(np.float32))[...,0]>.99
    a=np.moveaxis(A,0,-1); r=np.concatenate([red(v),red(c),red(m[...,None]),a,np.dstack(np.meshgrid(np.arange(360),np.arange(260)))],-1); rows.append(r[f])
R=np.concatenate(rows); np.save('/tmp/shadow/rows.npy',R); print(R.shape)
