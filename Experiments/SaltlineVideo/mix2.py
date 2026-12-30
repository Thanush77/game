# Sound for the second cut: real film music (Scott Buckley, CC BY 4.0), real monsters and swords (OpenGameArt, CC0), our own hits, the voice on top. -> full2.wav
import numpy as np, json, subprocess, wave, glob
from scipy.signal import butter, sosfilt, lfilter
SR=48000; J=json.loads(subprocess.run(['python3','full2.py','times'],capture_output=True,text=True).stdout); END=J['end']; AT=J['at']; n=int(SR*(END+.02)); B=np.zeros((n,2)); M=np.zeros((n,2)); F=np.zeros((n,2)); rng=np.random.default_rng(3)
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
a0=36.0+off; m=fade(seg(ti,a0,a0+(AT['A']-36.0)+1.6),1.2,1.6); gq=np.interp(36+np.arange(len(m))/SR,[36,44,54,66,80,89],[1.45,1.25,1.05,.80,.60,.62])[:,None]; put(M,36.0,m*gq,1.0)
# Legionnaire: its first big blow is the giant's entrance
hL=onset(le,10,14.5); st=hL-(AT['D']-AT['A']); print('legionnaire hit',round(hL,2),'starts',round(st,2)); L=seg(le,max(0,st),hL+(AT['blk']-AT['D'])); L=fade(L,.5,.03); put(M,AT['A']+max(0,-st),L,1.45)
# the end: Titan's last blow on the title, and its long tail
hE=onset(ti,150,170); print('last blow',round(hE,2)); put(M,AT['X8']+.24,fade(seg(ti,hE-.02,min(len(ti)/SR,hE+END-AT['X8']-.3)),.004,3.0),.95)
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
put(F,X['X7']-.1,whoosh(2.4,.30,300,4200)); put(F,X['X7']+.25,boom(1.0)); put(F,X['X7']+2.3,fx('rpg-sound-pack-metal-ringing',.18,.7)); put(F,X['t8']+.4,riser(2.3,.42))
# the action scene
put(F,X['A'],fade(rd('/home/claude/w/sfx/sfx-dark-ambiences-ambience-1.ogg')[:int(9*SR)],.8,1.5),.35); put(F,X['A'],boom(1.0))
for t in(.15,.71,1.27,1.83,2.35): put(F,X['B']+t,fx('80-cc0-rpg-sfx-stones_0%d'%(1+int(t*2)%4),.16,.8)); put(F,X['B']+t,boom(.16,120,60,.25))
put(F,X['B']+.1,fade(fx('100-cc0-metal--metal_sheet_03',.10,1.3),.2,.4)); put(F,X['B']+.2,fx('80-cc0-rpg-sfx-blade_01',.30,.8,big)); put(F,X['C'],boom(.7)); put(F,X['C']+1.0,fx('80-cc0-creture-breath_02',.35,.6)); put(F,X['D']-.9,riser(.9,.5))
for t,k in((.02,.8),(.62,1.0),(1.22,1.15),(1.82,1.3)): put(F,X['D']+t,boom(k,70,24,1.3)); put(F,X['D']+t,fx('80-cc0-creture-stomp_01',.45,.55,big)); put(F,X['D']+t+.05,fx('80-cc0-rpg-sfx-stones_02',.22,.6))
put(F,X['D']+1.0,fx('rpg-sound-pack-giant2',.55,.62,big)); put(F,X['F']+.28,fx('80-cc0-creture-roar_05',.95,.55,big)); put(F,X['F']+.30,fx('rpg-sound-pack-giant4',.75,.50,big)); put(F,X['F']+.32,fx('80-cc0-creatur-roar_02',.6,.5,big))
e=X['E']
for i,t in enumerate((.62,1.32,2.28)): put(F,e+t,fx('20-sword-sound-sword_%d'%(2+i*3),.8,.9)); put(F,e+t,whoosh(.32,.7))
for i,t in enumerate((.93,1.62,2.58)): put(F,e+t,fx('20-sword-sound-sword_clash_%d'%(3+i*2),.75,.85,big)); put(F,e+t,boom(.9,110,40,.7)); put(F,e+t,fx('80-cc0-creture-slime_0%d'%(1+i*2),.5,.8)); put(F,e+t+.05,fx(('80-cc0-creatur-hurt_02','80-cc0-creture-monster_12','80-cc0-creture-die_02')[i],.55,.75,big))
put(F,e+.05,fx('80-cc0-creture-attack_03',.45,.7,big)); put(F,X['G'],whoosh(2.2,.8,160,1500)); put(F,X['G']+.3,fx('80-cc0-creture-monster_15',.55,.5,big)); put(F,X['G']+1.75,fx('20-sword-sound-sword_9',1.0,.7,big)); put(F,X['G']+1.2,riser(1.2,.6))
put(F,X['X8']+.24,boom(1.5,110,24,3.2)); put(F,X['X8']+.24,fx('80-cc0-rpg-sfx-stones_03',.7,.5,big)); put(F,X['X8']+.24,fx('100-cc0-metal--metal_slam_01',.6,.5,big)); put(F,X['X8']+2.3,boom(.5)); put(F,X['X8']+4.6,boom(.5)); put(F,X['end']+.42,boom(1.2)); put(F,X['end']+2.3,boom(.8))
# silence before the title
i=int(X['blk']*SR); j=int((X['X8']+.22)*SR); w=int(.02*SR); M[i:i+w]*=np.linspace(1,0,w)[:,None]; M[i+w:j]=0; F[i+int(.25*SR):j]*=.0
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
mx=(M*(1-.62*act)[:,None]+F*(1-.40*act)[:,None]*.9)*.80+VW*1.12; tr=rd('sound.wav'); k=int(36*SR); mx[:k]=tr[:k]*.95
lim=np.abs(mx).max(1); env=np.maximum.accumulate(np.zeros(1)) if 0 else None; g=np.minimum(1,.93/np.maximum(1e-6,lim)); 
from scipy.ndimage import minimum_filter1d, uniform_filter1d
g=uniform_filter1d(minimum_filter1d(g,int(.010*SR)),int(.010*SR)); mx=np.clip(mx*g[:,None],-.98,.98)
w=wave.open('full2.wav','wb'); w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes((mx*32767).astype('<i2').tobytes()); w.close(); print('voice',s(VW,36.9,39),'limit',round(g.min(),2))
