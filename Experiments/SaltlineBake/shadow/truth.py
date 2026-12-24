from mesh import *
import numpy as np
from math import *
def wing():
    k=.946; X=lambda y:-1.7176-k*y; Z=lambda z:1.1541+k*z; P=[];T=[]     # y back from wy, z up from wz (model units)
    def add(v,t): b=len(P); P.extend(v); T.extend([tuple(b+i for i in f) for f in t])
    span=2*.861/k
    def foil(chord,thick,tilt,yc,zc,n,half,camber,ns):
        rings=[]
        for x in np.linspace(-half,half,ns):
            u=abs(x)/half; dip=-.016*(1-u*u*(3-2*u)); c=chord*(1-.10*u**3); a=radians(tilt-2.5*u); ring=[]
            for side in(1,-1):
                for q in(range(n+1) if side==1 else range(n-1,0,-1)):
                    t=(q/n)**1.7; th=thick*chord*(2.969*sqrt(t)-1.26*t-3.516*t*t+2.843*t**3-t**4)*.5+.0009*min(1,t*6); s_,o=(t-.5)*c,-camber*c*4*t*(1-t)+side*th
                    ring.append((X(yc+s_*cos(a)-o*sin(a)),k*x,Z(zc+dip+s_*sin(a)+o*cos(a))))
            rings.append(ring)
        m=len(rings[0]); v=[p for r in rings for p in r]; f=[]
        for i in range(ns-1):
            for j in range(m): a,b=i*m+j,i*m+(j+1)%m; f+=[(a,b,b+m),(a,b+m,a+m)]
        add(v,f)
    foil(.265,.13,6,-.055,.002,4,span/2-.004,.07,9); foil(.112,.13,27,.122,.040,3,span/2-.004,.09,9)
    q=[(-.20,-.03),(-.05,-.075),(.17,-.075),(.215,.086),(.05,.086),(-.2,.024)]; r=.022; O=[]
    for i in range(6):
        p=np.array(q[i]); a=np.array(q[i-1])-p; b=np.array(q[(i+1)%6])-p; a/=np.linalg.norm(a); b/=np.linalg.norm(b); c=np.dot(a,b); half=acos(max(-1,min(1,c)))/2; d=min(r/tan(half),.02); p0,p2=p+a*d,p+b*d
        for t in(0,.5,1): O.append(p0*(1-t)**2+2*p*t*(1-t)+p2*t*t)
    n=len(O)
    for sg in(1,-1):
        for e in(-.004,.004): add([(X(y),sg*.861+e,Z(z)) for y,z in O],[(0,i,i+1) for i in range(1,n-1)])
        add([(X(y),sg*.861+e,Z(z)) for e in(-.004,.004) for y,z in O],[t for i in range(n) for t in((i,(i+1)%n,(i+1)%n+n),(i,(i+1)%n+n,i+n))])
        zb=(.93-1.1541)/k; L=[(-.185+.10*t**1.6,zb-.012+(-.018-zb)*t) for t in np.linspace(0,1,6)]; R=[(-.055+.075*t**1.3+.02*t**6,zb-.03+(-.004-zb)*t) for t in np.linspace(0,1,6)]
        for e in(-.0065,.0065): add([(X(y),sg*.312+e,Z(z)) for y,z in L+R],[t for i in range(5) for t in((i,i+1,i+7),(i,i+7,i+6))])
        for s in(L,R): add([(X(y),sg*.312+e,Z(z)) for e in(-.0065,.0065) for y,z in s],[t for i in range(5) for t in((i,i+1,i+7),(i,i+7,i+6))])
    return np.array(P),np.array(T)
def truth():
    """the full car as the cloud has it: vertices, triangles, wheel (0-3, -1 body), wing triangles"""
    j,V,T,O=load(True); V=V.copy(); V[:,0]+=.1662; I=np.frombuffer(open(D+'car.bin','rb').read()[j['vertexCount']*32:],np.uint32); wingv=np.zeros(len(V),bool)
    for p in j['parts']:
        if j['materials'][p['material']]['name']=='carbon': ix=I[p['first']:p['first']+p['count']]; wingv[ix]=V[ix,2]>.9
    # (posts of the old wing go with it: their lower ends)
    from collections import defaultdict
    car=[p for p in j['parts'] if j['materials'][p['material']]['name']=='carbon'][0]; ct=I[car['first']:car['first']+car['count']].reshape(-1,3); bad=wingv[ct].any(1); badset=set(map(tuple,ct[bad]))
    keep=np.array([not(tuple(t) in badset) for t in T]) if badset else np.ones(len(T),bool)
    P,Q=wing(); return j,np.concatenate([V,P]),np.concatenate([T[keep],Q+len(V)]),np.concatenate([O[keep],np.full(len(Q),-1)]),(P,Q)
if __name__=='__main__':
    import sys,cv2; import rect; from data import N
    j,V,T,O,_=truth(); rect.X0,rect.Y0,rect.S,rect.GW,rect.GH=-2.9,-2.6,300,600,1200
    for n in ['557400']:
        yaw=json.load(open(f'/tmp/v/c{n}.json'))['yaw']; c,v,ok=rect.rect(n); r=((c+1)/(v+1)).mean(-1); lit=np.clip((r-.45)/(.97-.45),0,1); m=1-cast(V[T],sundirs(yaw,32),-2.9,-2.6,300,600,1200,'t'); print(np.abs(m-lit)[ok].mean())
        cv2.imwrite('/tmp/shadow/w.png',np.clip(np.stack([lit*ok,m,m],-1)*255,0,255).astype(np.uint8)[::-1][250:900])
