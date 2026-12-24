"""things that hang over the road: pieces higher than 0.12 m over the asphalt, within its width, seen nearer than 14 m"""
import sys,glob,os; sys.path.insert(0,'/tmp/shadow/sim'); from drive import *
QT=np.dtype([('x','<u2'),('y','<u2'),('s','<u2'),('k','<u2'),('h','<f4'),('hx','<f4'),('hy','<f4')]); SW,SH,TH=3264,1536,.86; TV=TH*SH/SW
S_=np.array([v['s'] for v in V]); G=np.gradient(P[:,:2],axis=0); G/=np.linalg.norm(G,axis=1)[:,None]; tot=[]
for k,v in enumerate(V):
    f=f"{K}/{v['name']}.q"
    if not os.path.exists(f): continue
    q=np.fromfile(f,QT)[:v['front']]; h=q['h']; m=h>1/14.; q=q[m]; h=h[m]; u=(q['x']+q['s']*.5)/SW*2-1; w=(q['y']+q['s']*.5)/SH*2-1; r,up,fo=[np.array(v[n]) for n in('right','up','forward')]
    p=P[k]+(fo+r*(u*TH)[:,None]-up*(w*TV)[:,None])/h[:,None]
    d=((p[:,None,:2]-P[None,max(0,k-1):k+8,:2])**2).sum(-1); j=d.argmin(1)+max(0,k-1); e=p[:,:2]-P[j,:2]; left=G[j,0]*e[:,1]-G[j,1]*e[:,0]; al=S_[j]+(G[j]*e).sum(1); road=np.interp(al,S_,P[:,2])-1.9; z=p[:,2]-road
    a=(z>.12)&(z<4.5)&(left<5.6)&(left>-1.9)
    for i in np.where(a)[0]: tot.append((k,al[i],left[i],z[i],int(q['s'][i])))
t=np.array(tot); np.save('/tmp/shadow/sim/over.npy',t); print(len(t))
b=np.round(t[:,1]/2)*2
for x in np.unique(b):
    n=b==x; a=(t[n,4]**2).sum()
    if a>3000: print('m %d: pieces %d area %d left %.1f..%.1f high %.2f..%.2f views %d'%(x,n.sum(),a,np.percentile(t[n,2],5),np.percentile(t[n,2],95),np.percentile(t[n,3],5),np.percentile(t[n,3],95),len(np.unique(t[n,0]))))
