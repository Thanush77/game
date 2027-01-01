# Table of the voice-test readings: words right, natural score, pitch, pace. python3 -I voice3t.py
import json, glob, re, subprocess, numpy as np
D = '/home/claude/w/shorts3/v3/'
def norm(s): return re.sub(r'[^a-z0-9 ]', '', s.lower().replace('120', 'one hundred and twenty').replace('20 ', 'twenty ').replace("it's", 'it is')).split()
def rd(f, sr=16000): return np.frombuffer(subprocess.run(['ffmpeg', '-v', 'error', '-i', f, '-ac', '1', '-ar', str(sr), '-f', 'f32le', '-'], capture_output=True).stdout, np.float32)
def pitch(x, sr=16000):
    ps = []
    for i in range(0, len(x) - 1024, 512):
        w = x[i:i + 1024]
        if np.sqrt((w ** 2).mean()) < .02: continue
        w = w - w.mean(); a = np.correlate(w, w, 'full')[1023:]; a = a / (a[0] + 1e-9); lo, hi = sr // 320, sr // 60; k = lo + int(np.argmax(a[lo:hi]))
        if a[k] > .45: ps.append(sr / k)
    return (float(np.median(ps)), float(12 * np.log2(np.percentile(ps, 90) / np.percentile(ps, 10)))) if len(ps) > 5 else (0, 0)
V = {}
for d in sorted(glob.glob(D + '*/takes.json')):
    for r in json.load(open(d)):
        r['dir'] = d.rsplit('/', 1)[0]; r['ok'] = norm(r['heard']) == norm(r['text']); V.setdefault(r['voice'], []).append(r)
out = []
for v, T in V.items():
    u = [t['utmos'] for t in T if isinstance(t.get('utmos'), float)]; nw = sum(len(t['text'].split()) for t in T); sec = sum(t['sec'] for t in T)
    x = np.concatenate([rd(t['dir'] + '/' + t['file']) for t in T if t['line'] in ('p1', 'p2', 'p3')]); p, mv = pitch(x)
    out.append(dict(voice=v, n=len(T), ok=sum(t['ok'] for t in T), ok3=all(t['ok'] for t in T if t['line'] in ('p1', 'p2', 'p3')), utmos=round(float(np.mean(u)), 3) if u else None, umin=round(min(u), 2) if u else None, pitch=round(p), move=round(mv, 1), wps=round(nw / sec, 2), bad=[t['line'] for t in T if not t['ok']]))
json.dump(dict(V=V, table=out), open('/home/claude/w/shorts3/tmp/v3_takes.json', 'w'))
for o in sorted(out, key=lambda o: -(o['utmos'] or 0)): print(f"{o['voice']:14s} ok {o['ok']:2d}/{o['n']} first3 {'yes' if o['ok3'] else 'NO '} natural {o['utmos']} (low {o['umin']}) pitch {o['pitch']} Hz move {o['move']} st pace {o['wps']} w/s bad {o['bad']}")
