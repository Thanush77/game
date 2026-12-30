# Sound for the second cut: real film music (Scott Buckley, CC BY 4.0), real monsters and swords (OpenGameArt, CC0), our own hits, the voice on top. -> full3.wav
import math, numpy as np, json, subprocess, wave, glob
from scipy.signal import butter, sosfilt, lfilter
SR=48000; J=json.loads(subprocess.run(['python3','full3.py','times'],capture_output=True,text=True).stdout); END=J['end']; AT=J['at']; n=int(SR*(END+.02)); B=np.zeros((n,2)); M=np.zeros((n,2)); F=np.zeros((n,2)); rng=np.random.default_rng(3)
def rd(p,ch=2,af=None): return np.frombuffer(subprocess.run(['ffmpeg','-v','error','-i',p]+(['-af',af] if af else [])+['-f','f32le','-ac',str(ch),'-ar',str(SR),'-'],capture_output=True).stdout,np.float32).reshape(-1,ch).astype(float)
def put(T,t,x,g=1.0,pan=0):
    x=x if x.ndim==2 else np.stack([x,x],1); x=x*np.array([1-max(0,pan),1+min(0,pan)])*g; i=int(t*SR); 
    if i<0: x=x[-i:]; i=0
    x=x[:max(0,n-i)]; T[i:i+len(x)]+=x
