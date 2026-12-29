from film import *
OFF={'q1':200}; SRC={'q1':'t7'}
Z=[(1.04,.5),(1.04,.5),(1.04,.5),(1.1,.4),(1.04,.5),(1.04,.5),(1.04,.5),(1.18,1.0)]
S=[('road',3,7,1.0,1.10,.5,.5),('lights',7,11,1.0,1.12,.5,.6),('side',11,15,1.0,1.09,.5,.55),('driver',15,17.5,1.0,1.08,.45,.5),('tyre',17.5,20,1.0,1.08,.4,.6),('front',20,24,1.30,1.42,1.0,.75)]+[('q%d'%(k+1),24+k*.5,24.5+k*.5,Z[k][0],Z[k][0]+.06,Z[k][1],.55) for k in range(8)]+[('turn',28,32,1.02,1.02,.5,.55)]
E1=words(['Everything you see runs on a phone.'],'InterDisplay-Light',58,shadow=False); E2=words(['Captured on iPhone 17 Pro Max'],'Inter-Medium',26,(215,220,228)); LG=words(['HALLOW'],'InterDisplay-Bold',190,track=34,shadow=False)
def at(t,cl={}):
    if t<3: f=np.zeros((H,W,3),np.uint8); return over(f,E1,500,ease((t-.5)/.6)*(1-ease((t-2.5)/.4)))
    for n,a,b,z0,z1,cx,cy in S:
        if a<=t<b:
            if n not in cl: cl.clear(); cl[n]=Clip(SRC.get(n,n))
            u=(t-a)/(b-a); f=grade(frame(cl[n].at(int(round((t-a)*FPS))+(OFF.get(n,0))),z0+(z1-z0)*u,cx,cy,True),1.0); f[:138]=0; f[942:]=0
            k=1.0
            if n=='road': k=ease((t-a)/1.0)
            if n[0]!='q' and n not in('road','turn') and t-a<.10: f=np.clip(f.astype(np.float32)+70*(1-(t-a)/.10),0,255).astype(np.uint8); f[:138]=0; f[942:]=0
            if n=='lights': f=over(f,E2,986,ease((t-7.6)/.4)*(1-ease((t-10.4)/.4)))
            return (f*k).astype(np.uint8) if k<1 else f
    f=np.zeros((H,W,3),np.uint8)
    if t>=33: 
        u=t-33; k=1.0 if u<2.4 else 1-ease((u-2.4)/.5); z=1+.03*u; a=LG; M=np.float32([[z,0,W/2*(1-z)],[0,z,a.shape[0]/2*(1-z)]]); a=cv2.warpAffine(a,M,(W,a.shape[0]),flags=cv2.INTER_LINEAR); f=over(f,a,430,k)
    return f
if __name__=='__main__':
    if len(sys.argv)>1:
        T=[float(x) for x in sys.argv[1:]]; r=[cv2.resize(at(t),(640,360),interpolation=cv2.INTER_AREA) for t in T]; r+=[r[0]*0]*(-len(r)%3); cv2.imwrite('/tmp/p1.jpg',np.vstack([np.hstack(r[k:k+3]) for k in range(0,len(r),3)]))
    else:
        o=Out('p1.mp4')
        for k in range(36*FPS): o.put(at(k/FPS))
        o.end()
