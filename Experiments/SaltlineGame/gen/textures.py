"""Generate tileable PBR textures for SALTLINE. All procedural, all ours."""
import numpy as np, cv2
O='/Users/syedkhaja/game/Experiments/SaltlineGame/game/tex/'
rng=np.random.default_rng(7)
def tnoise(n, cells, seed):
    r=np.random.default_rng(seed); g=r.random((cells,cells)).astype(np.float32)
    g=np.tile(g,(3,3)); big=cv2.resize(g,(n*3,n*3),interpolation=cv2.INTER_CUBIC)
    return big[n:2*n,n:2*n]
def fbm(n, c0, seed, oct=6, gain=0.5):
    s=0; a=1; t=0
    for o in range(oct):
        c=c0*2**o
        if c>n: break
        s=s+a*tnoise(n,c,seed+o); t+=a; a*=gain
    return s/t
def norm(h, strength):
    gx=(np.roll(h,-1,1)-np.roll(h,1,1))*strength; gy=(np.roll(h,-1,0)-np.roll(h,1,0))*strength
    n=np.dstack([-gx,-gy,np.ones_like(h)]); n/=np.linalg.norm(n,axis=2,keepdims=True)
    return ((n*0.5+0.5)*255)[:,:,::-1]  # BGR -> stores RGB
def save(name,img,q=88): cv2.imwrite(O+name,np.clip(img,0,255).astype(np.uint8),[cv2.IMWRITE_JPEG_QUALITY,q])
def rgb(*c): return np.array(c[::-1],np.float32)  # to BGR
N=1024
# ---- asphalt: aggregate stones + binder + wear
f=fbm(N,4,1,7); fine=tnoise(N,512,3); stones=(tnoise(N,300,4)>0.62).astype(np.float32)*tnoise(N,700,5)
stones=cv2.GaussianBlur(stones,(0,0),0.7)
h=0.35*f+0.35*fine+0.6*stones
v=0.22+0.10*(f-0.5)+0.12*(fine-0.5)+0.20*stones*(tnoise(N,200,6))
patch=(fbm(N,3,9,4)>0.62).astype(np.float32); patch=cv2.GaussianBlur(patch,(0,0),6)
v=v*(1-0.12*patch)
col=np.dstack([v*0.95,v*0.98,v*1.03])*255; col=col*(0.95+0.1*fbm(N,8,11,3))[...,None]
save('asphalt_c.jpg',col[:,:,::-1]); save('asphalt_n.jpg',norm(h,3.0))
rough=(0.80-0.25*stones+0.08*(fine-0.5)-0.05*patch)*255; save('asphalt_r.jpg',np.dstack([rough]*3))
# ---- grass ground (coastal grass, dry patches)
g=fbm(N,6,20,7); bl=tnoise(N,600,21); bl2=tnoise(N,380,22)
dry=np.clip((fbm(N,3,23,4)-0.45)*3,0,1)
green=rgb(62,82,34); yel=rgb(132,118,62); dark=rgb(30,40,18)
c=green*(1-dry[...,None])+yel*dry[...,None]
c=c*(0.65+0.6*g[...,None])*(0.75+0.5*bl[...,None]); c=c*(1-0.35*(bl2[...,None]<0.25))
save('grass_c.jpg',c); save('grass_n.jpg',norm(0.5*bl+0.5*bl2+g,4.0))
# ---- rock (layered sea-cliff stone)
y=np.linspace(0,1,N,endpoint=False)[:,None]
strata=np.sin((y*14+fbm(N,4,30,5)*1.5)*2*np.pi)*0.5+0.5
cr=np.abs(fbm(N,8,31,5)-0.5); cracks=np.clip(1-cr*14,0,1)
r=fbm(N,4,32,7)
h=0.5*r+0.35*strata-0.4*cracks
base=rgb(128,118,104); warm=rgb(150,128,100); c=base*(1-strata[...,None]*0.4)+warm*strata[...,None]*0.4
c=c*(0.55+0.7*r[...,None])*(1-0.6*cracks[...,None])
lich=np.clip((fbm(N,10,33,4)-0.6)*5,0,1)[...,None]; c=c*(1-lich)+lich*rgb(150,150,110)
save('rock_c.jpg',c); save('rock_n.jpg',norm(h,6.0))
# ---- sand / gravel
s=fbm(N,16,40,6); gr=tnoise(N,500,41)
c=rgb(176,160,128)*(0.8+0.35*s[...,None])*(0.85+0.3*gr[...,None])
save('sand_c.jpg',c); save('sand_n.jpg',norm(s*0.5+gr,2.5))
# ---- forest floor (needles + soil)
f=fbm(N,8,50,7); nd=np.zeros((N,N),np.float32)
for _ in range(9000):
    x,yv=rng.uniform(0,N,2); a=rng.uniform(0,np.pi); L=rng.uniform(8,22)
    cv2.line(nd,(int(x),int(yv)),(int(x+L*np.cos(a)),int(yv+L*np.sin(a))),rng.uniform(0.5,1),1,cv2.LINE_AA)
