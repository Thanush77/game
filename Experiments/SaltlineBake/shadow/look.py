import sys; sys.path.insert(0,'/tmp/shadow'); from phone import *
out='/home/claude/w/shadow-out/'
s=168.4; k=max(0,min(len(ss)-2,int(np.searchsorted(ss,s,'right'))-1)); v=V.v[k]; R=np.array(v['right']); cam=dict(pos=np.array(v['pos'])-R*2.9+np.array(v['forward'])*.4,right=R,upv=np.array(v['upv']),forward=np.array(v['forward']))
K=(slice(760,1320),slice(900,2400)); a=frame(s,side=3.2,cam=cam,old=True); b=frame(s,side=3.2,cam=cam); cv2.imwrite(out+'palm-before.jpg',a[K],[1,93]); cv2.imwrite(out+'palm-after.jpg',b[K],[1,93])
K=(slice(700,1320),slice(1000,2700)); s2=165.; a=frame(s2,old=True); b=frame(s2); cv2.imwrite(out+'straight-before.jpg',a[K],[1,93]); cv2.imwrite(out+'straight-after.jpg',b[K],[1,93]); c=cv2.imread('/tmp/v/c556500.png'); cv2.imwrite(out+'straight-cloud.jpg',c[180:798,100:1800],[1,93])
c=[frame(159.8,dyaw=dy,r=r,p=p) for dy,r,p in((.35,.05,0),(-.35,-.05,0),(0,0,.04),(0,0,-.04))]
cv2.imwrite(out+'turn-lean.jpg',np.vstack([np.hstack([x[640:1320,800:2300] for x in c[:2]]),np.hstack([x[640:1320,800:2300] for x in c[2:]])]),[1,90])
