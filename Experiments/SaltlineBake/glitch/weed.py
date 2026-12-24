import sys; sys.path.insert(0,'/tmp/shadow/weed'); from base import *
D0=6.0  # the road under the shadow is taken from this far on
def plant(n,w,thick=3):
    s=S[n]; far=max(6,475-s); sel=(w>1/(far*1.3))&(gy>-.35); al,le,h=road(world(n,w,sel),K0-8,K0+12); m=(al>454)&(al<462)&(le<1.3)&(le>-3.45)&(h>np.where(le>-3.0,.12,.45))&(h<4.6); o=np.zeros((H,W),np.uint8); o[sel]=m; return cv2.dilate(o,np.ones((thick,thick),np.uint8))
def project(n,p):
    q=(p-PO[n])@AX[n].T; return q[...,0]/q[...,2]*F+W/2-.5,q[...,1]/q[...,2]*F+H/2-.5,1/q[...,2]
def splat(dst,src,a,w,z,bad,box):
    """the picture src seen from dst, inside box (x0,y0,x1,y1)"""
    x0,y0,x1,y1=box; sel=(bad==0)&(w>1e-4); x,y,wi=project(dst,world(src,w,sel)); ok=(wi>0)&(x>x0-1)&(x<x1)&(y>y0-1)&(y<y1); idx=np.flatnonzero(sel.ravel())[ok]; x,y,wi=x[ok],y[ok],wi[ok]; o=np.argsort(wi); idx,x,y,wi=idx[o],x[o],y[o],wi[o]; bw,bh=x1-x0,y1-y0; zb=np.zeros((bh,bw),np.float32); cb=np.full((bh,bw),-1,np.int64)
    for dx,dy in((0,0),(1,0),(0,1),(1,1)):
        i=np.floor(x).astype(int)+dx-x0; j=np.floor(y).astype(int)+dy-y0; g=(i>=0)&(j>=0)&(i<bw)&(j<bh); zt=np.zeros_like(zb); ct=np.full_like(cb,-1); zt[j[g],i[g]]=wi[g]; ct[j[g],i[g]]=idx[g]; b=zt>zb*1.01; zb[b]=zt[b]; cb[b]=ct[b]
    return zb,cb
