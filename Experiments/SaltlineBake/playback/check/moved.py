import sys,os
os.environ.setdefault('SEA','/tmp/road/seamap.png,/tmp/road/shore.png')
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__))); from shots import *
import shots as SS; SS.RULE=7; SS.FARSEA=True; SS.NEARSEA=.85; SS.FLOOR=.035; SS.FE=24
W=956
def draw(X,deg,pk=None):
    c=cam(X,deg,W); pk0,t=choose(c,24); 
    if pk is None: pk=pk0
    else: pk=[(s,float(np.linalg.norm(np.array(v['pos'])-np.array(c['pos']))),v) for s,d,v in pk]
    m,mw,_=shots2(c,pk,t,(),20); return c,pk,np.clip(m[...,:3],0,255).astype(np.float32),mw.astype(np.float32)
def ax(c,H): return np.array(c['pos'],float),np.array(c['forward'],float),np.array(c['right'],float)*c['tanH'],np.array(c['upv'],float)*c['tanH']*H/W
def smp(im,e,mode): H=im.shape[0]; return cv2.remap(im,((e[...,0]*.5+.5)*W-.5).astype(np.float32),((.5-e[...,1]*.5)*H-.5).astype(np.float32),mode,borderMode=cv2.BORDER_REPLICATE)
def grid(H): x=(np.arange(W)+.5)/W*2-1; y=1-(np.arange(H)+.5)/H*2; return np.stack(np.broadcast_arrays(x[None,:],y[:,None]),-1)
def move(A,B,fa,na,steps=7,refine=3,agree=.12,reach=.33):
    H=fa.shape[0]; pa,Fa,Ra,Ua=ax(A,H); pb,Fb,Rb,Ub=ax(B,H); M=np.stack([Ra/(Ra@Ra),Ua/(Ua@Ua),Fa]); e=grid(H); k=M@Fb+(M@Rb)*e[...,:1]+(M@Ub)*e[...,1:]; t=M@(pb-pa); pr=lambda r:r[...,:2]/np.maximum(r[...,2:],.1); N=lambda r:smp(na,pr(r),cv2.INTER_NEAREST)
    old=N(k); best=np.zeros_like(old)
    for i in range(1,steps+1):
        x=reach*(i/steps)**2; n=N(k+t*x); now=n*k[...,2]/np.maximum(1-n*t[2],.2); n2=N(k+t*now[...,None]); ok=(n>old*1.15)&(np.abs(n2-n)<agree*n)&(n>best); best=np.where(ok,n,best)
    old=np.maximum(old,best)
    for i in range(refine): now=old*k[...,2]/np.maximum(1-old*t[2],.2); r=k+t*now[...,None]; old=N(r)
    return smp(fa,pr(r),cv2.INTER_CUBIC),old
def smear(c,f_,n_,way):          # way: metres in the shutter (vector)
    H=f_.shape[0]; p,F,R,U=ax(c,H); M=np.stack([R/(R@R),U/(U@U),F]); e=grid(H); d=F+R*e[...,:1]+U*e[...,1:]; o=0; h=np.clip(n_,0,.35)
    h=np.maximum(h,cv2.dilate(h,np.ones((3,9),np.uint8))*.85); n=9
    for i in range(n): t=(i+.5)/n-.5; r=(d-way*(h*t)[...,None])@M.T; o=o+smp(f_,r[...,:2]/np.maximum(r[...,2:],.1),cv2.INTER_LINEAR)
    return o/n
def score(a,b): D=np.abs(a-b).max(-1); return round(float(D.mean()),2),round(float((D>45).mean()*100),2)
if __name__=='__main__':
    for deg in (0,100):
        for step in (.17,.35,.46,.69):
            R_=[]
            for X in (5846.3,5858.1,6035.2,6240.4):
                try: A,pk,fa,na=draw(X,deg); B,_,fb,nb=draw(X+step,deg,pk)
                except Exception as x: print(X,x); continue
                way=(np.array(B['pos'])-np.array(A['pos'])); g,gn=move(A,B,fa,na); H=fa.shape[0]; c0=slice(0,int(H*.8)); C1,_,fc,nc=draw(X+step*2,deg,pk)
                sb,sg=smear(B,fb,nb,way),smear(B,g,gn,way); sc=smear(C1,fc,nc,way); R_.append(score(sg[c0],sb[c0])+score(sc[c0],sb[c0])); 
                if X==5858.1: cv2.imwrite('/tmp/ph/mv-%d-%d.jpg'%(deg,int(step*100)),np.vstack([sb,sg])[:, :],[1,88])
            print(deg,step,'moved against drawn: mean, %>45:',np.mean([r[:2] for r in R_],0).round(2),' one frame against the next:',np.mean([r[2:] for r in R_],0).round(2),flush=True)
