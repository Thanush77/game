import numpy as np
SL=.18**(1/.8-1)*0+0.18**(.25); EV=2**.1     # slope = .18^(1/.8 - 1) = .18^.25
def dec(c): c=np.asarray(c,float)/255; return np.where(c<=.04045,c/12.92,((c+.055)/1.055)**2.4)
def enc(l): l=np.clip(l,0,1); return np.where(l<=.0031308,l*12.92,1.055*l**(1/2.4)-.055)*255
F0,ST,DS=.04,.76,.15
def inv(bgr):       # display -> scene
    c=dec(bgr); p=c.max(-1); d=1-ST; p0=np.where(p>ST,d*d/np.maximum(1-p,1e-3)-d+ST,p)
    # desaturation toward white undone
    g=np.where(p>ST,1-1/(DS*(p0-p)+1),0)[...,None]; c=np.where(p[...,None]>ST,(c-p[...,None]*g)/(1-g)*(p0/np.maximum(p,1e-6))[...,None],c)
    mn=np.maximum(c.min(-1),0); x=np.where(mn<.04,.4*np.sqrt(mn),mn+.04); c=c+(x-mn)[...,None]; return (np.maximum(c,0)/EV)**1.25/SL
def fwd(l):
    c=(np.maximum(l,0)*SL)**.8*EV; x=c.min(-1); o=np.where(x<.08,x-6.25*x*x,.04); c=c-o[...,None]; p=c.max(-1); d=1-ST; q=np.where(p>ST,1-d*d/(p+d-ST),p); s=c*(q/np.maximum(p,1e-9))[...,None]; g=np.where(p>ST,1-1/(DS*(p-q)+1),0)[...,None]; return enc(np.where((p>ST)[...,None],s*(1-g)+q[...,None]*g,c))
