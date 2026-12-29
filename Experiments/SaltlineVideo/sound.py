# The trailer's sound, made from nothing (no one else's music): beats at 0.5 s; hits where the cuts are
import numpy as np, wave, sys, json
SR=48000; plan=json.load(open('plan.json')); T=plan['length']; n=int(SR*T); t=np.arange(n)/SR; rng=np.random.default_rng(7); L=np.zeros(n); R=np.zeros(n)
def put(at,s,gl=1,gr=None):
    i=int(at*SR); 
    if i<0 or i>=n: return
    s=s[:n-i]; L[i:i+len(s)]+=s*gl; R[i:i+len(s)]+=s*(gl if gr is None else gr)
def lp(x,f):   # one-pole twice
    a=1-np.exp(-2*np.pi*f/SR); y=x.copy()
    from scipy.signal import lfilter
    for _ in range(2): y=lfilter([a],[1,-(1-a)],y)
    return y
def boom(k=1.0,f0=78,f1=31,d=1.6):
    q=np.arange(int(SR*d))/SR; f=f1+(f0-f1)*np.exp(-q*9); x=np.sin(2*np.pi*np.cumsum(f)/SR)*np.exp(-q*2.6); c=lp(rng.standard_normal(len(q)),1800)*np.exp(-q*38)*1.6; return np.tanh((x*1.5+c)*k)*0.8
def tick(d=.09,f=7000):
    q=np.arange(int(SR*d))/SR; x=rng.standard_normal(len(q)); x=x-lp(x,f*.5); return x*np.exp(-q*60)*.22
def clap(d=.5):
    q=np.arange(int(SR*d))/SR; x=rng.standard_normal(len(q)); x=lp(x,5200)-lp(x,500); return x*np.exp(-q*13)*.9
def rise(d):
    q=np.arange(int(SR*d))/SR; u=q/d; x=rng.standard_normal(len(q)); y=np.zeros(len(q)); m=8
    for k in range(m):
        a=int(len(q)*k/m); b=int(len(q)*(k+1)/m); y[a:b]=(lp(x,300+5200*((k+1)/m)**2)-lp(x,120))[a:b]
    s=np.sin(2*np.pi*np.cumsum(55*2**(u*2))/SR)*.25; return (y*.5+s)*u**2.2
def pad(freqs,a,b,g,cut):
    i,j=int(a*SR),int(min(b,T)*SR); q=np.arange(j-i)/SR; x=np.zeros((2,j-i))
    for f in freqs:
        for ch,dt in((0,.997),(1,1.003)):
            for h in range(1,7): x[ch]+=np.sin(2*np.pi*f*dt*h*q+h*f)/h**1.4
    e=np.minimum(1,q/1.2)*np.minimum(1,(q[-1]-q)/.5+1e-3)
    L[i:j]+=lp(x[0],cut)*e*g; R[i:j]+=lp(x[1],cut)*e*g
def engine(a,b,f0,f1,g):
    i,j=int(a*SR),int(b*SR); q=np.arange(j-i)/SR; u=q/(b-a); f=f0+(f1-f0)*u**1.3; ph=2*np.pi*np.cumsum(f)/SR; x=sum(np.sin(ph*k+rng.uniform(0,6))*w for k,w in((.5,.7),(1,1),(1.5,.5),(2,.6),(3,.35),(4,.22),(6,.12)))
    x=np.tanh(x*1.3+.25*lp(rng.standard_normal(len(q)),900)); e=np.minimum(1,q/.6)*np.minimum(1,(q[-1]-q)/.25+1e-3); x=lp(x,1500)*e*g; L[i:j]+=x; R[i:j]+=x
def sea(a,b,g):
    i,j=int(a*SR),int(b*SR); q=np.arange(j-i)/SR
    for S in(L,R): x=lp(rng.standard_normal(len(q)),900); x*= .55+.45*np.sin(2*np.pi*q/5.3+rng.uniform(0,1)); S[i:j]+=x*g*np.minimum(1,q/1.5)*np.minimum(1,(q[-1]-q)/1.0+1e-3)
for k in plan['sound']:
    w=k[0]
    if w=='sea': sea(*k[1:])
    if w=='engine': engine(*k[1:])
    if w=='pad': pad(*k[1:])
    if w=='rise': put(k[1],rise(k[2]),k[3])
    if w=='boom': put(k[1],boom(k[2]),.95)
    if w=='clap': put(k[1],clap(),.5)
    if w=='beat':
        a,b,st,g=k[1:]; x=a; c=0
        while x<b-1e-6: put(x,boom(.8,95,42,.45),g); put(x+st/2,tick(),g,g*.6); c+=1; x+=st
stop=plan.get('stop')
if stop: i=int(stop*SR); f=np.ones(n); f[i:i+int(.03*SR)]=np.linspace(1,0,int(.03*SR)); f[i+int(.03*SR):int((stop+plan['silence'])*SR)]=0; L*=f; R*=f
x=np.stack([L,R],1); x=np.tanh(x/np.max(np.abs(x))*1.7)*.86; w=wave.open('sound.wav','wb'); w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes((x*32767).astype('<i2').tobytes()); w.close(); print('ok',T,np.abs(x).max())
