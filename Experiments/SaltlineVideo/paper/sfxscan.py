# Measures every fetched sound (I cannot hear): length after trimming silence, where its loudest moment sits, how fast it starts, how it is spread over low / mid / high, how noisy or tonal it is.
import sys, json, glob, os, subprocess, numpy as np
D = sys.argv[1]; SR = 48000
def rd(p): return np.frombuffer(subprocess.run(['ffmpeg', '-v', 'error', '-i', p, '-f', 'f32le', '-ac', '1', '-ar', str(SR), '-'], capture_output=True).stdout, np.float32).astype(np.float64)
log = {x['file']: x for x in json.load(open(D + '/log.json')) if 'file' in x} if os.path.exists(D + '/log.json') else {}; out = []
for f in sorted(glob.glob(D + '/*.ogg')):
    k = os.path.basename(f)[:-4]; x = rd(f)
    if len(x) < 500: continue
    n = int(.005 * SR); e = np.sqrt(np.convolve(x ** 2, np.ones(n) / n, 'same')); pk = e.max() + 1e-12; on = np.where(e > pk * 10 ** (-40 / 20))[0]; a, b = on[0], on[-1]; y = x[a:b + 1]; ey = e[a:b + 1]; dur = len(y) / SR
    ipk = int(np.argmax(ey)); att = (ipk - int(np.where(ey > pk * .1)[0][0])) / SR; S = np.abs(np.fft.rfft(y * np.hanning(len(y)))) ** 2; fr = np.fft.rfftfreq(len(y), 1 / SR); tot = S.sum() + 1e-20
    low = S[fr < 150].sum() / tot; mid = S[(fr >= 150) & (fr < 2000)].sum() / tot; hi = S[fr >= 2000].sum() / tot; cen = (fr * S).sum() / tot; flat = np.exp(np.mean(np.log(S[(fr > 100) & (fr < 8000)] + 1e-20))) / (np.mean(S[(fr > 100) & (fr < 8000)]) + 1e-20)
    t50 = (np.where(ey[ipk:] < pk * 10 ** (-20 / 20))[0][:1].tolist() or [len(ey) - ipk])[0] / SR          # time from the peak down to -20 dB
    ons = int(((ey[1:] > pk * .3) & (ey[:-1] <= pk * .3)).sum()); clip = float((np.abs(x) > .985).mean())
    m = log.get(k, {}); out.append(dict(file=k, role=k.split('-')[0], dur=round(dur, 2), peak_at=round(ipk / max(1, len(ey)), 2), attack=round(att, 3), fall20=round(t50, 2), low=round(low, 2), mid=round(mid, 2), hi=round(hi, 2), cen=int(cen), flat=round(float(flat), 3), hits=ons, clip=round(clip, 4), title=(m.get('title') or '')[:46], maker=(m.get('maker') or '')[:18], lic=m.get('licence'), page=m.get('page')))
json.dump(out, open(D + '/scan.json', 'w'), indent=0)
for r in out: print(f"{r['file']:14s} {r['dur']:5.2f}s pk@{r['peak_at']:.2f} att{r['attack']:.3f} fall{r['fall20']:.2f} L{r['low']:.2f} M{r['mid']:.2f} H{r['hi']:.2f} c{r['cen']:5d} flat{r['flat']:.2f} hits{r['hits']:2d} {'CLIP ' if r['clip'] > .001 else ''}| {r['title']} | {r['maker']}")
