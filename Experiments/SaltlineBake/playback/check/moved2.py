from moved import *
def move2(A,B,fa,na,steps=7,extra=True,edge=0,agree=.12,reach=.33,refine=3,edgefar=False,ratio=2.5,lim=.03):
    H=fa.shape[0]; pa,Fa,Ra,Ua=ax(A,H); pb,Fb,Rb,Ub=ax(B,H); M=np.stack([Ra/(Ra@Ra),Ua/(Ua@Ua),Fa]); e=grid(H); k=M@Fb+(M@Rb)*e[...,:1]+(M@Ub)*e[...,1:]; t=M@(pb-pa); pr=lambda r:r[...,:2]/np.maximum(r[...,2:],.1); N=lambda r:smp(na,pr(r),cv2.INTER_NEAREST)
    old=N(k); best=np.zeros_like(old); to=lambda o:k+t*(o*k[...,2]/np.maximum(1-o*t[2],.2))[...,None]
    for i in range(1,steps+1):
        x=reach*(i/steps)**2; n=N(k+t*x); n2=N(to(n)); ok=(n>old*1.15)&(np.abs(n2-n)<agree*n)&(n>best); best=np.where(ok,n,best)
    old=np.maximum(old,best)
    for i in range(refine): used=old; r=to(old); old=N(r)
    if extra: w=old>used*1.25; u2=np.where(w,old,used); r=to(u2); old=N(r); used=u2
    p=pr(r)
    if edge:          # landed beside something nearer: a step away from it
        px=np.array([2/W,2/H]); a=p+0; g=0
        for dx,dy in ((1,0),(-1,0),(0,1),(0,-1)): n=smp(na,p+np.array([dx,dy])*px*edge,cv2.INTER_NEAREST); g=g+np.where(n>np.maximum(old*ratio,.02),1,0)[...,None]*np.array([dx,dy])*(old<lim)[...,None]
        land=(old<used*.8)[...,None] if edgefar else 1
        p=p-g*px*edge*land
    return smp(fa,p,cv2.INTER_CUBIC),old
if __name__=='__main__':
    V={'12':dict(steps=12),'e1':dict(steps=12,edge=1),'e15':dict(steps=12,edge=1.5),'e15r':dict(steps=12,edge=1.5,lim=.012),'e2r':dict(steps=12,edge=2,lim=.012)}
    T={n:[] for n in V}
    for deg in (0,100,-70):
        for X in (5858.1,6035.2):
            for step in (.35,.69):
                A,pk,fa,na=draw(X,deg); B,_,fb,nb=draw(X+step,deg,pk); H=fa.shape[0]; way=np.array(B['pos'])-np.array(A['pos']); c0=slice(0,int(H*.55)); sb=smear(B,fb,nb,way)
                for n,k in V.items():
                    g,gn=move2(A,B,fa,na,**k); sg=smear(B,g,gn,way); D=np.abs(sg-sb).max(-1)[c0]; hp=lambda q:q.mean(-1)-cv2.blur(q.mean(-1).astype(np.float32),(9,9)); hair=((hp(sb)-hp(sg))[c0]>12).mean()*100; T[n].append((D.mean(),(D>25).mean()*100,hair))
                    if X==5858.1 and deg==100 and step==.69: cv2.imwrite('/tmp/ph/m2-%s.jpg'%n.replace(' ','_'),sg[:180])
    for n in V: print(n,np.mean(T[n],0).round(3))
