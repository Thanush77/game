"""the phone's picture (two views mixed, packed form) at label s with the car on it: old shadow, new shadow; car turned/leaned"""
import sys,os; sys.path.insert(0,'/tmp/shadow'); os.environ['PB_BASE']='5400'; sys.path.insert(0,'/home/claude/w/shadow/Experiments/SaltlineBake/playback')
import layers as LY,json,math,numpy as np,cv2; from cpu import lay
V=LY.Views('/tmp/v'); ph=LY.Phone(V,'/tmp/lay2'); C=json.load(open('/tmp/lay2/car.json')); cv_=C['views']; crop=C['crop']; ss=np.array([v['s'] for v in V.v]); cs=np.array([v['s'] for v in cv_])
def rz(a): return np.array([[math.cos(a),-math.sin(a),0],[math.sin(a),math.cos(a),0],[0,0,1]])
def frame(s,W=2868,H=1320,dyaw=0,side=0,p=0,r=0,up=0,old=False,cam=None,car=True,tan=.75,**kw):
    k=max(0,min(len(ss)-2,int(np.searchsorted(ss,s,'right'))-1)); t=(s-ss[k])/(ss[k+1]-ss[k]); mix=lambda n:np.array(V.v[k][n])*(1-t)+np.array(V.v[k+1][n])*t
    if cam is None:
        fw=mix('forward'); fw/=np.linalg.norm(fw); R=np.array([fw[1],-fw[0],0]); R/=np.linalg.norm(R); cam=dict(pos=mix('pos'),right=R,upv=np.cross(R,fw),forward=fw)
    f=W/2/tan; img,_=ph.draw(cam,f,W,H); out=img.astype(np.float32)
    j=max(0,min(len(cs)-2,int(np.searchsorted(cs,s,'right'))-1)); tc=float(np.clip((s-cs[j])/(cs[j+1]-cs[j]),0,1)); ck=np.array(cv_[j]['car'])*(1-tc)+np.array(cv_[j+1]['car'])*tc; y0=cv_[j]['yaw']*(1-tc)+cv_[j+1]['yaw']*tc
    now=ck+rz(y0)@np.array([0,side,0]); yaw=y0+dyaw; cx,cy,cw,chh=crop
    def src(v): R=rz(yaw-v['yaw']); return dict(pos=now+R@(np.array(v['pos'])-np.array(v['car'])),right=R@np.array(v['right']),upv=R@np.array(v['up']),forward=R@np.array(v['forward']))
    if old:
        for v,o in((cv_[j],0),(cv_[j+1],1)):
            Q=np.fromfile('/tmp/lay2/%s.q'%v['name'],LY.QT); bk=Q[v['front']:]; sh=cv2.imread('/tmp/lay2/%s-s.png'%v['name']).astype(np.float32)/255; z,uv,wh=LY.paint([(bk,1)],V.W,V.H,V.f,src(v),cam,f,W,H,0.)
            u=(uv[...,0]/V.W-cx)/cw*sh.shape[1]-.5; w=(uv[...,1]/V.H-cy)/chh*sh.shape[0]-.5; q=np.where((wh>0)[...,None],cv2.remap(sh,u.astype(np.float32),w.astype(np.float32),1,borderMode=0,borderValue=(1,1,1)),1.); out*=np.maximum(q,.004)**(tc if o else 1-tc)
    else:
        X,Y=np.meshgrid((np.arange(W)+.5-W/2)/f,(H/2-np.arange(H)-.5)/f); d=np.array(cam['forward'])+X[...,None]*np.array(cam['right'])+Y[...,None]*np.array(cam['upv']); E=np.array(cam['pos'])-now; ow=lambda a:a@rz(yaw); dd=ow(d); e=ow(E); tt=np.where(dd[...,2]<-1e-4,-e[2]/np.minimum(dd[...,2],-1e-4),1e4); xy=(e[:2]+dd[...,:2]*tt[...,None]); xy[tt>30]=99
        body=np.eye(4)
        if p or r or up:
            M=lambda R=np.eye(3),t=(0,0,0):np.block([[np.asarray(R,float),np.array(t,float)[:,None]],[np.zeros((1,3)),1]]); body=M([[math.cos(p),0,-math.sin(p)],[0,1,0],[math.sin(p),0,math.cos(p)]],(0,0,.28+up))@M([[1,0,0],[0,math.cos(r),-math.sin(r)],[0,math.sin(r),math.cos(r)]])@M(t=(0,0,-.28))
        o,_=lay(np.clip(img[...,::-1]/255.,0,1),xy,yaw,e,body=body,**kw); out=o[...,::-1]*255
    if car:
        for v,o in((cv_[j],0),(cv_[j+1],1)):
            if o and tc<.004: continue
            Q=np.fromfile('/tmp/lay2/%s.q'%v['name'],LY.QT)[:v['front']]; im=cv2.imread('/tmp/lay2/%s.png'%v['name'],-1).astype(np.float32); z,uv,wh=LY.paint([(Q,1)],V.W,V.H,V.f,src(v),cam,f,W,H); u=(uv[...,0]/V.W-cx)/cw*im.shape[1]-.5; w=(uv[...,1]/V.H-cy)/chh*im.shape[0]-.5
            c=cv2.remap(im,u.astype(np.float32),w.astype(np.float32),1,borderMode=0); a=c[...,3:]/255*(wh>0)[...,None]*(tc if o else 1); out=out*(1-a)+c[...,:3]*a
    return out.clip(0,255).astype(np.uint8)
