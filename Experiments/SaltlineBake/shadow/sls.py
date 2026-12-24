"""shade.npz + the car in the shade and in the sun -> shade.sls: how much sun lies on the road (every 25 cm), how much of what the picture of the car shows is the sun's"""
import sys; sys.path.insert(0,'/tmp/shadow'); from tone import *; import cv2,json,struct
from scipy.ndimage import median_filter,gaussian_filter
z=np.load('/tmp/shadow/shade.npz'); A=z['A'][...,::-1]; W=z['W']; d=z['d']; LAT=z['LAT']      # rgb light
L=A[...,1]; med=np.median(np.where(W>0,L,np.nan)[40:],axis=0); med=np.nanmedian(np.where(W>0,L,np.nan)[40:],axis=0)
r=L/med; q=A[...,0]/np.maximum(A[...,2],1e-5)/1.098; ql=np.nanmedian(q[40:],axis=0); kq=np.clip((q-.60)/.33,0,1)**1.5; kb=np.clip((r/1.02-.1836)/.8164,0,1)
road=(LAT>-3.6)&(LAT<7.0); v=np.where(r>1.35,kq,np.minimum(1,np.where(kb>.93,1,.5*(kb+kq)))); paint=med>np.median(med)*1.35; v[:,paint]=kq[:,paint]
# off the asphalt there is no telling: what the nearest road says
i=np.where(road)[0]; v[:,:i[0]]=v[:,i[0]:i[0]+1]; v[:,i[-1]+1:]=v[:,i[-1]:i[-1]+1]; v=np.where(W>0,v,1); v=gaussian_filter(v,.6); v=np.where(v>.965,1,v)
# along the numbers of the views (index.json's s: three metres each), not the measured metres
J=json.load(open('/mnt/user-data/uploads/game/Reports/local/saltline-small/saltline047c416.stream/playback/index.json')); s=np.array([x['s'] for x in J['views']]); NS=int((s[-1]+12)/.25); sn=(np.arange(NS)+.5)*.25; dn=np.interp(sn,s,d); dn[sn>s[-1]]=d[-1]+(sn[sn>s[-1]]-s[-1]); k=dn/.25-.5; m=cv2.remap(v.astype(np.float32),np.tile(np.arange(len(LAT),dtype=np.float32),(NS,1)),np.tile(k.astype(np.float32)[:,None],(1,len(LAT))),1,borderMode=1)
m=np.clip((m-.08)/.70,0,1)
print('map',m.shape,'shaded share in the right lane',(m[:,(LAT>-1.2)&(LAT<1.2)]<.8).mean().round(4),'left lane',(m[:,(LAT>2.4)&(LAT<4.8)]<.8).mean().round(4))
def at(s_,l): return cv2.remap(m,((l-LAT[0])/.25).astype(np.float32),(s_/.25-.5).astype(np.float32),1,borderMode=1)
# the sun's share of the car's picture
D='/tmp/cardata/51405889627/'; G=lambda n:inv(cv2.GaussianBlur(cv2.imread(D+f'd{n}.png',-1)[...,:3].astype(np.float32),(0,0),2.5)); sh=G('625500'); li=(G('623700')+G('624600')+G('626400')+G('627300'))/4; R=(sh.sum(-1)/np.maximum(li.sum(-1),1e-3))
import data; data.VD='/tmp/shadow/v/'; P=data.place('625500'); a=P['a']; Pc=P['Pc']; import math
rel=math.radians(124)-P['yaw']; sx,sy=math.cos(rel)/math.tan(math.radians(47.9)),math.sin(rel)/math.tan(math.radians(47.9)); g=Pc[...,:2]-np.stack([sx,sy],-1)*Pc[...,2:]; ok=(a>250)&(P['dz']>0)
vis=at(855+6.0+g[...,0],g[...,1]); print('sun on the car there',np.percentile(vis[ok],[5,25,50,75,95]).round(2))
share=np.clip((.97-R)/np.maximum(1-vis,.4)*1.06,0,.95); share[~ok]=0; share=np.where(share<.12,0,share)
f=6; h,w=a.shape; w2,h2=w//f,h//f; ww=cv2.resize(ok.astype(np.float32),(w2,h2),interpolation=cv2.INTER_AREA); s2=cv2.resize(share.astype(np.float32),(w2,h2),interpolation=cv2.INTER_AREA)/np.maximum(ww,.05); s2=np.where(ww>.05,s2,0)
for _ in range(4): b=cv2.blur(s2*(ww>.05),(5,5))/np.maximum(cv2.blur((ww>.05).astype(np.float32),(5,5)),1e-3); s2=np.where(ww>.05,s2,b); ww=np.maximum(ww,(cv2.blur((ww>.05).astype(np.float32),(5,5))>0)*.06)
cv2.imwrite('x.png',np.vstack([cv2.resize((s2*255).astype(np.uint8),(1500,int(1500*h2/w2))),cv2.resize((m.T[::-1][:,3200:3700]*255).astype(np.uint8),(1500,160))]))
J2=J['car']['crop']; b=struct.pack('<4sIIIIffff',b'SLS1',m.shape[1],m.shape[0],w2,h2,.25,LAT[0],0,0)+np.round(m*255).astype(np.uint8).tobytes()+np.round(np.clip(s2,0,1)*255).astype(np.uint8).tobytes(); open('/tmp/shadow/shade.sls','wb').write(b); print(len(b),w2,h2,J2)
np.savez('/tmp/shadow/sls.npz',m=m,share=s2)
