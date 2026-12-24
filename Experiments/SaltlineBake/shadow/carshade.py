import sys; sys.path.insert(0,'/tmp/shadow'); from tone import *; import cv2,math,data
z=np.load('/tmp/shadow/sls.npz'); m,share=z['m'],z['share']; LAT0=-5.
def at(s_,l): return cv2.remap(m,((l-LAT0)/.25).astype(np.float32),(s_/.25-.5).astype(np.float32),1,borderMode=1)
data.VD='/tmp/shadow/v/'; Q=data.place('623700'); Pc=Q['Pc']; a=Q['a'].astype(float)[...,None]/255; d=cv2.imread('/tmp/shadow/v/d623700.png',-1)[...,:3].astype(np.float32); L=inv(d); h,w=d.shape[:2]; sh=cv2.resize(share.astype(np.float32),(w,h))[...,None]*np.array([.93,1,1.06])
rel=math.radians(124)-Q['yaw']; s1=np.array([math.cos(rel),math.sin(rel)])/math.tan(math.radians(47.9)); g=Pc[...,:2]-s1*Pc[...,2:]; g=np.where((Q['dz']>0)[...,None],g,0).astype(np.float32)
f=lambda v:(1-sh)*(1-.1*(1-v))+sh*v
v0=at(837+6+g[...,0],g[...,1])[...,None]
def car(s_,la): v=at(s_+6+g[...,0],la+g[...,1])[...,None]; return (fwd(L*f(v)/f(v0))*a+90*(1-a)).clip(0,255).astype(np.uint8)
if __name__=='__main__':
    c=cv2.imread('/tmp/shadow/v/c625500.png'); o=[car(855,0),c]+[car(s,3.4) for s in(850,852,854,856)]; o=[x[60:520,250:1300] for x in o]; cv2.imwrite('/tmp/shadow/x.jpg',np.vstack([np.hstack(o[i:i+2]) for i in(0,2,4)]))
