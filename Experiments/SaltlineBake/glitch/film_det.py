import cv2,numpy as np,json,sys,pickle
i=sys.argv[1]; D=sys.argv[2] if len(sys.argv)>2 else '/mnt/user-data/uploads/game/Reports/local/saltline-phone/20261224-111454'; cap=cv2.VideoCapture(f'{D}/film-{i}.mov'); J=json.load(open(f'{D}/film-{i}.json')); F=np.array(J['frames']); W=J['what']; dis=cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_FAST); dis.setFinestScale(1)
prev=None; R=[]; n=0; acc=None
while 1:
    ok,f=cap.read()
    if not ok: break
    g=cv2.cvtColor(f,cv2.COLOR_BGR2GRAY)
    if prev is not None:
        fl=dis.calc(g,pg,None); h,w=g.shape; y,x=np.mgrid[0:h,0:w].astype(np.float32); wp=cv2.remap(prev,x+fl[...,0],y+fl[...,1],1,borderMode=cv2.BORDER_REPLICATE); d=np.abs(f.astype(np.int16)-wp.astype(np.int16)).max(-1).astype(np.uint8); d=np.minimum(d,cv2.erode(d,np.ones((2,2),np.uint8))); m=d>40; ys,xs=np.nonzero(m); R.append((n,float(d.mean()),int(m.sum()),float(f[500:640,300:420].mean()),int(np.median(xs)) if len(xs) else 0,int(np.median(ys)) if len(ys) else 0)); s=cv2.resize(m.astype(np.float32),(96,44),interpolation=cv2.INTER_AREA); acc=s if acc is None else acc+s
    prev,pg=f,g; n+=1
R=np.array(R); pickle.dump((R,acc),open(f'det{i}.pkl','wb')); b=R[:,2]; md=np.median(b); print('film',i,'frames',n,'residual mean %.2f'%R[:,1].mean(),'pixels over 40: median %d'%md)
ix=lambda k:W.index(k)
for r in sorted(R,key=lambda r:-r[2])[:14]: k=int(r[0]); print('frame',k,'pix',int(r[2]),'at',int(r[4]),int(r[5]),'metres %.1f'%F[k][ix('metres')],'pair',int(F[k-1][ix('viewBehind')]),'->',int(F[k][ix('viewBehind')]),'mix %.2f->%.2f'%(F[k-1][ix('mix')],F[k][ix('mix')]),'carplace',int(F[k][ix('carPlaceBehind')]),'dt',F[k][1])
