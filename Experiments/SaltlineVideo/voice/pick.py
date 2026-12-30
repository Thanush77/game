import json,re,os,subprocess,numpy as np
def rd(p,sr=24000): return np.frombuffer(subprocess.run(['ffmpeg','-v','error','-i',p,'-f','f32le','-ac','1','-ar',str(sr),'-'],capture_output=True).stdout,np.float32).astype(float)
n=lambda s:re.sub(r'[^a-z ]','',s.lower().replace('20','twenty').replace('120','a hundred and twenty').replace('100','a hundred').replace('part 2','part two').replace('halo','hallow').replace('hallo ','hallow ').replace('hallo.','hallow').replace('hollow','hallow').replace('hello','hallow').replace('-',' ')).split()
T=[]
import glob
seen=set()
for p in sorted(glob.glob('/home/claude/w/voice/n*/takes.json')):
    if 'kokoro' in p: continue
    for r in json.load(open(p)):
        k=(r['voice'],r['text'])
        if k in seen: continue
        seen.add(k); r['line']={'g1e':'g1','d3c':'d3','c2b':'c2','c3b':'c3','c4b':'c4'}.get(r['line'],r['line']) if r['line'] not in('g1','d3') else 'x'; T.append(dict(r,dir=os.path.dirname(p)))
def f0(x,sr=24000):
    out=[]
    for i in range(0,len(x)-1200,480):
        w=x[i:i+1200]*np.hanning(1200)
        if np.sqrt(np.mean(w**2))<.02: continue
        a=np.correlate(w,w,'full')[1199:]; k=np.arange(sr//260,sr//65); j=k[np.argmax(a[k])]
        if a[j]>.35*a[0]: out.append(sr/j)
    return (np.median(out),np.std(out)) if len(out)>5 else (0,0)
pick={}; by={}
for r in T: by.setdefault(r['line'],[]).append(r)
for l,R in by.items():
    for r in R:
        A,B=n(r['text']),n(r['heard']); import difflib; B=[{'hello':'hallow'}.get(w,w) for w in B]; r['ok']=difflib.SequenceMatcher(None,A,B).ratio(); x=rd(r['dir']+'/'+r['file']); r['f0'],r['sd']=f0(x); r['wps']=len(A)/r['sec']; g=np.abs(x)>.012; k=np.where(g)[0]; gaps=np.diff(k); r['gap']=gaps.max()/24000 if len(gaps) else 0; r['pk']=np.abs(x).max()
    m=np.median([r['f0'] for r in R]); 
    R.sort(key=lambda r:-(r['ok']*10+(6 if re.search(r'[Hh]allo',r['heard']) else 0)-abs(r['wps']-2.6)*.8-max(0,r['gap']-.55)*4+min(r['sd'],30)*.03-abs(r['f0']-105)*.012)); b=R[0]; R=[b]+R[1:]; pick[l]=dict(file=b['dir']+'/'+b['file'],sec=b['sec'])
    print(l,b['voice'],round(b['ok'],2),b['sec'],'wps',round(b['wps'],1),'f0',round(b['f0']),'sd',round(b['sd']),'gap',round(b['gap'],2),'|',b['heard'],'| others ok:',sum(r['ok']>.95 for r in R),'/',len(R))
json.dump({l:p['sec'] for l,p in pick.items()},open('/home/claude/w/voice/pick.json','w')); json.dump(pick,open('/home/claude/w/voice/pickf.json','w'))
