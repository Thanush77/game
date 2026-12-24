"""Drives the simulator along the kilometre. usage as a module"""
import sys,os,json,subprocess,shutil,glob,math,numpy as np
sys.path.insert(0,'/tmp/shadow')
J=json.load(open('/mnt/user-data/uploads/game/Reports/local/saltline-small/saltline047c416.stream/playback/index.json')); V=J['views']; N=len(V); P=np.array([v['pos'] for v in V]); PACK=os.environ.get('PACKNO','51405502225514058896275148473026151484801902'); K='/tmp/shadow/sim/k%s'%PACK[-6:]; os.makedirs(K,exist_ok=True)
JOBS=[l.split()[1:] for l in open('/home/claude/w/shadow/Experiments/SaltlineBake/KMPACK') if l.startswith('JOB')]; PART={}
for j,(b,a,z,st) in enumerate(JOBS):
    for s in range(int(a),int(z)+1,int(st)): PART[int(b)-5400+s]=j
def parts(k0,k1): return sorted({PART[int(round(V[k]['s']))] for k in range(max(0,k0),min(N,k1))})
def fetch(j):
    if os.path.exists(f'{K}/.d{j}'): return
    T=f'/tmp/shadow/sim/t{os.getpid()}'; shutil.rmtree(T,ignore_errors=True); subprocess.run(['git','clone','-q','--depth','1','-b',f'saltline-kmp-{PACK}-{j}','https://github.com/Thanush77/game',T],check=True)
    for f in glob.glob(T+'/playback/v*'): os.replace(f,K+'/'+os.path.basename(f))
    shutil.rmtree(T); open(f'{K}/.d{j}','w').close()
class Sim:
    def __init__(s,W=956,H=440): s.W,s.H=W,H; s.p=subprocess.Popen(['/tmp/shadow/sim/sim',K],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True); s.on=set(); s.t=f'/dev/shm/sim{os.getpid()}'
    def need(s,ks):
        ks=[k for k in ks if 0<=k<N]
        for k in sorted(s.on-set(range(min(ks)-1,max(ks)+3))): s.p.stdin.write(f'x {V[k]["name"]}\n'); s.on.discard(k); 
        for k in ks:
            if k in s.on: continue
            v=V[k]; n=v['name']; fetch(PART[int(round(v['s']))]); f=f'{K}/{n}'; subprocess.run(['/tmp/shadow/dec',f+'.astc',f+'.raw',f+'-b.astc',f+'-b.raw'],check=True); idx=IDX.get(n,v)
            s.p.stdin.write('v %s %d %d '%(n,idx['front'],idx['back'])+' '.join('%.7g'%x for x in v['pos']+v['right']+v['up']+v['forward'])+'\n'); s.on.add(k); s.raw=getattr(s,'raw',[])+[f]
        
    def frame(s,cam,a,w,prev=False,tan=.75,W=None,H=None):
        W=W or s.W; H=H or s.H; ks=[a,a+1]+([a-1,a-2] if prev else []); s.need(ks); nm=lambda k:V[k]['name'] if k>=0 else '-'
        s.p.stdin.write('f %s %s %s %s %.5f %d %d '%(nm(a),nm(a+1),nm(a-1) if prev else '-',nm(a-2) if prev else '-',w,W,H)+' '.join('%.7g'%x for x in list(cam[0])+list(cam[1])+list(cam[2])+list(cam[3]))+f' {tan} {s.t}\n'); s.p.stdin.flush(); s.p.stdout.readline()
        for f in getattr(s,'raw',[]):
            for e in('.raw','-b.raw'):
                try: os.remove(f+e)
                except OSError: pass
        s.raw=[]; return np.fromfile(s.t,np.uint8).reshape(H,W,4)
IDX={}
for f in glob.glob(K+'/index*.json'): pass
def camera(s,side=0,dyaw=0,frm=0.,to=.45):
    """s: metres along the pictures (index s); side: metres to the right"""
    ss=[v['s'] for v in V]; a=int(np.clip(np.searchsorted(ss,s,'right')-1,0,N-2)); t=(s-ss[a])/(ss[a+1]-ss[a]); p=P[a]+(P[a+1]-P[a])*t; f=np.array(V[a]['forward'])*(1-t)+np.array(V[a+1]['forward'])*t; ya=math.atan2(f[1],f[0])+dyaw; pi_=math.asin(f[2]/np.linalg.norm(f)); F=np.array([math.cos(ya)*math.cos(pi_),math.sin(ya)*math.cos(pi_),math.sin(pi_)]); R=np.array([F[1],-F[0],0]); R/=np.linalg.norm(R); U=np.cross(R,F); p=p+np.array(V[a]['right'])*side
    w=min(1,max(0,(t-frm)/(to-frm))); return (p,R,U,F),a,w*w*(3-2*w)
