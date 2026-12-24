import sys; sys.path.insert(0,'/tmp/shadow'); from truth import *; import numpy as np,base64,cv2
z=np.load('small.npz'); V,T=z['V'],z['T']
# a plate inside the car, a hand above the road: no speck of sun finds its way between body and wheels
if not ((abs(V[:,2]-.25)<1e-6).sum()>=6):
    n=len(V); V=np.concatenate([V,[(-1.5,-.7,.25),(-.7,-.7,.25),(-.7,.7,.25),(-1.5,.7,.25),(-1.6,.5,.25),(-1.6,-.5,.25)]]); T=np.concatenate([T,[(n,n+1,n+2),(n,n+2,n+3),(n,n+3,n+4),(n,n+4,n+5)]]); np.savez('small.npz',V=V,T=T,W=V[:,0]*0)
# body: 16-bit steps of 0.1 mm
def wheels():
    P=[];Q=[]
    for cx,cy in((1.4005,.9228),(1.3988,-.9239),(-1.2481,.9295),(-1.2481,-.9287)):
        b=len(P); n=28
        for o,r in((-.125,.333),(-.10,.3605),(.10,.3605),(.125,.333)):
            for k in range(n): a=2*math.pi*k/n; P.append((cx+r*math.cos(a),cy+o,.3619+r*math.sin(a)))
        for g in range(3):
            for k in range(n): a,c=b+g*n+k,b+g*n+(k+1)%n; Q+=[(a,c,c+n),(a,c+n,a+n)]
        for g in(0,3): Q+=[(b+g*n,b+g*n+k,b+g*n+k+1) for k in range(1,n-1)]
    return np.array(P),np.array(Q)
if __name__=='__main__':
    i=np.round(V*10000).astype(np.int16); body=i.tobytes()+T.astype(np.uint16).tobytes(); assert len(V)<65536
    j,V0,T0,_,_=truth(); W,Q=wheels(); P=np.concatenate([(i/1e4)[T],W[Q]]); G=(-3.8,-3.0,200,1520,1200)
    for y in(.2,1.43,2.8,4.5,5.6):
        d=sundirs(y,16); a=cast(V0[T0],d,*G,'x'); b=cast(P,d,*G,'x'); q=b-a; print(y,'extra cm2 %.0f missing %.0f, worst %.3f %.3f'%(q[q>0].sum()/4,-q[q<0].sum()/4,cv2.blur(np.maximum(-q,0),(9,9)).max(),cv2.blur(np.maximum(q,0),(9,9)).max()))
        cv2.imwrite('q%.2f.png'%y,np.clip(128+q*127,0,255).astype(np.uint8))
    # the sky the car hides, on a 5 cm net, the left half
    X0,S,NX,NY=-3.4,20,148,52
    def dirs(z0,z1,n1=12,n2=64):
        o=[]
        for i in range(n1):
            for k in range(n2): s2=z0+(z1-z0)*(i+.5)/n1; a=2*math.pi*(k+.5+.5*(i%2))/n2; t=math.sqrt(s2/(1-s2)); o.append([-t*math.cos(a),-t*math.sin(a),1/(n1*n2)])
        return o
    D_=0
    for (z0,z1),w in zip(((0,.25),(.25,.5),(.5,.75)),(.525,.27,.205)):
        a=1-cast(V0[T0],dirs(z0,z1),X0,-NY/S,S*5,NX*5,NY*2*5,'ao'); a=a.reshape(NY*2,5,NX,5).mean((1,3)); a=(a+a[::-1])/2; D_=D_+w*np.maximum(a,0)**1.143
    H=D_[NY:]; print('sky net',H.shape,H.min(),H[:, -1].max(),H[-1].max(),'edges',H[:,0].min(),H[:,-1].min(),H[-1].min())
    np.save('H.npy',H); sky=np.round(np.clip(H,0,1)*255).astype(np.uint8).tobytes()
    open('body.b64','w').write(base64.b64encode(body).decode()); open('sky.b64','w').write(base64.b64encode(sky).decode()); print(len(V),len(T),len(base64.b64encode(body)),len(base64.b64encode(sky)), V.min(0),V.max(0))
    np.savez('final.npz',P=np.concatenate([(i/1e4),W]),T=np.concatenate([T,Q+len(V)]),nb=len(V))