def fade(x,a,b): m=len(x); q=np.arange(m)/SR; return x*(np.minimum(1,q/max(a,1e-4))*np.minimum(1,(m/SR-q)/max(b,1e-4)))[:,None]
def seg(x,a,b): return x[int(a*SR):int(b*SR)].copy()
def onset(x,a,b):       # the strongest beginning of a hit between a and b
    y=np.abs(x[int(a*SR):int(b*SR)]).max(1); k=480; e=np.array([np.sqrt(np.mean(y[i*k:(i+1)*k]**2)) for i in range(len(y)//k)]); d=np.maximum(0,e[4:]-e[:-4]); return a+(np.argmax(d)+3)*k/SR
S='/home/claude/w/snd/music-'; ti=rd(S+'titan.ogg'); le=rd(S+'legionnaire.ogg')
# Titan carries the story: one of its hits falls on the first cut to the burning phone
h1=onset(ti,46,56); off=h1-AT['X1']; h2=onset(ti,60,76); print('titan hit',round(h1,2),'second',round(h2,2))
TBX=AT['X10']+1.0       # the car breaks out: everything leads here
a0=36.0+off; m=fade(seg(ti,a0,a0+(TBX-.55-36.0)),1.2,.35); gq=np.interp(36+np.arange(len(m))/SR,[36,44,54,66,80,90,96,99],[1.45,1.25,1.05,.85,.70,.72,.62,.75])[:,None]; put(M,36.0,m*gq,1.0)
hL=onset(le,10,14.5); print('legionnaire hit',round(hL,2)); d=AT['t2']-TBX; L=fade(seg(le,hL-.03,hL+d+1.2),.004,1.2); put(M,TBX-.03,L,1.35)
hE=onset(ti,150,170); print('last blow',round(hE,2)); put(M,AT['end']+.42,fade(seg(ti,hE-.02,min(len(ti)/SR,hE+END-AT['end']-.45)),.004,2.6),.85)
# our own low hits, risers
def boom(k=1.0,f0=92,f1=30,d=2.0): q=np.arange(int(SR*d))/SR; f=f1+(f0-f1)*np.exp(-q*10); x=np.sin(2*np.pi*np.cumsum(f)/SR)*np.exp(-q*2.4); c=sosfilt(butter(2,1700,fs=SR,output='sos'),rng.standard_normal(len(q)))*np.exp(-q*30)*.9; return np.tanh((x*1.5+c)*k)*.55
def rise(d,k=.35): q=np.arange(int(SR*d))/SR; u=q/d; x=rng.standard_normal(len(q)); o=np.zeros(len(q)); mm=12
def riser(d,k=.30):
    q=np.arange(int(SR*d))/SR; u=q/d; x=rng.standard_normal(len(q)); o=np.zeros(len(q)); mm=14
    for i in range(mm): a,b=int(len(q)*i/mm),int(len(q)*(i+1)/mm); c=260+5200*((i+1)/mm)**2; o[a:b]=sosfilt(butter(2,[c*.5,min(20000,c*1.6)],'band',fs=SR,output='sos'),x)[a:b]
    return (o*.8+np.sin(2*np.pi*np.cumsum(60*2**(u*2.4))/SR)*.3)*u**2.3*k
def whoosh(d,k,f0=400,f1=3000): q=np.arange(int(SR*d))/SR; u=q/d; x=rng.standard_normal(len(q)); o=np.zeros(len(q)); mm=10; \
    exec("for i in range(mm):\n a,b=int(len(q)*i/mm),int(len(q)*(i+1)/mm); c=f0+(f1-f0)*np.sin(np.pi*(i+.5)/mm)**1.5; o[a:b]=sosfilt(butter(2,[c*.6,c*1.6],'band',fs=SR,output='sos'),x)[a:b]",dict(mm=mm,np=np,q=q,o=o,x=x,sosfilt=sosfilt,butter=butter,SR=SR,f0=f0,f1=f1)); return o*np.sin(np.pi*u)**1.6*k
def fx(name,g=1.0,speed=1.0,af=''):
    x=rd('/home/claude/w/sfx/sfx-'+name+'.ogg',2,(f'asetrate={int(SR*speed)},aresample={SR}' if speed!=1 else 'anull')+(','+af if af else '')); p=np.abs(x).max()+1e-9; return x/p*g
big='aecho=0.8:0.7:60|97:0.35|0.22,lowshelf=g=9:f=120'
X=AT
for s,k in(('X1',.8),('X2',.9),('X3',.9),('X5',.9),('X6',.8),('X4',.8),('t8',.6)): put(F,X[s],boom(k))
put(F,X['X9']+.9,whoosh(2.2,.35,200,1400)); put(F,X['t5']-1.0,riser(1.0,.35)); [put(F,X[s],boom(.6)) for s in('t5','t6','t7')]; [put(F,X[s],whoosh(.35,.5)) for s in('t5','t6','t7')]
put(F,X['X1'],riser(3.6,.22)); fi=fx('80-cc0-rpg-sfx-spell_fire_03',.4,.6); put(F,X['X1']+1.6,fi); put(F,X['X2']+.3,fx('80-cc0-rpg-sfx-spell_fire_01',.45,.7)); 
for t in(1.75,2.0,2.2,2.42): put(F,X['X2']+t,fx('100-cc0-metal--metal_hit_02',.16,1.4))
put(F,X['X2']+3.05,boom(1.2)); put(F,X['X2']+3.05,fx('100-cc0-metal--metal_slam_01',.35,.6,big))
put(F,X['X3']+.4,riser(3.2,.20)); put(F,X['X3']+4.2,whoosh(1.2,.55,250,2600)); put(F,X['X3']+5.4,boom(.9))
put(F,X['X5']+.4,fx('80-cc0-rpg-sfx-spell_fire_05',.30,.7)); put(F,X['X5']+2.0,whoosh(1.1,.5)); put(F,X['X5']+4.6,whoosh(1.2,.35,200,1500)); put(F,X['X6']+.2,whoosh(4.6,.22,300,1200)); put(F,X['X6']+4.6,whoosh(1.3,.45,1800,300))
for i in range(28): put(F,X['X4']+1.95+i*.056,fx('80-cc0-rpg-sfx-item_gem_0%d'%(1+i%4),.07,.9+i*.012),1,(-.5+i/28)*.8)
put(F,X['X4']+4.75,fx('100-cc0-metal--metal_slam_01',.55,.7,big)); put(F,X['X4']+5.0,fx('100-cc0-metal--lock_open_01',.45,.8)); put(F,X['X4']+5.0,boom(.8))
# three things, one after the other, into the phone
for k,t in enumerate((.62,1.28,1.92)): put(F,X['X13']+t-.05,whoosh(.62,.75,300,3600)); put(F,X['X13']+t+.52,boom(.8+.15*k)); put(F,X['X13']+t+.05,fx('100-cc0-metal--metal_slam_01',.22,.9+.1*k,big)); put(F,X['X13']+t+.52,fx('80-cc0-rpg-sfx-spell_fire_05',.18,1.2))
put(F,X['X13']+2.25,fx('100-cc0-metal--lock_open_01',.35,1.1)); put(F,X['X10']-1.6,riser(2.45,.55))
# the car comes out of the glass
gl=[('100-cc0-metal--metal_hit_02',1.9),('80-cc0-rpg-sfx-item_gem_01',1.0),('80-cc0-rpg-sfx-item_gem_03',.8),('80-cc0-rpg-sfx-stones_03',1.5)]
put(F,TBX,boom(1.7,120,24,3.0)); put(F,TBX,fx('100-cc0-metal--metal_slam_01',.7,.6,big))
q=np.arange(int(SR*1.6))/SR; cr=sosfilt(butter(2,[2600,13000],'band',fs=SR,output='sos'),rng.standard_normal(len(q)))*np.exp(-q*5.5)*.55; put(F,TBX,cr)
for k in range(70): t=abs(rng.normal(0,.55))+rng.random()*.5*(k>40); nm,sp=gl[k%4]; put(F,TBX+t,fx(nm,.10+.16*math.exp(-t*2),sp*rng.uniform(1.3,2.4)),1,rng.uniform(-.8,.8))
def engine(d,f0,f1,k):       # an engine: a row of harmonics with a rough edge
    q=np.arange(int(SR*d))/SR; f=np.interp(q,np.linspace(0,d,len(f0)),f0) if hasattr(f0,'__len__') else np.linspace(f0,f1,len(q)); ph=2*np.pi*np.cumsum(f)/SR; x=sum(np.sin(ph*h+h*h)*a for h,a in((.5,.5),(1,1),(1.5,.5),(2,.8),(3,.5),(4,.35),(6,.22),(8,.12))); x=np.tanh(x*(1.3+.4*np.sin(ph*.5))); x=sosfilt(butter(2,[60,3800],'band',fs=SR,output='sos'),x+.25*rng.standard_normal(len(q))*np.abs(np.sin(ph*.5))); return x*k
en=engine(5.0,[70,150,235,210,120,70,52,48],None,.20); en=en*np.interp(np.arange(len(en))/SR,[0,.12,1.3,2.6,5.0],[0,1,.95,.45,.0]); put(F,TBX-.05,en)
q=np.arange(int(SR*1.5))/SR; sk=sum(np.sin(2*np.pi*np.cumsum(f*(1+.02*np.sin(q*31+f)))/SR) for f in(870,1115,1390))*np.sin(np.pi*np.minimum(1,q/1.5))**.7*.030+sosfilt(butter(2,[700,2600],'band',fs=SR,output='sos'),rng.standard_normal(len(q)))*np.sin(np.pi*q/1.5)*.09; put(F,TBX+1.17,sk); put(F,TBX+1.17,boom(1.0,80,34,.8)); put(F,TBX+1.2,fx('80-cc0-rpg-sfx-stones_02',.3,.7))
# out of the world, up over the phone
se=sosfilt(butter(2,[180,2400],'band',fs=SR,output='sos'),rng.standard_normal(int(SR*5.5)))*(.5+.5*np.sin(np.arange(int(SR*5.5))/SR*1.3))*.035; put(F,X['X11'],se); e2=engine(2.6,[150,170,190,170],None,.12); put(F,X['X11'],e2*np.interp(np.arange(len(e2))/SR,[0,.1,1.0,2.6],[0,1,.8,0])); put(F,X['X11']+.9,whoosh(2.2,.8,220,1900)); put(F,X['X11']+3.0,boom(1.0))
put(F,X['X7']-.1,whoosh(2.4,.30,300,4200)); put(F,X['X7']+.25,boom(1.1)); put(F,X['X7']+2.3,fx('rpg-sound-pack-metal-ringing',.18,.7)); put(F,X['t9'],boom(.8)); put(F,X['t9'],whoosh(.35,.5)); put(F,X['t1'],boom(.6)); 
z=X['X12']; put(F,z,boom(1.2)); put(F,z+.1,riser(1.3,.35))
for i in range(26): put(F,z+.15+i*.045,fx('80-cc0-rpg-sfx-stones_0%d'%(1+i%4),.05+.04*(i<14),1.1+.02*i),1,(-.6+i/26*1.2))
put(F,z+1.35,boom(.9)); put(F,z+3.3,whoosh(.6,.6,300,2600)); put(F,z+3.75,boom(1.5,100,24,2.6)); put(F,z+3.8,fx('80-cc0-rpg-sfx-stones_03',.45,.45,big)); put(F,z+4.4,fx('rpg-sound-pack-metal-ringing',.22,.45)); put(F,z+7.2,riser(1.2,.35))
put(F,X['t2']+.2,riser(2.6,.45)); put(F,X['end']+.42,boom(1.3)); put(F,X['end']+2.3,boom(.8))
for n_ in('X3','X5','X6','X4','X13'): put(F,X[n_]+.15,fx('100-cc0-metal--metal_hit_02',.14,.9))
# the voice: a little deeper, close, in a small room
P=json.load(open('/home/claude/w/voice/pickf.json')); V=np.zeros(n)
for l,a in J['vo']:
    y=rd(P[l]['file'],1,f"rubberband=pitch=0.925:tempo=0.97:formant=shifted,highpass=f=70,equalizer=f=140:t=q:w=1:g=3.5,equalizer=f=3600:t=q:w=1.1:g=3,acompressor=threshold=-24dB:ratio=3.5:attack=6:release=120:makeup=4")[:,0]
    k=np.abs(y)>.02; y=y/np.sqrt(np.mean(y[k]**2))*.17; q=int(a*SR); V[q:q+len(y)]+=y[:n-q]
R_=np.zeros(n)
for d,g in((.019,.20),(.031,.17),(.047,.13),(.071,.09),(.103,.06),(.149,.035)): z=int(d*SR); R_[z:]+=V[:-z]*g
VW=np.tanh(np.stack([V+R_*.5,V+np.roll(R_,211)*.5],1)*1.05)
act=lfilter([1-.9997],[1,-.9997],(np.abs(V)>.012).astype(float)); act=np.minimum(1,act*4); act=np.maximum(act,np.roll(act,-int(.12*SR))); 
rms=lambda x:round(20*np.log10(np.sqrt(np.mean(x**2))+1e-9),1); s=lambda T,a,b:rms(T[int(a*SR):int(b*SR)])
print('music by scene',{k:s(M,v,v+1.2) for k,v in X.items()}); print('fx',{k:s(F,v,v+1.2) for k,v in X.items()})
mx=(M*(1-.62*act)[:,None]+F*(1-.40*act)[:,None]*.9)*.62+VW*1.0; tr=rd('sound.wav'); k=int(36*SR); mx[:k]=tr[:k]*.86*(1-.45*act[:k])[:,None]+VW[:k]*1.0
lim=np.abs(mx).max(1); env=np.maximum.accumulate(np.zeros(1)) if 0 else None; g=np.minimum(1,.93/np.maximum(1e-6,lim)); 
from scipy.ndimage import minimum_filter1d, uniform_filter1d
g=uniform_filter1d(minimum_filter1d(g,int(.010*SR)),int(.010*SR)); mx=np.clip(mx*g[:,None],-.98,.98)
w=wave.open('full3.wav','wb'); w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes((mx*32767).astype('<i2').tobytes()); w.close(); print('voice',s(VW,36.9,39),'limit',round(g.min(),2))
