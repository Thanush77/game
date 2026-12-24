import sys; sys.path.insert(0,'/tmp/shadow'); from tone import *; from spec import ss; from scipy.optimize import minimize,nnls
R=np.load('/tmp/shadow/rows.npy'); v,c,m,a=R[:,:3],R[:,3:6],R[:,6],R[:,7:11]
lv,lc=inv(v),inv(c); r=lc/lv; good=(v[:,2]/v[:,0]>.98)&(v.mean(1)>70)&(v.mean(1)<160)
x=R[:,11]/50-3.6+.01; y=R[:,12]/50-2.6+.01; E=(-6.0087,0,1.8974)
near=(abs(y)<1.9)&(x<.6)
def dia(cx,cy,vx,vy):
    c=cx*vy-cy*vx; d=cx*vx+cy*vy; t=c/(abs(c)+abs(d)+1e-6); return np.where(d<0,np.where(t<0,-2.-t,2.-t),t)
def mirror(x,y,E,p):
    a0,b0,H,xs,xm,ym,f=p[:7]; b0=.3; H=max(H,.45); xs=min(max(xs,xm+.05),-.9); a0=max(a0,.15); dx,dy=x-E[0],y-E[1]; h=np.hypot(dx,dy); dx,dy=dx/h,dy/h; up=E[2]/h; Y=1.06
    ex=np.clip(x,xs,1.4)-x; ey=-y; s0=9*np.ones_like(x); s1=-s0
    for cx,cy in((xs,Y),(xm,ym),(1.7,Y),(2.2,.7)):
        for g in(1,-1): t=dia(ex,ey,cx-x,cy*g-y); s0=np.minimum(s0,t); s1=np.maximum(s1,t)
    r=dia(ex,ey,dx,dy); ay=np.abs(y); n1=np.array([-(Y-ym),xs-xm]); n1/=np.hypot(*n1); c1=n1@[xs,Y]
    sd=np.maximum.reduce([ay-Y,xm-x,x-2.2,n1[0]*x+n1[1]*ay-c1,.584*x+.811*ay-1.853]); cov=ss(-a0,a0,s1-r)*ss(-a0,a0,r-s0); w=ss(0,abs(f)+1e-3,sd)
    return (1-w+w*cov)*ss(-b0,b0,H/(np.maximum(sd,0)+.02)-up)
s=(m<.001)&good; w=1/np.maximum(np.stack([r[s][:,i] for i in range(3)],1),.02)**.6   # display error weight, near a power curve
def sol(p,full=False):
    M=mirror(x,y,E,p); e=0;P=[]; ex=1.143; B=np.c_[a[s]**ex,1-M[s],np.ones(s.sum())]
    for i in range(3):
        q,_=nnls(B*w[:,i:i+1],r[s][:,i]*w[:,i]); P.append(q); e+=(((B@q-r[s][:,i])*w[:,i])**2).mean()
    return (e**.5,np.array(P),M) if full else e**.5
b=None
for st in([.4,.25,.23,-1.43,-1.93,.935,.05],[.25,.25,.23,-1.25,-1.6,1.0,.05]):
    q=minimize(sol,st,method='Nelder-Mead',options=dict(maxiter=300,xatol=1e-3,fatol=1e-5)); print(q.x.round(3),q.fun); b=q if b is None or q.fun<b.fun else b
e,P,M=sol(b.x,True); print(P.round(4)); np.save('/tmp/shadow/p5.npy',b.x)
pred=fwd(lv*np.stack([(a**1.143)@q[:4]+(1-M)*q[4]+q[5] for q in P],1)); d=(pred-c)[s]; print('8bit err',d.mean(0).round(2),np.abs(d).mean(0).round(2),np.percentile(np.abs(d),[50,95,99]).round(1))
import cv2
im=np.zeros((260,360,3)); nn=np.zeros((260,360,1)); xy=R[s][:,11:13].astype(int); np.add.at(im,(xy[:,1],xy[:,0]),d); np.add.at(nn,(xy[:,1],xy[:,0]),1); im=im/np.maximum(nn,1); cv2.imwrite('/tmp/shadow/res.png',cv2.resize(np.clip(128+im*10,0,255).astype(np.uint8)[::-1,:200],None,fx=4,fy=4,interpolation=0))
k=(m>.999)&good; S=1-P[:,:4].sum(1)-P[:,4]-P[:,5]; print('sun share',S); D=np.stack([(1-(a**1.143)@(q[:4]/q[:4].sum()))*q[:4].sum()+M*q[4] for q in P],1)
AO=a.mean(1)
for lo in(.3,.4,.5,.6,.7,.8,.9): q=k&(AO>=lo)&(AO<lo+.1)&near; print('lit',lo,q.sum(),((1-r[q])/D[q]).mean(0).round(3) if q.sum() else '', r[q].mean(0).round(3) if q.sum() else '')
