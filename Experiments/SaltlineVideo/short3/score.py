import json, sys, numpy as np, subprocess, os
sys.path.insert(0,'/home/claude/w/shorts'); import cap
D=sys.argv[1]; T=json.load(open(D+'/takes.json')); V={}
def words_of(s):
    out=[]
    for w in s.split():
        n=cap.norm(w); out+=cap.NUM.get(n,[n]) if n else []
    return out
for t in T:
    if not t.get('text'): continue
    want=[n for n in (cap.norm(w) for w in t['text'].split()) if n]; ok=want==words_of(t['heard'])
    V.setdefault(t['voice'],[]).append((t['line'],ok,t.get('utmos'),t['sec'],len(want),t['heard']))
def f0(v):
    fn=[f for f in os.listdir(D) if f.startswith(v+'-')][0]
    x=np.frombuffer(subprocess.run(['ffmpeg','-v','error','-i',D+'/'+fn,'-f','f32le','-ac','1','-ar','16000','-'],capture_output=True).stdout,np.float32); fs=[]
    for i in range(0,len(x)-1024,512):
        w=x[i:i+1024]*np.hanning(1024)
        if np.abs(w).max()<.05: continue
        a=np.correlate(w,w,'full')[1023:]; k=np.argmax(a[40:320])+40
        if a[k]>.45*a[0]: fs.append(16000/k)
    return np.median(fs) if fs else 0
rows=[]
for v,r in V.items():
    u=[x[2] for x in r if isinstance(x[2],(int,float))]; bad=[(x[0],x[5][:60]) for x in r if not x[1]]; wps=sum(x[4] for x in r)/sum(x[3] for x in r)
    rows.append((np.mean(u) if u else 0,min(u) if u else 0,v,wps,f0(v),bad,len(r)))
for m,mn,v,wps,f,bad,n in sorted(rows,reverse=True)[:int(sys.argv[2]) if len(sys.argv)>2 else 99]: print(f'{v:12s} {m:.2f} (low {mn:.2f}) {wps:.1f} w/s {f:.0f} Hz n={n} bad={bad}')
