import sys; sys.path.insert(0,'/tmp/shadow'); from cpu import *; from scipy.optimize import least_squares; from truth import *
im=cv2.imread('/home/claude/w/shadow/Experiments/SaltlineBake/area-results/look-106/view-2.jpg'); H,W=im.shape[:2]
P3=np.array([(-1.2481,-1.06,.362),(1.3995,-1.06,.362),(-1.2481,-1.04,0),(1.3995,-1.04,0),(-1.921,-.861,1.2355),(2.245,-.87,.075)]); P2=np.array([(657.7,546.8),(1331.3,575.3),(660,631.5),(1336,674),(510,326),(1538,633)])
def proj(q,p):
    E=q[:3]; ya,pi_,ro,f=q[3:]; F=np.array([math.cos(ya)*math.cos(pi_),math.sin(ya)*math.cos(pi_),math.sin(pi_)]); R=np.array([F[1],-F[0],0]); R/=np.linalg.norm(R); U=np.cross(R,F); R,U=R*math.cos(ro)+U*math.sin(ro),U*math.cos(ro)-R*math.sin(ro); d=p-E; z=d@F; return np.c_[W/2+f*(d@R)/z,H/2-f*(d@U)/z],(E,F,R,U,f)
q=least_squares(lambda q:(proj(q,P3)[0]-P2).ravel(),[-.5,-6,1.8,1.6,-.15,0,1300],x_scale=[1,1,1,.1,.1,.1,300]).x; print(q.round(3)); print((proj(q,P3)[0]-P2).round(1))
E,F,R,U,f=proj(q,P3)[1]
X,Y=np.meshgrid((np.arange(W)+.5-W/2)/f,(H/2-np.arange(H)-.5)/f); d=F+X[...,None]*R+Y[...,None]*U; t=np.where(d[...,2]<-1e-3,-E[2]/np.minimum(d[...,2],-1e-3),1e3); xy=E[:2]+d[...,:2]*t[...,None]; xy[t>40]=99
j=json.load(open('/mnt/user-data/uploads/game/Reports/local/saltline-small/saltline047c416.stream/playback/index.json')); C=j['car']['views']; c=min(C,key=lambda c:abs(c['s']-660)); yaw=c['yaw']; print('yaw',yaw,c['s'])
# a road in the sun everywhere, the grain taken from the lit part
rng=np.random.default_rng(0); road=np.zeros((H,W,3))+np.array([118,117,113])/255.; o,_=lay(road,xy,yaw,E); o=(o[...,::-1]*255).astype(np.uint8)
cv2.imwrite('/home/claude/w/shadow-out/side-cloud-over-ours.jpg',np.vstack([im[430:740,60:1700],o[430:740,60:1700]]),[1,92])
from tone import *
print('road lit truth',cv2.blur(im,(31,31))[600+20,260].tolist())
road=np.zeros((H,W,3)); lit=im[610:660,180:300].reshape(-1,3).astype(float); lm=inv(lit).mean(0); print('lit mean',fwd(lm).round()); road[:]=(fwd(lm)[::-1]/255)
o,_=lay(road,xy,yaw,E); o=o[...,::-1]*255
Lt=cv2.blur(inv(im.astype(float)),(9,9)); Lo=inv(o); 
for nm,(x,y) in dict(wing=(330,600),behind=(470,625),behind2=(520,580),flank1=(700,650),flank2=(900,655),flank3=(1000,665),flank4=(1100,668),flank5=(1250,690),near2=(850,628),near4=(1100,645)).items():
    print(nm,'at',xy[y,x].round(2),'truth ratio',(Lt[y,x]/lm).round(3),'ours',(Lo[y,x]/lm).round(3),'8bit',fwd(Lt[y,x]).round(),o[y,x].round())
