import sys; sys.path.insert(0,'/tmp/shadow/sim'); from drive import *; import cv2
s=Sim(956,440); row=[]
for a in sys.argv[2:]:
    m,sd=map(float,a.split(':')); k=min(range(len(V)),key=lambda i:abs(V[i]['s']-m)); c,_,_=camera(V[k]['s'],side=sd); A=s.frame(c,k-1,1.,prev=True)[...,:3]; B=s.frame(c,k,0.,prev=True)[...,:3]; d=np.abs(A.astype(int)-B).max(-1).clip(0,85)*3
    row.append(np.hstack([A,B,np.repeat(d[...,None],3,2).astype(np.uint8)]))
cv2.imwrite(sys.argv[1],np.vstack(row)[...,::-1])
