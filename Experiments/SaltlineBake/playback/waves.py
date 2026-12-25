"""The sea's waves as a tile: 512 x 512, repeats; an ocean's directional spectrum, its crests drawn together (chop). Channels: slope along x (the way the wind blows), slope along y, height, spare. waves.bin: rgba8, all levels."""
import numpy as np,cv2,sys
N=512; rng=np.random.default_rng(7); k=np.fft.fftfreq(N)*N; KX,KY=np.meshgrid(k,k); K=np.hypot(KX,KY); K[0,0]=1; th=np.arctan2(KY,KX)
# slopes evenly over the octaves from 4 to 90 waves to the tile, most of them within 50 degrees of the wind
spread=np.clip(np.cos(th),0,1)**2.2+0.06; band=1/(1+np.exp(-(K-4)*2))*np.exp(-(K/95.0)**2)
amp=band*spread/K**2.05; amp[0,0]=0
Z=(rng.normal(size=(N,N))+1j*rng.normal(size=(N,N)))*amp
def f(Q): return np.fft.ifft2(Q).real
h=f(Z); s=np.sqrt((f(1j*KX*Z)**2+f(1j*KY*Z)**2).mean()); Z/=s; h=f(Z)
dx=f(1j*KX/K*Z); dy=f(1j*KY/K*Z); lam=0.55*N/(2*np.pi)          # (pixels)
X,Y=np.meshgrid(np.arange(N,dtype=np.float32),np.arange(N,dtype=np.float32)); ux=np.zeros((N,N)); uy=np.zeros((N,N))
def at(im,x,y): return cv2.remap(np.pad(im,4,mode='wrap').astype(np.float32),(np.mod(x,N)+4).astype(np.float32),(np.mod(y,N)+4).astype(np.float32),cv2.INTER_CUBIC)
for _ in range(12): ux,uy=at(dx,X-ux,Y-uy)*lam*0.6,at(dy,X-ux,Y-uy)*lam*0.6
g=at(h,X-ux,Y-uy); g-=g.mean()
sx=(np.roll(g,-1,1)-np.roll(g,1,1))/2*N/(2*np.pi); sy=(np.roll(g,-1,0)-np.roll(g,1,0))/2*N/(2*np.pi); q=np.sqrt((sx**2+sy**2).mean()); sx/=q; sy/=q; g/=g.std(); print('slope spread x,y',sx.std(),sy.std(),'most',abs(sx).max(),'height skew',(g**3).mean())
lv=[]; a=np.stack([sx/4,sy/4,g/4,0*g],-1)
while True:
    lv.append(np.clip(np.round((np.clip(a,-1,1)*0.5+0.5)*255),0,255).astype(np.uint8)); 
    if a.shape[0]==1: break
    a=(a[::2,::2]+a[1::2,::2]+a[::2,1::2]+a[1::2,1::2])/4
open('waves.bin','wb').write(b''.join(x.tobytes() for x in lv)); print(sum(x.nbytes for x in lv)); cv2.imwrite('waves.png',lv[0][...,[2,1,0]]); cv2.imwrite('wv.jpg',lv[0][...,2])
