from weed import *
C={}
def L_(n):
    if n not in C: a,w,z=load(n); C[n]=(a,w,z['q'],z['k'])
    return C[n]
def drop(keep):
    for n in list(C):
        if n not in keep: del C[n]
name=lambda s:'v%d'%round((s+5400)*100)
def nameof(s): return min(N,key=lambda n:abs(S[n]-s))
def roadpix(n,w,al0,al1,le0=-3.55,le1=2):
    sel=(w>1/140.)&(gy>-.12); al,le,h=road(world(n,w,sel),K0-8,K0+12); m=(al>al0)&(al<al1)&(le>le0)&(le<le1)&(abs(h)<.06); i=np.flatnonzero(sel.ravel())[m]; return i,al[m],le[m]
def back(al,le):
    """a place on the road in the world"""
    k=np.clip(np.searchsorted(SS,al)-1,0,len(SS)-2); t=(al-SS[k])/(SS[k+1]-SS[k]); p=P[k]+(P[k+1]-P[k])*t[:,None]; g=G[k]*(1-t)[:,None]+G[k+1]*t[:,None]; g/=np.linalg.norm(g,axis=1)[:,None]; q=p.copy(); q[:,0]-=g[:,1]*le; q[:,1]+=g[:,0]*le; q[:,2]-=1.9; return q
def samp(a,x,y):
    n=len(x); r=(n+4095)//4096; X=np.zeros(r*4096,np.float32); Y=X.copy(); X[:n]=x; Y[:n]=y; return cv2.remap(a,X.reshape(r,4096),Y.reshape(r,4096),cv2.INTER_LINEAR,borderMode=cv2.BORDER_REPLICATE).reshape(-1,3)[:n]
def other(n,al,le,D):
    """the same road D metres on, out of the view that stands that much further on: colour"""
    d=nameof(S[n]+D); a,w,q,k=L_(d); x,y,wi=project(d,back(al+S[d]-S[n],le)); c=samp(a,x,y); return c
A0,A1,L0,L1=448.,459.,-3.55,1.2; R=.01
def shadowmap():
    f='/tmp/shadow/weed/shadow.npy'
    if os.path.exists(f): return np.load(f)
    su=np.zeros((int((A1-A0)/R),int((L1-L0)/R)),np.float32); no=su.copy()
    for s in (444,447,450):
        n=nameof(s); a,w,q,k=L_(n); i,al,le=roadpix(n,w,A0,A1,L0,L1); c=a.reshape(-1,3)[i].astype(np.float32).sum(1); o=other(n,al,le,15.).astype(np.float32).sum(1); r=c/np.maximum(o,1); j=((al-A0)/R).astype(int); u=((le-L0)/R).astype(int); np.add.at(su,(j,u),r); np.add.at(no,(j,u),1)
    m=np.where(no>0,su/np.maximum(no,1),1); m=cv2.medianBlur(m.astype(np.float32),5); np.save(f,m); return m
def shadowmask():
    m=shadowmap(); b=cv2.GaussianBlur(np.where(m>.85,m,1),(0,0),25); d=(m/b<.9).astype(np.uint8); nc,l,st,c=cv2.connectedComponentsWithStats(d,connectivity=8); keep=np.zeros_like(d)
    for i in range(1,nc):
        if st[i,4]>=12: keep[l==i]=1
    keep=cv2.dilate(keep,cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(9,9))); keep[int((450.5-A0)/R):,int((-2.0-L0)/R):int((-1.55-L0)/R)]=1; return keep
