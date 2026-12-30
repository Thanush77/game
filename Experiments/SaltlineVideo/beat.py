import numpy as np, subprocess, sys, json
SR=22050
def rd(p): return np.frombuffer(subprocess.run(['ffmpeg','-v','error','-i',p,'-f','f32le','-ac','1','-ar',str(SR),'-'],capture_output=True).stdout,np.float32).astype(float)
def flux(x,hop=256,n=1024):
    w=np.hanning(n); m=(len(x)-n)//hop; S=np.abs(np.fft.rfft(np.stack([x[i*hop:i*hop+n]*w for i in range(m)]),axis=1)); L=np.log1p(40*S); d=np.maximum(0,np.diff(L,axis=0)); lo=d[:,:12].sum(1); al=d.sum(1); return al,lo,np.sqrt((S**2).mean(1)),hop/SR
def analyse(p):
    x=rd(p); f,lo,e,dt=flux(x); f=f-np.convolve(f,np.ones(43)/43,'same'); f=np.maximum(0,f); f/=f.std()+1e-9
    # tempo: autocorrelation of the onset strength, 60 to 180 a minute
    a=np.correlate(f[:int(120/dt)]-f[:int(120/dt)].mean(),f[:int(120/dt)]-f[:int(120/dt)].mean(),'full')[int(120/dt)-1:]; lag=np.arange(len(a))*dt; k=(lag>60/180)&(lag<60/55); j=np.argmax(a*k); bpm=60/lag[j]; st=a[j]/a[0]
    return x,f,lo,e,dt,bpm,st
if __name__=='__main__':
    for n in sys.argv[1:]:
        x,f,lo,e,dt,bpm,st=analyse('/home/claude/w/snd/music-%s.ogg'%n); T=len(x)/SR; lu=[round(20*np.log10(np.sqrt(np.mean(x[int(a*SR):int((a+10)*SR)]**2))+1e-9)) for a in range(0,int(T)-9,10)]
        pk=[i for i in range(2,len(f)-2) if f[i]>3.2 and f[i]==f[i-8:i+9].max()]; print(n,round(T),'s bpm',round(bpm,1),'pulse',round(st,2),'| loud per 10 s',lu); print('   strong hits',[round(i*dt,2) for i in pk][:70])
