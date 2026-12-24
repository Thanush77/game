import sys; sys.path.insert(0,'/tmp/shadow'); import numpy as np; from mesh import *
import rect
j,V,T,O=load(True); P=V[T].copy(); P[...,0]+=.1662
# directions: cosine weighted, split in zenith/azimuth bins to allow a fit of the sky's shape
nz,na=24,32
def dirs(z0,z1,a0=0,a1=2*math.pi,n1=12,n2=48):   # in sin^2 theta
    o=[]
    for i in range(n1):
        for k in range(n2):
            s2=z0+(z1-z0)*(i+.5)/n1; a=a0+(a1-a0)*(k+.5+.5*(i%2))/n2; t=math.sqrt(s2/(1-s2)); o.append([-t*math.cos(a),-t*math.sin(a),1/(n1*n2)])
    return o
X0,Y0,S,W,H=-3.6,-2.6,50,360,260
out=[]
for z0,z1 in((0,.25),(.25,.5),(.5,.75),(.75,.97)):
    out.append(1-cast(P,dirs(z0,z1),X0,Y0,S,W,H,'ao'))
A=np.stack(out); np.save('/tmp/shadow/ao.npy',A); import cv2; cv2.imwrite('/tmp/shadow/ao.png',(np.vstack([np.hstack(A[:2]),np.hstack(A[2:])])*255).astype(np.uint8))
