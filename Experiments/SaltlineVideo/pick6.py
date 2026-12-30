# Cut 6: the new voice. Three made voices (mo, ge, fe), three takes of every line in each (Chatterbox speaking with that voice's sound), and the voices'
# own plain readings (kk-*). One voice is chosen for the whole film, by what was heard right and by how natural a listening model finds it; then, per line,
# its best take.  ->  pick6.json {line: seconds}, pickf6.json {line: {file, sec}};  python3 pick6.py [voice]
import json, re, os, sys, glob, subprocess, difflib, numpy as np
R = '/home/claude/w/voice/v2'
def rd(p, sr=24000): return np.frombuffer(subprocess.run(['ffmpeg', '-v', 'error', '-i', p, '-f', 'f32le', '-ac', '1', '-ar', str(sr), '-'], capture_output=True).stdout, np.float32).astype(float)
def norm(s):
    s = s.lower().replace('one hundred and twenty', '120').replace('a hundred and twenty', '120').replace('triple-a', 'aaa').replace('triple a', 'aaa').replace('aaa-level', 'aaa level').replace('twenty', '20').replace('part two', 'part 2').replace('pc', 'p c')
    s = re.sub(r'\b(hallo|halo|hollow|hello|hallow)\b', 'hallow', s); return re.sub(r'[^a-z0-9 ]', ' ', s).split()
def f0(x, sr=24000):
    out = []
    for i in range(0, len(x) - 1200, 480):
        w = x[i:i + 1200] * np.hanning(1200)
        if np.sqrt(np.mean(w ** 2)) < .02: continue
        a = np.correlate(w, w, 'full')[1199:]; k = np.arange(sr // 260, sr // 60); j = k[np.argmax(a[k])]
        if a[j] > .35 * a[0]: out.append(sr / j)
    return float(np.median(out)) if len(out) > 5 else 0.0
T = []
for p in sorted(glob.glob(R + '/*/takes.json')):
    for r in json.load(open(p)): r['dir'] = os.path.dirname(p); T.append(r)
for r in T:
    A, B = norm(r['text']), norm(r['heard']); r['ok'] = difflib.SequenceMatcher(None, A, B).ratio(); m = r.get('mos'); r['q'] = m.get('p808_mos', m.get('ovrl_mos', 0)) if isinstance(m, dict) else 0.0
    h = r['heard'].lower(); r['name'] = 3 if re.search(r'\bhallow?\b', h) else 2 if 'halo' in h else 1 if 'hollow' in h else 0 if 'hello' in h else 3
    r['v'] = r['voice'].split('-')[0] + '-' + r['voice'].split('-')[1]            # cb-mo, kk-mo ...
OVR = {'a2b': 'cb-mo-2', 'r1': 'cb-mo-2', 'e1': 'cb-mo-2', 'h1': 'cb-mo-2', 'm2': 'cb-mo-1', 'p1': 'cb-mo-2'}          # chosen by hand: the take whose length fits its scene
V = sorted(set(r['v'] for r in T)); L = []; [L.append(r['line']) for r in T if r['line'] not in L]; S = {}
for v in V:
    best = {}
    for l in L:
        C = [r for r in T if r['v'] == v and r['line'] == l]
        if not C: continue
        med = np.median([r['sec'] for r in C])
        for r in C: r['score'] = r['ok'] * 10 + r['name'] * 1.5 + r['q'] * 1.2 - abs(r['sec'] - med) / max(med, .5) * 3
        best[l] = next((r for r in C if r['voice'] == OVR.get(l)), max(C, key=lambda r: r['score']))
    S[v] = best; ok = [b['ok'] for b in best.values()]; q = [b['q'] for b in best.values()]
    ff = [f0(rd(b['dir'] + '/' + b['file'])) for l, b in list(best.items())[:12]]
    print(v, 'lines', len(best), 'heard right', sum(o > .93 for o in ok), 'worst', round(min(ok), 2), 'natural', round(float(np.mean(q)), 2), 'pitch', round(float(np.median([f for f in ff if f])), 0), 'sec', round(sum(b['sec'] for b in best.values()), 1))
want = sys.argv[1] if len(sys.argv) > 1 else max((v for v in V if v.startswith('cb')), key=lambda v: (sum(b['ok'] > .93 for b in S[v].values()) >= len(S[v]) - 1, np.mean([b['q'] for b in S[v].values()])), default=None)
print('voice:', want); P = {l: dict(file=b['dir'] + '/' + b['file'], sec=b['sec'], heard=b['heard'], ok=round(b['ok'], 2), q=round(b['q'], 2)) for l, b in S[want].items()}
for a, b in (('g2', 'g2b'), ('d3', 'd3b'), ('k2', 'k2b')):          # the name: the spelling that was said right
    ca = [S[want][x] for x in (a, b) if x in S[want]]; c = max(ca, key=lambda r: (r['name'], r['ok'], r['q'])); P[a] = dict(file=c['dir'] + '/' + c['file'], sec=c['sec'], heard=c['heard'], ok=round(c['ok'], 2), q=round(c['q'], 2))
if 'a5' in P:          # the app's three steps: one sentence, cut at its two longest pauses
    x = rd(P['a5']['file']); e = np.sqrt(np.convolve(x ** 2, np.ones(480) / 480, 'same')); on = e > .012; k = np.where(on)[0]; gaps = [(k[i + 1] - k[i], (k[i] + k[i + 1]) // 2) for i in range(len(k) - 1) if k[i + 1] - k[i] > 24000 * .06]; gaps = sorted(sorted(gaps, reverse=True)[:2], key=lambda g: g[1])
    os.makedirs('/home/claude/w/voice/cut6', exist_ok=True); print('a5 pauses', [(round(g / 24000, 2), round(m / 24000, 2)) for g, m in gaps])
    if len(gaps) == 2:
        c = [0, gaps[0][1] / 24000, gaps[1][1] / 24000, len(x) / 24000]
        for i, l in enumerate(('a5a', 'a5b', 'a5c')):
            o = '/home/claude/w/voice/cut6/%s.flac' % l; a_, b_ = c[i], c[i + 1]; subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', str(a_), '-t', str(b_ - a_), '-i', P['a5']['file'], '-af', 'afade=t=in:d=0.02,afade=t=out:st=%.3f:d=0.05' % (b_ - a_ - .05), o], check=True); y = rd(o); kk = np.where(np.abs(y) > .012)[0]; P[l] = dict(file=o, sec=round((kk[-1] + 2400) / 24000 if len(kk) else b_ - a_, 3), heard='(part of a5)', ok=1, q=P['a5']['q'])
for l, p in P.items(): print('%-5s %5.2f ok %.2f q %.2f | %s' % (l, p['sec'], p['ok'], p['q'], p['heard']))
json.dump({l: p['sec'] for l, p in P.items()}, open('/home/claude/w/voice/pick6.json', 'w')); json.dump(P, open('/home/claude/w/voice/pickf6.json', 'w'))