c=rgb(70,52,34)*(0.6+0.6*f[...,None]); c=c*(1-nd[...,None]*0.5)+nd[...,None]*rgb(120,82,46)*0.6
save('forest_c.jpg',c); save('forest_n.jpg',norm(f+nd*0.5,3.0))
# ---- bark
b=fbm(512,4,60,6); st=cv2.resize(tnoise(512,24,61)[:, :],(512,512)); st=cv2.resize(fbm(512,4,62,5)[:,:64],(512,512))
fur=np.abs(np.sin(np.linspace(0,1,512)[None,:]*24*np.pi+b*6))
h=0.5*b+0.5*fur; c=rgb(78,60,46)*(0.5+0.7*h[...,None])
save('bark_c.jpg',c); save('bark_n.jpg',norm(h,5.0))
# ---- pine branch card (RGBA png): needles fanning off twig
W,H=512,512; col=np.zeros((H,W,3),np.float32); al=np.zeros((H,W),np.float32)
for b in range(5):
    y0=60+b*95; cv2.line(col,(6,y0),(W-10,y0-20),(40,52,64),4,cv2.LINE_AA); cv2.line(al,(6,y0),(W-10,y0-20),1,4,cv2.LINE_AA)
    for _ in range(1100):
        x=rng.uniform(10,W-14); yy=y0-20*x/W; side=rng.choice([-1,1]); tp=1-x/W*0.5
        L=rng.uniform(18,46)*tp; a=np.radians(rng.uniform(30,75)); dx=L*np.cos(a); dy=side*L*np.sin(a)
        gcol=np.array([30,78,48])*rng.uniform(0.55,1.35)
        cv2.line(col,(int(x),int(yy)),(int(x+dx),int(yy+dy)),gcol.tolist(),2,cv2.LINE_AA); cv2.line(al,(int(x),int(yy)),(int(x+dx),int(yy+dy)),1,2,cv2.LINE_AA)
rgba=np.dstack([col,al*255]); cv2.imwrite(O+'needles.png',np.clip(rgba,0,255).astype(np.uint8))
# ---- facade (plaster + windows), 4 floors x 4 bays per tile
W,H=512,512; p=fbm(512,8,70,6); c=np.dstack([p]*3)*30+np.array([200,205,212],np.float32)[::-1][None,None]*0+rgb(214,204,186)
c=c*(0.85+0.25*p[...,None])
for fl in range(4):
    for bay in range(4):
        x0=bay*128+34; y0=fl*128+30
        cv2.rectangle(c,(x0-6,y0-6),(x0+66,y0+80),rgb(170,160,145).tolist(),-1)
        lit=rng.random()<0.25
        cv2.rectangle(c,(x0,y0),(x0+60,y0+74),(rgb(240,190,110) if lit else rgb(40,52,62)).tolist(),-1)
        cv2.line(c,(x0+30,y0),(x0+30,y0+74),rgb(200,195,185).tolist(),3); cv2.line(c,(x0,y0+30),(x0+60,y0+30),rgb(200,195,185).tolist(),3)
save('facade_c.jpg',c)
print('ok')

