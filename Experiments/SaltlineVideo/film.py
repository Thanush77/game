import cv2,numpy as np,subprocess,json,sys,os
from PIL import Image,ImageDraw,ImageFont
C='/mnt/user-data/uploads/game/Reports/local/saltline-video/cuts/'; W,H,FPS=1920,1080,60; F='/usr/share/fonts/opentype/inter/'
def font(n,s): return ImageFont.truetype(F+n+'.otf',s)
yy,xx=np.mgrid[0:H,0:W].astype(np.float32); VIG=(1-.34*np.clip((((xx-W/2)/(W/2))**2*.8+((yy-H/2)/(H/2))**2*.7)-.25,0,1))[...,None]
def ease(x): x=min(1,max(0,x)); return x*x*(3-2*x)
class Clip:
    def __init__(s,n): s.c=cv2.VideoCapture(C+n+'.mp4'); s.i=-1; s.f=None; s.n=int(s.c.get(7))
    def at(s,k):
        k=min(k,s.n-1)
        while s.i<k:
            ok,f=s.c.read()
            if not ok: s.n=s.i+1; break
            s.f=f; s.i+=1
        return s.f
def frame(f,zoom,cx=.5,cy=.5,wide=False):
    h,w=f.shape[:2]; ar=W/(804 if wide else H); cw=min(w,h*ar)/zoom; ch=cw/ar; x=(w-cw)*cx; y=(h-ch)*cy
    M=np.float32([[W/cw,0,-x*W/cw],[0,W/cw,-y*W/cw]]); o=cv2.warpAffine(f,M,(W,804 if wide else H),flags=cv2.INTER_CUBIC,borderMode=cv2.BORDER_REPLICATE)
    if wide: b=np.zeros((H,W,3),np.uint8); b[138:942]=o; return b
    return o
def grade(f,k=1.0,dark=1.0):
    x=f.astype(np.float32)/255; x=x*(1-.16*k)+(x*x*(3-2*x))*.16*k; g=x.mean(2,keepdims=True); x=g+(x-g)*(1+.06*k); return np.clip(x*VIG*dark*255,0,255).astype(np.uint8)
def words(lines,fn,size,fill=(255,255,255),gap=1.28,track=0,shadow=True,align='c'):
    fo=font(fn,size); im=Image.new('RGBA',(W,H),(0,0,0,0)); d=ImageDraw.Draw(im); hh=int(size*gap); y=0; out=[]
    for l in lines:
        ws=[d.textlength(c,font=fo)+track for c in l] if track else None; w=sum(ws)-track if track else d.textlength(l,font=fo); x=(W-w)/2
        if track:
            for c,cw in zip(l,ws): d.text((x,y),c,font=fo,fill=fill); x+=cw
        else: d.text((x,y),l,font=fo,fill=fill)
        y+=hh
    a=np.array(im)[:y+int(size*.2)]
    if shadow:
        al=cv2.GaussianBlur(np.pad(a[...,3],((0,0),(0,0))),(0,0),size*.16); s=np.clip(al.astype(np.float32)*1.5,0,190); A=a[...,3].astype(np.float32); o=np.maximum(A,s); rgb=a[...,:3].astype(np.float32)*(A/np.maximum(o,1))[...,None]; a=np.dstack([rgb,o]).astype(np.uint8)
    return a
def over(f,a,y,k=1.0,x=0):
    if k<=0: return f
    h=min(a.shape[0],H-y); p=f[y:y+h,x:x+a.shape[1]].astype(np.float32); al=(a[:h,:,3:4].astype(np.float32)/255)*k; f[y:y+h,x:x+a.shape[1]]=(p*(1-al)+a[:h,:,:3][...,::-1]*al).astype(np.uint8); return f
class Out:
    def __init__(s,n): s.n=n; s.p=subprocess.Popen(['ffmpeg','-v','error','-y','-f','rawvideo','-pix_fmt','bgr24','-s',f'{W}x{H}','-r',str(FPS),'-i','-','-c:v','libx264','-preset','veryfast','-crf','18','-pix_fmt','yuv420p','-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709','tmp-'+n],stdin=subprocess.PIPE)
    def put(s,f): s.p.stdin.write(f.tobytes())
    def end(s): s.p.stdin.close(); assert s.p.wait()==0; os.rename('tmp-'+s.n,s.n)
