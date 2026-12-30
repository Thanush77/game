# The video's spoken lines, made on a free cloud machine with open voices (Kokoro, Apache 2.0; Chatterbox's own built-in voice, MIT). No real person's voice is copied.
# say.py kokoro|chatterbox OUT : several takes of each line, each heard again by Whisper; takes.json says what it heard
import sys, json, os, re, numpy as np, soundfile as sf
eng,out=sys.argv[1:3]; os.makedirs(out,exist_ok=True); L=json.load(open(os.path.join(os.path.dirname(__file__),'lines.json')))['lines']; T=[]
def trim(x,sr):
    e=np.convolve(np.abs(x),np.ones(int(sr*.01))/int(sr*.01),'same'); k=np.where(e>.006)[0]
    return x[max(0,k[0]-int(.03*sr)):k[-1]+int(.10*sr)] if len(k) else x
def keep(name,i,t,x,sr):
    x=trim(np.asarray(x,np.float32).reshape(-1),sr); f=f'{name}-{i}.flac'; sf.write(os.path.join(out,f),x,sr); T.append(dict(voice=name,line=i,text=t,file=f,sec=round(len(x)/sr,3)))
if eng=='kokoro':
    from kokoro import KPipeline
    P={c:KPipeline(lang_code=c) for c in 'ab'}
    def mix(p,w): return sum(p.load_voice(v)*k for v,k in w.items())
    V={'michael':('a',{'am_michael':1}),'deep':('a',{'am_michael':.55,'am_onyx':.45}),'fenrir':('a',{'am_fenrir':1}),'george':('b',{'bm_george':1})}
    for n,(c,w) in V.items():
        v=mix(P[c],w)
        for i,t in L: keep(n,i,t,np.concatenate([np.asarray(r.audio) for r in P[c](t,voice=v,speed=.90)]),24000)
else:
    import torch; from chatterbox.tts import ChatterboxTTS
    m=ChatterboxTTS.from_pretrained(device='cpu')
    for s in(1,2,3):
        for i,t in L: torch.manual_seed(s*100); keep(f'cb{s}',i,t,m.generate(t,exaggeration=.6,cfg_weight=.35,temperature=.7).numpy(),m.sr)
from faster_whisper import WhisperModel
w=WhisperModel('small.en',device='cpu',compute_type='int8')
for r in T: r['heard']=' '.join(s.text.strip() for s in w.transcribe(os.path.join(out,r['file']),beam_size=3)[0])
json.dump(T,open(os.path.join(out,'takes.json'),'w'),indent=0)
for r in T: print(r['file'],r['sec'],'|',r['heard'])
