import sys; sys.path.insert(0,'/tmp/shadow'); from cpu import *
for yaw in np.arange(0,6.28,.5):
    a=SUN[0]-yaw; L=np.array([math.cos(a)*math.cos(SUN[1]),math.sin(a)*math.cos(SUN[1]),math.sin(SUN[1])]); c=cells(L); o,t=lay(np.ones((2,2,3))*.4,np.zeros((2,2,2)),yaw,(-6,0,1.9)); x0,y0,w,h=rect_for(L)
    ys,xs=np.nonzero(t[...,0]>0); X=x0+(xs+.5)/896*w; Y=y0+(ys+.5)/576*h; n=((Y+3.36)/.14).astype(int)*64+((X+4.6)/.14).astype(int); print(round(yaw,1),len(c),'shadow outside the cells',(~np.isin(n,c)).sum(),'at the rim',int((t[0,:,0]>0).any()|(t[-1,:,0]>0).any()|(t[:,0,0]>0).any()|(t[:,-1,0]>0).any()))
