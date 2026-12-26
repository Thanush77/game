"""SALTLINE: where the one clean sky is known (sky_pano.py), the layer behind of the pictures round the car says nothing more about it: its far pieces over the horizon are struck out (mark 3) in tags-9.bin (26 December, 21:15, on the Mac).   python3 sky_strike.py STREAM PANO.png"""
import json,numpy as np,sys,cv2
S=sys.argv[1]+'/'; R=json.load(open(S+'playback-ring/index.json'))['views']; T=json.load(open(S+'playback-car/tags-9.json')); QT=np.dtype([('x','<u2'),('y','<u2'),('s','<u2'),('flag','<u2'),('w0','<f4'),('wx','<f4'),('wy','<f4')])
P=cv2.imread(sys.argv[2],-1)[...,3]; H,W=P.shape; known=cv2.erode((P>=5*19).astype(np.uint8),np.ones((5,5),np.uint8)); m=np.fromfile(S+'playback-car/tags-9.bin',np.uint8); new=before=far0=0
for v in R:
    nm=v['name']; f=v['front']; n=v['back']
    if nm not in T or T[nm][1]!=f+n or n==0: continue
    q=np.fromfile(S+'playback-ring/%s.q'%nm,QT)[f:f+n]; w,h=v['size']; F,Rr,U=[np.array(v[z]) for z in('forward','right','up')]; ok=q['w0']<1/60; far0+=int(ok.sum())
    for ax,ay in((.5,.5),(0,0),(1,0),(0,1),(1,1)):
        X=((q['x']+ax*q['s'])/w*2-1)*v['tan'][0]; Y=(1-(q['y']+ay*q['s'])/h*2)*v['tan'][1]; d=F+X[:,None]*Rr+Y[:,None]*U; el=np.degrees(np.arctan2(d[:,2],np.hypot(d[:,0],d[:,1]))); az=np.degrees(np.arctan2(d[:,1],d[:,0]))%360
        r=((41-el)/42*H).astype(int); ok&=(r>=0)&(r<H)&(el>.15); ok&=known[np.clip(r,0,H-1),(az/360*W).astype(int)%W]>0
    # over the sea's horizon and just under it nothing guessed stays either (the live sea is there: grey blocks stood along the horizon); and what was guessed near by, pale and even, before the sky (grey plates beside the tank)
    X=((q['x']+.5*q['s'])/w*2-1)*v['tan'][0]; Y=(1-(q['y']+.5*q['s'])/h*2)*v['tan'][1]; d=F+X[:,None]*Rr+Y[:,None]*U; el=np.degrees(np.arctan2(d[:,2],np.hypot(d[:,0],d[:,1]))); aw=np.arctan2(d[:,1],d[:,0]); rel=np.degrees(aw-v['yaw'])%360; sea=(rel>8)&(rel<172)
    r1=((41-(el+.6))/42*H).astype(int); over=known[np.clip(r1,0,H-1),(np.degrees(aw)%360/360*W).astype(int)%W]>0
    ok|=sea&(q['w0']<1/60)&(el>-1.2)&over; ok|=sea&(q['w0']<1/40)&(el>-6)&(el<=-1.2);          # (tiles of five degrees that hang over the horizon; and what was guessed on the beach far off: dark scraps behind the rail)
    ok|=sea&(q['w0']>=1/60)&(el>.3)&over&(q['s']>=16)
    s=m[T[nm][0]+f:T[nm][0]+f+n]; before+=int((s==3).sum()); new+=int((ok&(s!=3)).sum()); s[ok]=3
print('far pieces behind',far0,'struck before',before,'now also',new); m.tofile(S+'playback-car/tags-9.bin')
if len(sys.argv)>3: sys.exit()
a=cv2.imread(sys.argv[2],-1); k=cv2.blur(cv2.erode(np.clip((a[...,3].astype(np.float32)/19-3)/4,0,1),np.ones((3,3),np.uint8)),(5,5))
# (what is not known takes the colour of what stands next to it: no dark rim where the two meet)
c=a[...,:3].astype(np.float32)*(k>.5)[...,None]; o=(k>.5).astype(np.float32); C,O=c.copy(),o.copy()
for r in(9,33,129): b=cv2.blur(c,(r,r)); bo=cv2.blur(o,(r,r)); g=(O<.5)&(bo>1e-3); C[g]=(b/np.maximum(bo,1e-6)[...,None])[g]; O[g]=1
out=np.dstack([C[...,2],C[...,1],C[...,0],k*255]).clip(0,255).round().astype(np.uint8)
open(S+'playback-car/sky.bin','wb').write(b'SKY1'+np.array([W,H],'<u4').tobytes()+out.tobytes()); cv2.imwrite(sys.argv[2][:-4]+'-final.png',cv2.cvtColor(out,cv2.COLOR_RGBA2BGRA))
