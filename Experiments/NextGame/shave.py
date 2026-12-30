# Shaves the man in his own skin picture, and gives him the scar in the brow and on the arms. shave.py IN.png OUT.jpg
import cv2,numpy as np,sys
a=cv2.imread(sys.argv[1])[:,:,:3]; K=4; a=cv2.resize(a,None,fx=K,fy=K,interpolation=cv2.INTER_CUBIC).astype(np.float32); H,W=a.shape[:2]; s=W/1000.; rg=np.random.default_rng(5)
isl=cv2.erode((a.sum(2)>36).astype(np.uint8),np.ones((9,9)))>0
def poly(p): m=np.zeros((H,W),np.uint8); cv2.fillPoly(m,[(np.array(p)*s).astype(np.int32)],255); return m
# the beard, without the lips and the nose
beard=poly([(192,20),(190,150),(206,164),(226,158),(248,140),(268,124),(288,134),(300,135),(312,134.5),(327,133.5),(341,134.5),(352,135),(366,134),(384,124),(404,140),(426,158),(446,164),(462,150),(460,20)])
lips=poly([(291,106),(302,102),(314,100.2),(326,100.6),(338,100.2),(350,102),(361,106),(354,111.5),(340,116),(326,115.5),(312,116),(298,111.5)])
m=((beard>0)&(lips==0)).astype(np.uint8); m=cv2.dilate(m,np.ones((3,3)))
known=isl&(m==0)&(cv2.dilate(lips,np.ones((int(4*s),int(4*s))))==0)|((lips>0)&False)
# spread the skin round it into it: coarse to fine
sm=8; w,h=W//sm,H//sm; kn=cv2.resize(known.astype(np.float32),(w,h),interpolation=cv2.INTER_AREA); b=cv2.resize(a*known[...,None],(w,h),interpolation=cv2.INTER_AREA)
face=np.zeros((h,w),bool); face[int(10*s/sm):int(215*s/sm),int(120*s/sm):int(530*s/sm)]=True; kn=kn*face; hair=(b[...,2]/np.maximum(kn,1e-3)<186)&(kn>0); kn[hair]=0; b=b*(kn>0)[...,None]
b=b/np.maximum(kn,1e-3)[...,None]*(kn>.6)[...,None]; K1=(kn>.6); f=b.copy()
lv=[(b*K1[...,None],K1.astype(np.float32))]
while min(lv[-1][0].shape[:2])>2: x,k=lv[-1]; k2=cv2.pyrDown(k); lv.append((cv2.pyrDown(x),k2))
x,k=lv[-1]; f=x/np.maximum(k,1e-4)[...,None]
for x,k in lv[-2::-1]: up=cv2.resize(f,(x.shape[1],x.shape[0]),interpolation=cv2.INTER_CUBIC); q=np.clip(k*1.2,0,1)[...,None]; f=x/np.maximum(k,1e-4)[...,None]*q+up*(1-q)
for _ in range(900): g=cv2.GaussianBlur(f,(0,0),2.2); f=np.where(K1[...,None],b,g)
f=cv2.resize(f,(W,H),interpolation=cv2.INTER_CUBIC)
n=lambda q:cv2.GaussianBlur(rg.standard_normal((H,W)).astype(np.float32),(0,0),q)*q*2
tone=1+.035*n(26)+.022*n(9)+.018*n(1.6); yy,xx=np.mgrid[0:H,0:W]/s; shade=1-.09*np.exp(-(((xx-326)/60)**2+((yy-84)/7)**2))-.05*np.exp(-(((xx-326)/16)**2+((yy-126)/6)**2)); f=f*(tone*shade)[...,None]
st=np.clip(cv2.GaussianBlur((beard>0).astype(np.float32),(0,0),14*K/2)*1.2-.2,0,1)*(.085+.05*n(1.1)); f=f*(1-st[...,None]*np.array([.55,.8,1.0]))     # a day's shadow, hardly seen
mm=cv2.GaussianBlur(m.astype(np.float32),(0,0),3.6*K)[...,None]; mm=np.clip(mm*1.25,0,1)*np.where(lips[...,None]>0,0,1); lip=cv2.GaussianBlur((lips>0).astype(np.float32),(0,0),1.3*K)[...,None]; o=a*(1-mm)+f*mm; yy2=np.mgrid[0:H,0:W][0]/s; det=(a.mean(2,keepdims=True)/(cv2.GaussianBlur(a.mean(2),(0,0),5*K)[...,None]+1))**.5; lc=np.array([104,108,178],np.float32)*(1+.10*np.clip((yy2-107)/6,-1,1))[...,None]*det; lc=lc*(1-.5*np.exp(-((yy2-106.6)/.9)**2))[...,None]; o=o*(1-lip*.92)+lc*lip*.92
dark=np.clip((150-o[...,2:3])/60,0,1)*np.clip(mm*1.3,0,1)*(1-lip); o=o*(1-dark)+f*dark
# pores over all the skin
hp=n(1.0)*2.2+n(2.4)*1.6; o=o+(hp*isl)[...,None]*np.array([.8,.9,1.0])
def scar(p,wid,k=.6,col=(150,165,222)):
    l=np.zeros((H,W),np.uint8); cv2.polylines(l,[(np.array(p)*s).astype(np.int32)],False,255,max(1,int(wid*s)),cv2.LINE_AA); l=cv2.GaussianBlur(l.astype(np.float32)/255,(0,0),.35*s)*(.8+.2*n(4)); return l[...,None]*k,np.array(col,np.float32)
S=[([(276,181),(279,196),(284,214)],1.7,.75)]      # through one brow
for p in([(40,800),(70,838),(92,862)],[(120,790),(128,850),(150,905)],[(60,880),(100,905)],[(660,560),(700,600),(722,640)],[(735,520),(742,570),(775,610)],[(690,640),(735,660)]): S.append((p,1.5,.62)); S.append(([(x+2.1,y+.4) for x,y in p],.7,-.25))
for p,wd,k in S:
    l,c=scar(p,wd,abs(k)); o=o*(1-l)+(c if k>0 else o*.7)*l
o[poly([(748,305),(880,305),(862,450),(750,450)])>0]=(60,85,130)      # under the trousers: plain
cv2.imwrite(sys.argv[2],np.clip(o,0,255).astype(np.uint8),[1,94]); cv2.imwrite('/tmp/sh.jpg',cv2.resize(o[int(10*s):int(280*s),int(180*s):int(470*s)],None,fx=.85,fy=.85))