def onroad(n,out,oq,ok_,m,box,todo):
    """plant before the road: the road itself, from further on"""
    x0,y0,x1,y1=box; yy,xx=np.where(todo); yy=yy+y0; xx=xx+x0; d=np.stack([gx[yy,xx],gy[yy,xx],np.ones(len(yy))],-1)@AX[n]; dn=d[:,2]<-.01; yy,xx,d=yy[dn],xx[dn],d[dn]; t=1.9/-d[:,2]; al=np.zeros(len(t)); le=al.copy()
    for _ in range(5):
        p=PO[n]+d*np.minimum(t,150)[:,None]; al,le,h=road(p,K0-20,K0+25); t=np.clip(t+h/-d[:,2],1,150)
    g=(le>-3.5)&(le<2)&(t<140); yy,xx,al,le,t=yy[g],xx[g],al[g],le[g],t[g]
    if not len(t): return
    # the shadow lies here too, and the plant itself in the pictures close by: from where neither is
    D=max(15.,461-al.min()); D=min(D,30.)
    c=other(n,al,le,D); out[yy,xx]=c; oq[yy,xx]=np.clip(1-np.log(np.maximum(1/t,2e-5)/2)/LY.LN*65534,1,65535).astype(np.uint16); ok_[yy,xx]=0; todo[yy-y0,xx-x0]=False
def repair(n,donors,smask):
    s=S[n]; a,w,q,k=L_(n); out=a.astype(np.float32).copy(); oq=q.copy(); ok_=k.copy(); info=[n]
    # the road under the shadow
    i,al,le=roadpix(n,w,A0,A1-.05,L0+.02,L1-.05); u=smask[((al-A0)/R).astype(int),((le-L0)/R).astype(int)]>0; big=np.zeros(H*W,np.uint8); big[i[u]]=1; big=big.reshape(H,W)
    if big.any():
        on=np.zeros(H*W,np.uint8); on[i]=1; soft=cv2.blur(cv2.dilate(big,np.ones((3,3),np.uint8)).astype(np.float32),(3,3)).ravel(); soft*=on; t=soft[i]>0; D=459-s if 459-s>=9 else 9.; D=max(D,15.) if s<447 else 15.; c=other(n,al[t],le[t],D).astype(np.float32); f=soft[i][t][:,None]; o=out.reshape(-1,3); o[i[t]]=o[i[t]]*(1-f)+c*f; info.append(('shadow',int(big.sum())))
    # the plant
    m=plant(n,w,5)
    if m.any():
        ys,xs=np.where(m); box=(max(0,xs.min()-4),max(0,ys.min()-4),min(W,xs.max()+5),min(H,ys.max()+5)); x0,y0,x1,y1=box; todo=m[y0:y1,x0:x1]>0; tot=int(todo.sum()); onroad(n,out,oq,ok_,m,box,todo); sub=out[y0:y1,x0:x1]; sq=oq[y0:y1,x0:x1]; sk=ok_[y0:y1,x0:x1]
        for d in donors:
            if not todo.any() or d==n: continue
            da,dw,dq,dk=L_(d); dpic=FIX.get(d,da); bad=plant(d,dw,7) if S[d]<462 else np.zeros((H,W),np.uint8); zb,cb=splat(n,d,dpic,dw,None,bad,box); g=todo&(cb>=0); sub[g]=dpic.reshape(-1,3)[cb[g]]; sq[g]=np.clip(1-np.log(np.maximum(zb[g],2e-5)/2)/LY.LN*65534,1,65535).astype(np.uint16); sk[g]=dk.ravel()[cb[g]]; sky=g&(zb<=1e-4); sq[sky]=0; todo&=~g
        left=int(todo.sum())
        if left:
            t8=todo.astype(np.uint8); sub[:]=np.where(t8[...,None]>0,cv2.inpaint(np.clip(sub,0,255).astype(np.uint8),t8,4,cv2.INPAINT_TELEA),sub); e=sq.copy(); e[todo]=0
            for _ in range(200):          # the depth behind: the farther neighbour (a larger number is farther)
                if not todo.any(): break
                g=cv2.dilate(e,np.ones((3,3),np.uint8)); b=todo&(g>0); e[b]=g[b]; todo&=~b
            sq[:]=e
        info.append(('plant',tot,'made up',left))
    return np.clip(out+.5,0,255).astype(np.uint8),oq,ok_,info
FIX={}
