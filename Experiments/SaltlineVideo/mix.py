# The full film's sound: the trailer's own sound to 36 s, then music and effects made here, and the voice on top with the music stepping back. mix.py -> full.wav
import numpy as np, wave, json, subprocess
from scipy.signal import lfilter, butter, sosfilt, resample_poly
import re
def rd(p,ch=1,sr=48000): return np.frombuffer(subprocess.run(['ffmpeg','-v','error','-i',p,'-f','f32le','-ac',str(ch),'-ar',str(sr),'-'],capture_output=True).stdout,np.float32).reshape(-1,ch).astype(float)
src=open('sound.py').read(); head=src[:src.index("for k in plan['sound']:")].replace("json.load(open('plan.json'))","PLAN")
END=157.0; TE=dict(zip('ABCDFEG',[113.6,117.0,119.6,122.0,124.4,126.2,129.4])); TEND=131.8
PLAN={'length':END,'sound':[
["pad",[36.7,55],36,49.6,.045,380],["boom",49.6,.8],["pad",[34.6,51.9],49.6,57.6,.07,420],["rise",50.2,3.1,.5],["boom",53.3,1.0],["boom",55.0,.8],["boom",56.45,1.3],
["pad",[41.2,61.7,82.4,123.5],57.8,65.9,.06,900],["rise",58.2,3.6,.35],["boom",61.9,.8],["rise",62.0,1.3,.4],["boom",63.35,1.1],
["pad",[36.7,55],65.9,78.2,.05,380],["boom",65.9,.8],["boom",74.2,1.1],["beat",78.2,87.0,1.0,.20],["pad",[36.7,55,73.4],78.2,87.2,.05,480],["boom",87.2,1.1],["pad",[41.2,61.7],87.2,93.2,.05,500],
["boom",93.2,.8],["pad",[38.9,58.3,77.8],93.2,102.2,.055,700],["rise",95.4,2.6,.3],["boom",99.1,1.2],["rise",100.6,1.6,.45],["boom",102.2,1.6],["pad",[36.7,55,73.4,92.5],102.2,113.5,.07,800],["beat",104.2,113.2,.5,.14],["rise",111.3,2.3,.6],["boom",113.6,1.8],
["pad",[34.6,51.9,69.3],113.6,122.0,.08,520],["boom",117.0,1.0],["boom",119.6,.9],["rise",120.2,1.8,.6],["boom",122.0,2.0],["beat",122.0,131.7,.4,.42],["pad",[34.6,51.9,82.4,103.8],122.0,131.8,.12,1500],["boom",124.4,1.8],["boom",126.2,1.5],["clap",126.6],["clap",127.4],["clap",128.2],["clap",128.6],["clap",129.0],["boom",129.4,1.4],["rise",129.6,2.2,1.0],
["boom",132.35,2.4],["pad",[34.6,51.9,69.3],132.3,143.0,.06,600],["boom",135.9,.7],["boom",137.5,.9],["boom",139.6,.9],["pad",[36.7,55],143.0,148.0,.05,420],["rise",146.2,1.8,.4],["boom",148.3,1.4],["boom",150.5,2.0]]}
g={'PLAN':PLAN,'np':np,'json':json,'wave':wave}; exec(head,g); g['plan']=PLAN
exec(src[src.index("for k in plan['sound']:"):src.index("stop=plan.get")],g); L,R,SR,put,lp,rng,engine=(g[k] for k in('L','R','SR','put','lp','rng','engine')); n=len(L)
bp=lambda x,a,b:sosfilt(butter(2,[a,b],'band',fs=SR,output='sos'),x)
def env(q,a,d): return np.minimum(1,q/a)*np.exp(-np.maximum(0,q-a)*d)
def whoosh(d=.34,k=1.0,f0=500,f1=3600):
    q=np.arange(int(SR*d))/SR; u=q/d; x=rng.standard_normal(len(q)); o=np.zeros(len(q)); m=10
    for i in range(m): a,b=int(len(q)*i/m),int(len(q)*(i+1)/m); c=f0+(f1-f0)*np.sin(np.pi*(i+.5)/m)**1.5; o[a:b]=bp(x,c*.6,c*1.6)[a:b]
    ring=sum(np.sin(2*np.pi*f*q+p)*w for f,p,w in((2310,0,.05),(3870,1,.035),(5230,2,.02)))*np.exp(-q*9); return (o*np.sin(np.pi*u)**1.6*1.1+ring)*k
