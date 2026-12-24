import sys; sys.path.insert(0,'/tmp/shadow'); from data import *
# rectified ground map: x from 2 (left) to -5, y from 3 to -3.5, 1 cm
X0,Y0,S,GW,GH=-4.6,-3.6,100,760,640   # grid: col = (x-X0)*S, row=(y-Y0)*S
def rect(n):
    D=place(n); m=D['m']; W,H=m['size']; y0=H-798; x0=int(round(.36*W))
    R,U,F=[np.array(m[k]) for k in('right','upv','forward')]; ck,sk=math.cos(D['yaw']),math.sin(D['yaw']); own=lambda p:np.array([p[0]*ck+p[1]*sk,p[1]*ck-p[0]*sk,p[2]]); R,U,F=own(R),own(U),own(F); E=D['E']
    gx,gy=np.meshgrid(X0+(np.arange(GW)+.5)/S,Y0+(np.arange(GH)+.5)/S); G=np.stack([gx,gy,0*gx],-1)-E; f=G@F; px=((G@R)/f/m['tanH']*.5+.5)*W-x0-.5; py=(.5-(G@U)/f/m['tanV']*.5)*H-y0-.5
    s=lambda im,b:cv2.remap(im,px.astype(np.float32),py.astype(np.float32),cv2.INTER_LINEAR,borderMode=cv2.BORDER_CONSTANT,borderValue=b)
    ok=(f>0)&(px>1)&(py>1)&(px<1825)&(py<796); car=s(cv2.dilate(D['a'],np.ones((5,5),np.uint8)),0); hit=np.abs(s((D['P'][...,2]).astype(np.float32),9))<.02
    return s(D['c'].astype(np.float32),0),s(D['v'].astype(np.float32),0),ok&(car<1)&hit
if __name__=='__main__':
    for n in N:
        c,v,ok=rect(n); np.savez('/tmp/shadow/r%s.npz'%n,c=c,v=v,ok=ok); r=np.where(ok[...,None],(c+1)/(v+1),0); cv2.imwrite(f'r{n}.png',(np.clip(r,0,1.2)/1.2*255).astype(np.uint8))
