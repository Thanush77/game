import json,numpy as np,math,subprocess
D='/mnt/user-data/uploads/game/Reports/local/saltline-small/saltline047c416.stream/car/'
def load(raise_tail=True,skip=()):
    j=json.load(open(D+'car.json')); nv,ni=j['vertexCount'],j['indexCount']; b=open(D+'car.bin','rb').read(); V=np.frombuffer(b[:nv*32],np.float32).reshape(-1,8)[:,:3].copy(); I=np.frombuffer(b[nv*32:],np.uint32)
    wh=np.zeros(nv,bool)
    for p in j['parts']:
        if p['wheel']>=0: wh[I[p['first']:p['first']+p['count']]]=1
    if raise_tail:
        s=lambda a,b,x:(lambda t:t*t*(3-2*t))(np.clip((x-a)/(b-a),0,1)); w=s(-1.25,-1.75,V[:,0])*s(.48,.64,abs(V[:,1]))*~wh; z=V[:,2]; lo=z<.5; V[:,2]=np.where(lo,z+(.5-(.5-z)*.12-z)*w,z)
    tri=[];own=[]
    for p in j['parts']:
        if j['materials'][p['material']]['name'] in skip: continue
        t=I[p['first']:p['first']+p['count']].reshape(-1,3); tri.append(t); own.append(np.full(len(t),p['wheel']))
    return j,V,np.concatenate(tri),np.concatenate(own)
AZ,EL=math.radians(124),math.radians(47.900392)
def sundirs(yaw,n=48,dia=.6):
    a=AZ-yaw; L=np.array([math.cos(a)*math.cos(EL),math.sin(a)*math.cos(EL),math.sin(EL)]); u=np.cross(L,[0,0,1]); u/=np.linalg.norm(u); w=np.cross(u,L); o=[]
    for i in range(n): r=math.radians(dia/2)*math.sqrt((i+.5)/n); t=i*2.39996; d=L+u*r*math.cos(t)+w*r*math.sin(t); o.append([-d[0]/d[2],-d[1]/d[2],1/n])
    return np.array(o,np.float32)
def cast(P,dirs,X0,Y0,S,W,H,tag='a'):
    P.astype(np.float32).tofile(f'/tmp/shadow/{tag}.t'); np.asarray(dirs,np.float32).tofile(f'/tmp/shadow/{tag}.d'); subprocess.run(['/tmp/shadow/cast',f'/tmp/shadow/{tag}.t',str(len(P)),f'/tmp/shadow/{tag}.d',str(len(dirs))]+[str(x) for x in(X0,Y0,S,W,H)]+[f'/tmp/shadow/{tag}.o'],check=True); return np.fromfile(f'/tmp/shadow/{tag}.o',np.float32).reshape(H,W)