def clang(k=1.0): q=np.arange(int(SR*1.1))/SR; x=sum(np.sin(2*np.pi*f*q+rng.uniform(0,6))*w*np.exp(-q*d) for f,w,d in((1180,.5,7),(1967,.4,9),(2743,.35,11),(4111,.25,14),(5630,.2,18),(7440,.12,24))); return (x*.45+bp(rng.standard_normal(len(q)),1500,9000)*np.exp(-q*45)*.6)*k*.6
def splat(k=1.0): q=np.arange(int(SR*.4))/SR; return (lp(rng.standard_normal(len(q)),900)*np.exp(-q*16)*2.0+np.sin(2*np.pi*70*q)*np.exp(-q*18)*.8)*k*.7
def roar(d=1.7,k=1.0,f=62):
    q=np.arange(int(SR*d))/SR; u=q/d; fr=f*(1+.35*np.sin(np.pi*np.minimum(1,u*1.5)))*(1-.25*u); jit=lp(rng.standard_normal(len(q)),26)*9; ph=2*np.pi*np.cumsum(fr*(1+jit*.10))/SR; s=((ph/(2*np.pi))%1)*2-1; s2=(((ph*1.498)/(2*np.pi))%1)*2-1; am=.62+.38*np.sin(2*np.pi*np.cumsum(27+8*np.sin(q*5))/SR); x=np.tanh((s+.7*s2+.9*lp(rng.standard_normal(len(q)),2600))*1.7)*am; y=bp(x,90,260)*1.5+bp(x,420,900)*1.25+bp(x,1100,2300)*.75+lp(x,130)*1.3; return np.tanh(y*1.5)*np.minimum(1,q/.16)*np.minimum(1,(d-q)/.55)**1.3*k
