# From the light values to the picture: bloom, a film curve, cold shadows and warm lights, a little grain. grade.py IN OUT
import cv2,numpy as np,sys,glob,os
os.environ['OPENCV_IO_ENABLE_OPENEXR']='1'
DAY=os.environ.get('DAY')=='1'; POP=os.environ.get('POP')=='1'
def grade(x,k,exp=1.0):     # x: BGR light values
    h,w=x.shape[:2]; x=np.nan_to_num(np.maximum(x,0))*exp; b=np.zeros_like(x); hi=np.minimum(np.maximum(x-1.0,0),30)
    for s,g in((.004,.10),(.014,.07),(.045,.05),(.12,.03)): b+=cv2.GaussianBlur(cv2.resize(hi,None,fx=.5,fy=.5,interpolation=cv2.INTER_AREA),(0,0),s*w/2).repeat(2,0).repeat(2,1)[:h,:w]*g if h%2==0 and w%2==0 else 0
    st=cv2.GaussianBlur(hi,(0,0),sigmaX=w*.05,sigmaY=1.2)*.05*np.array([1.5,1.0,.7]); x=x+b+st
    if POP:       # the bright Short: the colours stay as they are; a soft shoulder, a little glow, a faint dark edge
        x=x-st; x=x/(1+x**4)**.25; x=np.clip(x,0,1)**(1/2.2); l=x.mean(2,keepdims=True); x=l+(x-l)*1.05; yy,xx=np.mgrid[0:h,0:w]; v=1-.10*np.clip(((xx/w-.5)**2*2.2+(yy/h-.5)**2*1.8)*1.6-.12,0,1); n=cv2.GaussianBlur(np.random.default_rng(k).standard_normal((h,w)).astype(np.float32),(0,0),.7)*.005; return (np.clip(x*v[...,None]+n[...,None],0,1)*255).astype(np.uint8)
    x=(x*(2.51*x+.03))/(x*(2.43*x+.59)+.14); x=np.clip(x,0,1)**(1/2.2)
    if DAY:
        l=x.mean(2,keepdims=True); x=x+(1-l)**3*np.array([.014,.006,-.002])+l**2*np.array([-.018,.0,.012]); x=l+(x-l)*1.16; x=x*.86+(x*x*(3-2*x))*.14; yy,xx=np.mgrid[0:h,0:w]; v=1-.16*np.clip(((xx/w-.5)**2*2.2+(yy/h-.5)**2*1.8)*1.6-.12,0,1); n=cv2.GaussianBlur(np.random.default_rng(k).standard_normal((h,w)).astype(np.float32),(0,0),.7)*.009; return (np.clip(x*v[...,None]+n[...,None],0,1)*255).astype(np.uint8)
    l=x.mean(2,keepdims=True); x=x+(1-l)**2*np.array([.030,.012,-.004])*(l>0)+l**2*np.array([-.035,.0,.022]); x=l+(x-l)*1.04; x=x*(1-.10)+(x*x*(3-2*x))*.10
    yy,xx=np.mgrid[0:h,0:w]; v=1-.32*np.clip(((xx/w-.5)**2*2.2+(yy/h-.5)**2*1.8)*1.6-.12,0,1); r=np.random.default_rng(k); n=cv2.GaussianBlur(r.standard_normal((h,w)).astype(np.float32),(0,0),.7)*.014; return (np.clip(x*v[...,None]+n[...,None],0,1)*255).astype(np.uint8)
def read(f):
    import OpenEXR
    return np.array(OpenEXR.File(f).channels()['RGB'].pixels)[...,::-1].astype(np.float32)
if __name__=='__main__':
    for k,f in enumerate(sorted(glob.glob(sys.argv[1]+'/*.exr'))): cv2.imwrite(sys.argv[2]+'/'+os.path.basename(f)[:-4]+'.jpg',grade(read(f),k,float(os.environ.get('EXP','1'))),[1,95])
