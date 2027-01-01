# How each reading of the second version's lines measures: are all the words right, how natural (UTMOS), and how lively (pitch height and movement, pace).
import json, sys, glob, os, re, subprocess, numpy as np
sys.path.insert(0, '/home/claude/w/shorts'); import cap
def words(s):
    out = []
    for w in s.replace('-', ' ').split():
        n = cap.norm(w); out += cap.NUM.get(n, [n]) if n else []
    return ' '.join(out).replace('a hundred and twenty', 'one hundred and twenty').replace('hand cam', 'handcam').replace('hand camera', 'handcam').replace('handcamera', 'handcam').replace('p c', 'pc').replace('i phone', 'iphone').replace('handcam are', 'handcamare').replace('handcamare both', 'handcam are both')
def same(a, b): return words(a) == words(b)
def load(f): return np.frombuffer(subprocess.run(['ffmpeg', '-v', 'error', '-i', f, '-f', 'f32le', '-ac', '1', '-ar', '16000', '-'], capture_output=True).stdout, np.float32)
def pitch(x):
    fs = []
    for i in range(0, len(x) - 1024, 160):
        w = x[i:i + 1024]
        if np.sqrt((w ** 2).mean()) < .02: continue
        w = w * np.hanning(1024); a = np.correlate(w, w, 'full')[1023:]; k = np.argmax(a[50:267]) + 50
        if a[k] > .5 * a[0]: fs.append(16000 / k)
    fs = np.array(fs) if len(fs) > 8 else np.array([100.0, 100.0]); return float(np.median(fs)), float(12 * np.log2(np.percentile(fs, 90) / np.percentile(fs, 10)))
def table(d):
    T = json.load(open(d + '/takes.json')); out = []
    for t in T:
        x = load(d + '/' + t['file']); p, sp = pitch(x); w = t['words']; talk = sum(b - a for _, a, b in w) or t['sec']
        out.append(dict(t, dir=d, ok=same(t['text'], t['heard']), p=p, spread=sp, rate=len(t['text'].split()) / max(.3, w[-1][2] - w[0][1]) if w else 0, gap=max([b[1] - a[2] for a, b in zip(w, w[1:])] or [0])))
    return out
if __name__ == '__main__':
    A = []
    for d in sys.argv[1:]: A += table(d)
    json.dump(A, open('/home/claude/w/shorts3/tmp/v2_takes.json', 'w'))
    V = {}
    for t in A: V.setdefault(re.sub(r'\d+$', '', t['voice']), []).append(t)
    for v, r in sorted(V.items()):
        ok = [t for t in r if t['ok'] and isinstance(t.get('utmos'), float)]
        print(f"{v:10s} readings {len(r):3d} clean {len(ok):3d}  natural {np.mean([t['utmos'] for t in ok]):.2f}  pitch {np.mean([t['p'] for t in ok]):.0f} Hz  movement {np.mean([t['spread'] for t in ok]):.1f} st  pace {np.mean([t['rate'] for t in ok]):.1f} w/s")
        bad = [t for t in r if not t['ok']][:3]
        for t in bad: print('     wrong:', t['line'], '|', t['heard'][:80])