def step(k=1.0): q=np.arange(int(SR*.9))/SR; return (np.sin(2*np.pi*np.cumsum(28+50*np.exp(-q*18))/SR)*np.exp(-q*6)*1.6+lp(rng.standard_normal(len(q)),700)*np.exp(-q*11)*1.4)*k
def foot(k=.22): q=np.arange(int(SR*.16))/SR; return (bp(rng.standard_normal(len(q)),180,2400)*np.exp(-q*38)+np.sin(2*np.pi*85*q)*np.exp(-q*40)*.8)*k
def scrape(d,k=.10): q=np.arange(int(SR*d))/SR; x=bp(rng.standard_normal(len(q)),2600,8200)*(.55+.45*np.abs(lp(rng.standard_normal(len(q)),14))*12); return x*np.minimum(1,q/.2)*np.minimum(1,(d-q)/.3)*k
def hiss(d,k): q=np.arange(int(SR*d))/SR; return bp(rng.standard_normal(len(q)),3000,9000)*np.sin(np.pi*q/d)**.7*k
def wind(a,b,k): d=b-a; q=np.arange(int(SR*d))/SR; x=bp(rng.standard_normal(len(q)),160,900)*(.6+.4*np.sin(q*1.3)); put(a,x*k*np.minimum(1,q/.8)*np.minimum(1,(d-q)/.4),1,.8)
# the graphics
put(50.2,hiss(3.0,.05)); put(53.3,hiss(4.0,.06))
for t in(55.05,55.35,55.62,55.9): put(t,g['tick'](.12,5200),1.6)
q=np.arange(int(SR*.5))/SR; put(56.5,np.sin(2*np.pi*np.cumsum(420*np.exp(-q*7)+40)/SR)*np.exp(-q*5)*.35)
for i in range(130): u=rng.random(); t=57.9+2.6*u; f=1600+2600*rng.random(); q=np.arange(int(SR*.14))/SR; put(t,np.sin(2*np.pi*f*q)*np.exp(-q*34)*.022,rng.random(),rng.random())
put(62.0,whoosh(1.2,.45,300,2400)); 
for i in range(32): t=95.5+(i/32)*1.9; q=np.arange(int(SR*.10))/SR; put(t,np.sin(2*np.pi*(520+i*17)*q)*np.exp(-q*42)*.07,1-i/60,.45+i/60)
put(98.2,whoosh(.9,.4,200,900)); put(99.0,step(.55)); put(99.05,clang(.28)); put(99.5,hiss(2.4,.03))
# the action scene
wind(113.6,119.6,.10); b=TE['B']
for t in(.15,.71,1.27,1.83,2.35): put(b+t,foot())
put(b,scrape(2.4)); put(TE['C']+.75,whoosh(.7,.25,250,1300)); d=TE['D']
for t,k in((.02,.6),(.62,.8),(1.22,1.0),(1.82,1.2)): put(d+t,step(k))
put(d+1.25,roar(1.1,.32,74)); put(TE['F']+.35,roar(1.45,.62,58)); e=TE['E']
for t in(.62,1.32,2.28): put(e+t,whoosh(.36,1.0))
for t in(.93,1.62,2.58): put(e+t,clang(.55)); put(e+t,splat(1.0))
put(e+1.0,roar(.7,.22,150)); put(e+1.7,roar(.8,.20,130)); put(TE['G']+.2,whoosh(1.9,.75,180,1500)); put(TE['G']+1.2,roar(1.2,.40,64)); put(TE['G']+2.05,whoosh(.36,1.5))
music=np.stack([L,R],1); i=int(TEND*SR); f=np.ones(n); f[i:i+int(.03*SR)]=np.linspace(1,0,int(.03*SR)); f[i+int(.03*SR):int(132.33*SR)]=0; music*=f[:,None]; pk=np.percentile(np.abs(music[int(113*SR):int(132*SR)]),99.9); music=np.tanh(music/pk*1.25)*.80
ii=slice(int(36*SR),int(113.3*SR)); music[ii]=np.tanh(music[ii]*1.7)
# the trailer keeps its own sound
o=rd('sound.wav',2); k=int(36*SR); music[:k]=o[:k,:]; x=int(.3*SR); 
# the voice: trimmed low end, a little warmth, evened out, a small room
T={r['line']:r for r in json.load(open('../voice/k3/takes.json')) if r['voice']=='deep'}; import ast; full=open('full.py').read(); vo=re.findall(r"\('(\w+)',([\d.]+),",full[full.index('VO=['):full.index('DUR=')]); V=np.zeros(n)
for l,a in vo:
    y=rd('../voice/k3/'+T[l]['file'])[:,0]; y=sosfilt(butter(2,75,'high',fs=SR,output='sos'),y); y=y+.38*sosfilt(butter(2,[95,210],'band',fs=SR,output='sos'),y)+.22*sosfilt(butter(2,[2600,5200],'band',fs=SR,output='sos'),y); e_=np.sqrt(lfilter([1-.9992],[1,-.9992],y*y))+1e-4; y=y*(np.minimum(6,(.12/e_))**.45); y=y/np.sqrt(np.mean(y[np.abs(y)>.02]**2))*.135; j=int(float(a)*SR); V[j:j+len(y)]+=y[:n-j]
rv=np.zeros(n)
for dl,gn in((.023,.20),(.037,.16),(.053,.12),(.079,.08),(.113,.05)): z=int(dl*SR); rv[z:]+=V[:-z]*gn
VW=np.stack([V+rv*.55,V+np.roll(rv,190)*.55],1); VW=np.tanh(VW*1.15)/1.0
act=lfilter([1-.9996],[1,-.9996],(np.abs(V)>.01).astype(float)); act=np.minimum(1,act*3.0); act=np.maximum(act,np.roll(act,-int(.10*SR))); duck=1-.55*act; music[k:]*=duck[k:,None]
out=music*.92+VW*1.0; out=np.tanh(out*1.02)*.93; w=wave.open('full.wav','wb'); w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes((np.clip(out,-1,1)*32767).astype('<i2').tobytes()); w.close()
rms=lambda x:20*np.log10(np.sqrt(np.mean(x**2))+1e-9)
print('peak',np.abs(out).max(),'music under the voice',[round(rms(music[int(float(a)*SR):int((float(a)+T[l]['sec'])*SR)]),1) for l,a in vo][:12],'voice',[round(rms(VW[int(float(a)*SR):int((float(a)+T[l]['sec'])*SR)]),1) for l,a in vo][:12],'action',round(rms(music[int(122*SR):int(131*SR)]),1),'trailer',round(rms(music[int(20*SR):int(32*SR)]),1))
