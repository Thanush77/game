VD=__import__('os').environ.get('VD','/tmp/v/')
import cv2,json,numpy as np,math,os
os.environ['OPENCV_LOG_LEVEL']='ERROR'
def place(n):
    m=json.load(open(VD+f'c{n}.json')); W,H=m['size']; h,w=798,1827; x0=int(round(.36*W)); y0=H-798
    c=cv2.imread(VD+f'c{n}.png'); v=cv2.imread(VD+f'v{n}.png')[y0:,x0:x0+w]; a=cv2.imread(VD+f'd{n}.png',-1)[...,3]; dz=np.load(VD+f'd{n}.z.npz')['z']
    q=np.load(VD+f'v{n}.z.npz')['q'][y0:,x0:x0+w].astype(float); z=.5*40000**((q-1)/65534)
    u=(np.arange(w)+x0+.5)/W*2-1; t=1-(np.arange(h)+y0+.5)/H*2; R,U,F=[np.array(m[k]) for k in('right','upv','forward')]
    d=F+R*(u[None,:,None]*m['tanH'])+U*(t[:,None,None]*m['tanV'])
    ck,sk=math.cos(m['yaw']),math.sin(m['yaw']); E=np.array(m['pos'])-np.array(m['car'])
    own=lambda p:np.stack([p[...,0]*ck+p[...,1]*sk,p[...,1]*ck-p[...,0]*sk,p[...,2]],-1)
    return dict(m=m,c=c,v=v,a=a,P=own(E+d*z[...,None]),Pc=own(E+d*dz[...,None]),dz=dz,yaw=m['yaw'],E=own(E),d=own(d))
N=['553800','554700','555600','556500','557400','558300']
