import json,subprocess,cv2,numpy as np,sys
D='/mnt/user-data/uploads/game/Reports/local/saltline-small/saltline047c416.stream/playback/'; F='/mnt/user-data/uploads/game/Reports/local/saltline-phone/20261229-080223/v6-film-1'
I=json.load(open(D+'index.json')); V=I['views']; TH,TV=I['tanH'],I['tanV']; W,H=3264,1536
QT=np.dtype([('x','<u2'),('y','<u2'),('s','<u2'),('f','<u2'),('w0','<f4'),('wx','<f4'),('wy','<f4')])
def pic(n,s=''):
    p=f'/tmp/{n}{s}.png'
    import os
    if not os.path.exists(p): subprocess.run(['/tmp/cab/astcenc','-dl',D+n+s+'.astc',p,'-silent'])
    return cv2.imread(p,-1)
def nv(a): a=np.array(a,float); return a/np.linalg.norm(a)
def beyond(back):
    e,o=V[-1],V[0]; f0=nv([e['forward'][0],e['forward'][1],0]); fl=nv(f0+np.array([-f0[1],f0[0],0])*.0028); pe,po=np.arcsin(e['forward'][2]),np.arcsin(o['forward'][2]); q=np.clip((100-back)/98,0,1); t=q*q*(3-2*q); p=po+(pe-po)*t
    f=fl*np.cos(p)+np.array([0,0,np.sin(p)]); r=np.array([fl[1],-fl[0],0]); return dict(name=o['name'],pos=np.array(e['pos'])-f0*.75-r*.093-np.array([0,0,.036]),right=r,up=np.cross(r,f),forward=f,front=o['front'])
n=int(sys.argv[1]); fr=json.load(open(F+'.json'))['frames'][n]; eye=np.array(fr[2:5]); fw=nv(fr[5:8]); R=nv([fw[1],-fw[0],0]); U=np.cross(R,fw); fw_,fh_=2868,1320; tv=np.tan(np.radians(fr[8]/2)); th=tv*fw_/fh_
c=cv2.VideoCapture(F+'.mov'); c.set(1,n); ok,shot=c.read()
def layer(v,back,turn=None):
    q=np.fromfile(D+v['name']+'.q',QT); idx=np.arange(len(q)); q,idx=(q[v['front']:],idx[v['front']:]) if back else (q[:v['front']],idx[:v['front']])
    s=q['s'].astype(float); out=[]
    P=np.array(v['pos'],float); r,u,f=[np.array(v[k],float) for k in('right','up','forward')]
    if turn is not None: r,u,f=turn@r,turn@u,turn@f
    for cx,cy in((0,0),(1,0),(1,1),(0,1)):
        ox,oy=cx*s,cy*s; h=np.maximum(q['w0']+q['wx']*(ox-s/2)+q['wy']*(oy-s/2),0); x=(q['x']+ox)/W*2-1; y=(q['y']+oy)/H*2-1
        d=f+r*(x*TH)[:,None]-u*(y*TV)[:,None]; g=(P-eye)*h[:,None]+d; z=g@fw; z=np.where(z>1e-3,z,np.nan); out.append(((g@R/z/th*.5+.5)*fw_,(.5-g@U/z/tv*.5)*fh_,h/z))
    return q,idx,out
def hits(v,back,px,py,turn=None):
    q,idx,o=layer(v,back,turn); a=pic(v['name'],'-b' if back else ''); k=a.shape[1]/W; res=[]
    xs=np.stack([t[0] for t in o]); ys=np.stack([t[1] for t in o])
    for i in np.nonzero((np.nanmin(xs,0)<=px)&(np.nanmax(xs,0)>=px)&(np.nanmin(ys,0)<=py)&(np.nanmax(ys,0)>=py))[0]:
        tx=(px-xs[0,i])/max(xs[1,i]-xs[0,i],1e-6); ty=(py-ys[0,i])/max(ys[3,i]-ys[0,i],1e-6); X=(q['x'][i]+tx*q['s'][i])*k; Y=(q['y'][i]+ty*q['s'][i])*k
        c=a[int(np.clip(Y,0,a.shape[0]-1)),int(np.clip(X,0,a.shape[1]-1))]; res.append((round(1/max(o[0][2][i],1e-6)),int(q['f'][i]),int(q['s'][i]),[int(z) for z in c[[2,1,0,3]]],(int(X/k),int(Y/k))))
    return sorted(res)
if __name__=='__main__':
    back=V[-1]['s']-fr[13]; b=beyond(back); print('m',fr[13],'back',round(back,1),'views',V[fr[14]]['name'],V[fr[15]]['name'],'mix',fr[16])
    e,o=V[-1],V[0]; turn=np.stack([b['right'],b['up'],b['forward']],1)@np.stack([o['right'],o['up'],o['forward']],1).T
    for a in sys.argv[2:]:
        px,py=map(int,a.split(',')); print('=== film',px,py,'shows',shot[py,px][::-1])
        for nme,v,bk,t in(('first',b,0,None),('first behind',b,1,None),('a',V[fr[14]],0,None),('a behind',V[fr[14]],1,None),('b',V[fr[15]],0,None),('b turned',V[fr[15]],0,turn)):
            for r in hits(v,bk,px,py,t)[:5]: print('  ',nme.ljust(13),'m %d flag %d s %d rgba %s at %s'%r)
