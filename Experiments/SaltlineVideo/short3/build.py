# The bright Short (1 Jan): six new 3D scenes, a new voice, one caption style, a few real recorded sounds, no music.
#   python3 build.py plan            -> picks the readings, writes plan.json and out/voice.wav, prints the timeline
#   python3 build.py sheet           -> tmp/sheet.jpg (frames at chosen moments, full size) for looking before the long render
#   python3 build.py render          -> out/short.mp4 (picture only), then sound, then the finished file
import sys, os, json, glob, math, subprocess, wave, re, functools, numpy as np, cv2
sys.path.insert(0, '/home/claude/w/shorts')
from eng import *
import cap
HERE = '/home/claude/w/shorts3'; FIN = HERE + '/fin'; SR = 48000; os.makedirs(HERE + '/out', exist_ok=True); os.makedirs(HERE + '/tmp', exist_ok=True)
VOICEDIRS = os.environ.get('VDIR', HERE + '/voice/orph_zac2').split(','); VPREF = os.environ.get('VPREF', 'or_zac')
LINES = [('h', "A phone isn't supposed to do this."), ('a', "This game is running on an iPhone."), ('b', "At around a hundred and twenty frames a second."),
         ('c', "And it wasn't even trying hard. It used less than a quarter of its graphics power."), ('d', "Twenty minutes later, the phone was cooler than when it started."),
         ('e', "The game's files are designed to live in your own private cloud space, not fill up your phone."), ('f', "If you game on your phone, this one's for you."),
         ('end', "The full video and the hand cam are both on my channel.")]
# what is shown for each stretch of words: (how many spoken words, the words as shown; *...* = the accent colour)
CH = dict(h=[(3, "A PHONE ISN'T"), (2, "SUPPOSED TO"), (2, "DO *THIS*")], a=[(2, "THIS GAME"), (2, "IS RUNNING"), (3, "ON AN *iPHONE*")], b=[(2, "AT AROUND"), (4, "*120*"), (1, "FRAMES"), (2, "A SECOND")],
          c=[(3, "AND IT WASN'T"), (2, "EVEN TRYING"), (1, "HARD"), (2, "IT USED"), (2, "LESS THAN"), (2, "*A QUARTER*"), (2, "OF ITS"), (2, "GRAPHICS POWER")],
          d=[(2, "*20 MINUTES*"), (1, "LATER"), (3, "THE PHONE WAS"), (1, "*COOLER*"), (2, "THAN WHEN"), (2, "IT STARTED")],
          e=[(2, "THE GAME'S"), (1, "FILES"), (2, "ARE DESIGNED"), (3, "TO LIVE IN"), (2, "YOUR OWN"), (1, "*PRIVATE*"), (2, "*CLOUD* SPACE"), (3, "NOT FILL UP"), (2, "YOUR PHONE")],
          f=[(3, "IF YOU GAME"), (3, "ON YOUR PHONE"), (2, "THIS ONE'S"), (2, "*FOR YOU*")], end=[(3, "THE FULL VIDEO"), (2, "AND THE"), (2, "HAND CAM"), (3, "ARE BOTH ON"), (2, "*MY CHANNEL*")])
# which of the six readings of each line: a clean one (every word right), a good score, and a pitch near the middle of all readings (about 140 Hz), so the voice does not jump between lines (table: tmp/zac_takes.json)
PICK = dict(h=5, a=5, b=6, c=6, d=5, e=1, f=6, end=4)
GAP = dict(h=.42, a=.20, b=.42, c=.42, d=.42, e=.60, f=.32, end=1.1); LEAD = .28
ACC = (110, 255, 96); INK = (255, 255, 255); CY = 1270; CX = 515; CAPW = 850          # words keep clear of the buttons down the right side of a Short

def rd(p, af=None): return np.frombuffer(subprocess.run(['ffmpeg', '-v', 'error', '-i', p] + (['-af', af] if af else []) + ['-f', 'f32le', '-ac', '1', '-ar', str(SR), '-'], capture_output=True).stdout, np.float32).astype(np.float64)
def wr(p, x):
    x = np.clip(x, -1, 1); x = x if x.ndim == 2 else np.stack([x, x], 1)
    with wave.open(p, 'wb') as w: w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes((x * 32767).astype('<i2').tobytes())

def wordsof(s):
    out = []
    for w in s.split():
        n = cap.norm(w); out += cap.NUM.get(n, [n]) if n else []
    return out
def same(text, heard):
    a = [n for n in (cap.norm(w) for w in text.split()) if n]; b = wordsof(heard); a2 = []
    for w in a: a2 += ['one'] if False else [w]
    fix = lambda L: ' '.join(L).replace('a hundred and twenty', 'one hundred and twenty').replace('cam are', 'camare').replace('camera', 'camare')
    return fix(a) == fix(b)

def plan():
    T = []
    for d in VOICEDIRS:
        if os.path.exists(d + '/takes.json'): T += [dict(t, dir=d) for t in json.load(open(d + '/takes.json')) if t['voice'].startswith(VPREF)]
    P = {}; t = LEAD; rows = []
    for l, text in LINES:
        c = [x for x in T if x['line'] == l and x['text'] == text and same(text, x['heard'])]
        if not c: raise SystemExit(f'no clean reading of line {l}')
        med = np.median([x['sec'] for x in c]); c = [x for x in c if .8 * med <= x['sec'] <= 1.22 * med] or c; sc_ = lambda x: x['utmos'] if isinstance(x.get('utmos'), (int, float)) else 0.0; b = max(c, key=sc_); b['utmos'] = sc_(b)
        if VPREF == 'or_zac' and l in PICK: b = [x for x in c if x['voice'] == 'or_zac%d' % PICK[l]][0]
        wt = cap.word_times(text, b['words'], b['sec']); P[l] = dict(file=b['dir'] + '/' + b['file'], t0=t, sec=b['sec'], words=[[w, t + a, t + z] for w, (a, z) in zip(text.split(), wt)], utmos=b['utmos'], take=b['voice'], of=len(c))
        rows.append(f"{l:4s} {b['voice']:9s} score {b['utmos']:.2f}  {b['sec']:.2f} s  from {len(c)} clean readings  starts {t:.2f}"); t += b['sec'] + GAP[l]
    P['_dur'] = round(t, 3); json.dump(P, open(HERE + '/plan.json', 'w'), indent=1); print('\n'.join(rows)); print('length', P['_dur'], ' mean score', round(float(np.mean([P[l]['utmos'] for l, _ in LINES])), 2))
    v = np.zeros(int(SR * P['_dur']) + SR)
    for l, _ in LINES:
        x = rd(P[l]['file']); x = x / (np.sqrt((x[np.abs(x) > .02] ** 2).mean()) + 1e-9) * .10; x = np.tanh(x / .9) * .9;          # every line at the same loudness
        i = int(P[l]['t0'] * SR); n = min(len(x), len(v) - i); f = int(.006 * SR); x[:f] *= np.linspace(0, 1, f); x[-f:] *= np.linspace(1, 0, f); v[i:i + n] += x[:n]
    wr(HERE + '/out/voice_raw.wav', v); return P

def load(): return json.load(open(HERE + '/plan.json'))

# ---------------------------------------------------------------- the timeline
def timeline(P):
    st = lambda l: P[l]['t0']; wd = lambda l, i: P[l]['words'][i][1]; D = P['_dur']
    T = dict(B1=0.0, B2=st('a') - .12, B3=st('c') - .12, B4=st('d') - .12, B5=st('e') - .12, B6=st('f') - .12, END=D)
    used = wd('c', 6); cool = wd('d', 6); endl = st('end')
    A = dict(B1=[(0, 0), (T['B2'], min(2.77, T['B2']))],
             B2=[(T['B2'], 0), (st('b') - .15, 2.0), (T['B3'], min(5.55, 2.0 + T['B3'] - st('b') + .15))],
             B3=[(T['B3'], 0), (used - .1, 2.0), (T['B4'], clamp(2.0 + T['B4'] - used + .1, 4.2, 5.35))],
             B4=[(T['B4'], 0), (cool - .3, 1.26), (T['B5'], clamp(1.26 + T['B5'] - cool + .3, 3.85, 4.75))],
             B5=[(T['B5'], 0), (T['B6'], clamp(T['B6'] - T['B5'], 6.05, 6.35))],
             B6=[(T['B6'], 0), (endl - .6, 3.6), (D, min(7.15, 3.6 + D - endl + .6))])
    return T, A
NFR = dict(B1=84, B2=168, B3=162, B4=144, B5=192, B6=216)
def scene_at(t, T):
    for k in ('B6', 'B5', 'B4', 'B3', 'B2', 'B1'):
        if t >= T[k]: return k
    return 'B1'
def warp(t, a):
    for (t0, s0), (t1, s1) in zip(a, a[1:]):
        if t <= t1: return s0 + (s1 - s0) * clamp((t - t0) / max(1e-6, t1 - t0))
    return a[-1][1]
@functools.lru_cache(maxsize=6)
def frame(k, i):
    p = f'{FIN}/{k}_{i:04d}.jpg'
    if os.path.exists(p): return cv2.imread(p)
    c = sorted(glob.glob(f'{HERE}/bp3/{k}_*.jpg') + glob.glob(f'{HERE}/bp2/{k}_*.jpg'), key=lambda f: abs(int(f[-8:-4]) - i))      # while the full pictures are still being made: the nearest small test picture
    return cv2.resize(cv2.imread(c[0]), (W, H), interpolation=cv2.INTER_CUBIC)

# ---------------------------------------------------------------- words on the picture
def chunks_of(P):
    out = []
    for l, text in LINES:
        ws = P[l]['words']; i = 0; n = sum(c[0] for c in CH[l]); assert n == len(ws), (l, n, len(ws))
        for k, (cnt, shown) in enumerate(CH[l]): out.append(dict(line=l, t0=ws[i][1], t1=ws[i + cnt - 1][2], shown=shown, last=k == len(CH[l]) - 1)); i += cnt
    for a, b in zip(out, out[1:]): a['off'] = b['t0'] - .05 if a['line'] == b['line'] else min(a['t1'] + .30, b['t0'] - .10)
    out[-1]['off'] = 1e9; return out
@functools.lru_cache(maxsize=256)
def capsprite(shown):
    parts = re.split(r'(\*[^*]+\*)', shown); sps = []; size = 98
    while True:
        big = 1.75 if (shown.startswith('*') and shown.endswith('*') and len(shown) <= 6) else 1.16          # a number on its own is the biggest thing said
        sps = [(text(p.strip('*').strip(), 'mont', int(size * (big if p.startswith('*') else 1)), ACC if p.startswith('*') else INK, stroke=max(8, size // 10), shadow=12, shadow_op=.55), p.startswith('*')) for p in parts if p.strip()]
        gap = size * .30; tw = sum(s.adv for s, _ in sps) + gap * (len(sps) - 1)
        if tw <= CAPW or size <= 60: break
        size -= 4
    return sps, gap, tw
def caption(dst, C, t):
    for c in C:
        t0 = c['t0'] - .06 if c['t0'] > .5 else -1
        if not (t0 <= t < c['off']): continue
        sps, gap, tw = capsprite(c['shown']); k = back(prog(t, t0, .17), 2.4); sc = lerp(.70, 1.0, k); op = prog(t, t0, .06); x = CX - tw * sc / 2; ra = max(s.asc for s, _ in sps)
        low = 26 if (c['shown'].startswith('*') and c['shown'].endswith('*') and len(c['shown']) <= 6) else 0
        for s, em in sps:
            yy = CY + low - ra * sc * .62 + (ra - s.asc) * sc; blit(dst, s, x + (s.dx + s.w / 2) * sc, yy + (s.dy + s.h / 2) * sc, op, sc, 'c'); x += (s.adv + gap) * sc
@functools.lru_cache(maxsize=8)
def pill(s, size=30):
    t_ = text(s, 'montb', size, (255, 255, 255)); w = int(t_.adv) + 86; h = size + 30; c = Canvas(w, h); c.rr((0, 0, w, h), h / 2, fill=(0, 0, 0), op=.42); c.ell((24, h / 2 - 8, 40, h / 2 + 8), fill=(255, 64, 64)); return c.sprite(), t_, w, h
def tag(dst, s, cy, op):
    if op <= 0: return
    bg, t_, w, h = pill(s); x = CX - w / 2; blit(dst, bg, x, cy - h / 2, op); put(dst, t_, x + 54, cy - t_.lh / 2 - 1, op)
NOTE = ["Measured in one 20-minute test: 119.6 frames a second on average,", "using 21 to 23% of the graphics power. In that test the game was", "drawn at 60% of the screen's resolution and scaled up. The clips", "shown were recorded at full resolution (85 to 120 frames a second)."]
@functools.lru_cache(maxsize=2)
def notesp():
    L = [text(s, 'med', 23, (255, 255, 255)) for s in NOTE]; w = int(max(s.adv for s in L)) + 44; h = 28 * len(L) + 24; c = Canvas(w, h); c.rr((0, 0, w, h), 18, fill=(0, 0, 0), op=.40); return c.sprite(), L, w, h
def note(dst, op):
    if op <= 0: return
    bg, L, w, h = notesp(); x = CX - w / 2; y = 1356; blit(dst, bg, x, y, op)
    for i, s in enumerate(L): put(dst, s, x + 22, y + 11 + i * 28, op)
@functools.lru_cache(maxsize=4)
def thumb(p, w=452):
    im = cv2.imread(p); h = int(w * 9 / 16); im = cv2.resize(im, (w, h), interpolation=cv2.INTER_AREA); b = 12; c = np.full((h + 2 * b, w + 2 * b, 3), 255, np.uint8); c[b:b + h, b:b + w] = im; m = rmask(w + 2 * b, h + 2 * b, 26); return Sp(c, m)
def cardtimes(P): w = P['end']['words']; return max(w[1][1] - .05, P['end']['t0'] + .25), w[5][1] - .05          # each video's card comes up as it is named
def endcards(dst, t, TC):
    for i, (p, lab, cx, rot) in enumerate((('/mnt/user-data/outputs/video/Thumbnail main.jpg', 'FULL VIDEO', 292, -3.5), ('/mnt/user-data/outputs/video/Thumbnail hand-cam.jpg', 'HAND CAM', 788, 3.5))):
        a = TC[i]
        if t < a: continue
        k = back(prog(t, a, .30), 2.0); sp = thumb(p); M = cv2.getRotationMatrix2D((sp.w / 2, sp.h / 2), rot, 1.0); cs = abs(M[0, 0]); sn = abs(M[0, 1]); nw = int(sp.w * cs + sp.h * sn) + 2; nh = int(sp.w * sn + sp.h * cs) + 2; M[0, 2] += nw / 2 - sp.w / 2; M[1, 2] += nh / 2 - sp.h / 2
        r = Sp(cv2.warpAffine(sp.bgr, M, (nw, nh), flags=cv2.INTER_LINEAR), cv2.warpAffine(sp.a, M, (nw, nh), flags=cv2.INTER_LINEAR)); sh = Sp(np.zeros_like(r.bgr), cv2.GaussianBlur(r.a, (0, 0), 14) * .38)
        cy = 850 + 6 * math.sin(t * 1.7 + i * 2); blit(dst, sh, cx + 6, cy + 16, prog(t, a, .1), lerp(.6, 1, k), 'c'); blit(dst, r, cx, cy, prog(t, a, .08), lerp(.6, 1, k), 'c')
        ls = text(lab, 'mont', 46, (255, 255, 255), stroke=6, shadow=8, shadow_op=.5); blit(dst, ls, cx, cy + 196, prog(t, a + .1, .12), 1, 'c')

@functools.lru_cache(maxsize=64)
def sticker(txt, size=124, rot=8.0):
    sp = text(txt, 'mont', size, ACC, stroke=13, shadow=12, shadow_op=.5); M = cv2.getRotationMatrix2D((sp.w / 2, sp.h / 2), rot, 1.0); cs = abs(M[0, 0]); sn = abs(M[0, 1]); nw = int(sp.w * cs + sp.h * sn) + 2; nh = int(sp.w * sn + sp.h * cs) + 2; M[0, 2] += nw / 2 - sp.w / 2; M[1, 2] += nh / 2 - sp.h / 2
    return Sp(cv2.warpAffine(sp.bgr, M, (nw, nh), flags=cv2.INTER_LINEAR), cv2.warpAffine(sp.a, M, (nw, nh), flags=cv2.INTER_LINEAR))
def picture(t, P, T, A, C):
    k = scene_at(t, T); s = warp(t, A[k]); i = int(clamp(round(s * 30), 0, NFR[k] - 1)); f = frame(k, i); z = 1 + .045 * (1 - eo(prog(t, T[k], .28))) if T[k] > 0 else 1
    if z > 1.0005: M = np.float32([[z, 0, W / 2 * (1 - z)], [0, z, 760 * (1 - z)]]); f = cv2.warpAffine(f, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    else: f = f.copy()
    tb = P['b']['t0']
    tag(f, 'REAL RECORDING FROM THE PHONE', 1392, min(prog(t, .95, .25), 1 - prog(t, tb - .35, .2)))
    note(f, min(prog(t, P['b']['words'][6][1] - .05, .25), 1 - prog(t, T['B5'] - .25, .2)))          # after the big 120 has gone, so the two never sit on each other
    if k == 'B6': endcards(f, t, cardtimes(P))
    if k == 'B4' and s >= .3:           # the minutes count up inside the ring as its marks light
        blit(f, sticker(f'{int(round(20 * clamp((s - .3) / 3.2)))} MIN', 96, -4.0), 540, 392, prog(s, .3, .15), lerp(.6, 1, back(prog(s, .3, .3), 2.2)) * (1 + .10 * pulse(s, 3.5, .3)), 'c')
    if k == 'B3' and s >= 2.1:          # the count beside the chip follows its lit cells
        n = int(round(23 * clamp((s - 2.1) / 1.6))); t3 = T['B3'] + (t - T['B3']); t_on = next(tt for tt in np.arange(T['B3'], T['B4'], 1 / 60) if warp(tt, A['B3']) >= 2.1)
        blit(f, sticker(f'{n}%'), 838, 640 + 4 * math.sin(t * 2.2), prog(t, t_on, .08), lerp(.6, 1, back(prog(t, t_on, .22), 2.2)) * (1 + .10 * pulse(s, 3.7, .3)), 'c')
    caption(f, C, t); return f

# ---------------------------------------------------------------- sound: the voice, and six short recorded sounds on things that are seen to happen
SF = '/home/claude/w/sfx/'; SF2 = '/home/claude/w/shorts/sfx2/'
def find(name):
    c = glob.glob(SF + '*' + name + '*') + glob.glob(SF2 + '*' + name + '*'); assert c, name; return sorted(c, key=len)[0]
def sound(P, T):
    v = rd(HERE + '/out/voice_raw.wav', 'highpass=f=75,acompressor=threshold=-22dB:ratio=2.2:attack=6:release=140:makeup=1.5'); n = int(SR * P['_dur']) + 1; v = np.pad(v, (0, max(0, n - len(v))))[:n]; vr = np.sqrt((v[np.abs(v) > .02] ** 2).mean())
    F = np.zeros(n); L = []
    def put_(t, name, db, af=None, fade=None):          # db: the sound's level against the voice's; and never louder than 10 dB under the voice's own peaks
        x = rd(find(name), af); x = x / (np.abs(x).max() + 1e-9)
        if fade: m = int(fade * SR); x = x[:max(m, 1) * 4 if False else len(x)]; x[-m:] *= np.linspace(1, 0, m) ** 2
        r = np.sqrt((x[np.abs(x) > .05] ** 2).mean()); g = min(vr * 10 ** (db / 20) / r, np.abs(v).max() * 10 ** (-10 / 20)); i = int(t * SR); x = x[:max(0, n - i)] * g; F[i:i + len(x)] += x; L.append((round(t, 2), os.path.basename(find(name))[-28:], db, round(len(x) / SR, 2)))
    put_(.04, 'swish-8.', -9)                                         # the phone tumbling in
    put_(P['b']['t0'] - .17, 'plop_02', -10)                           # the frames jump out round the phone
    put_(P['d']['words'][6][1] - .42, 'sfx100v2_air_02', -15, 'lowpass=f=6500', fade=.25)      # the cool colour spreading
    put_(P['e']['t0'] + P['e']['sec'] + .16, 'rpg-sfx-lock_03', -9)    # the lock, once the files are in the cloud
    tc = cardtimes(P); put_(tc[0], 'interface2', -12); put_(tc[1], 'interface3', -12)      # the two videos appear
    m = v + F; wr(HERE + '/out/mix_raw.wav', m); json.dump(L, open(HERE + '/out/sounds.json', 'w'))
    r = subprocess.run(['ffmpeg', '-v', 'info', '-i', HERE + '/out/mix_raw.wav', '-af', 'loudnorm=I=-14:TP=-1.5:LRA=11:print_format=json', '-f', 'null', '-'], capture_output=True, text=True).stderr; j = json.loads(r[r.rindex('{'):r.rindex('}') + 1])
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', HERE + '/out/mix_raw.wav', '-af', f"loudnorm=I=-14:TP=-1.5:LRA=11:measured_I={j['input_i']}:measured_TP={j['input_tp']}:measured_LRA={j['input_lra']}:measured_thresh={j['input_thresh']}:offset={j['target_offset']}:linear=true", '-ar', str(SR), HERE + '/out/mix.wav'], check=True)
    print('sounds', L); print('voice level', round(20 * math.log10(vr), 1), 'dB; loudest effect vs voice peak', round(20 * math.log10(np.abs(F).max() / np.abs(v).max()), 1), 'dB; before levelling', j['input_i'], 'LUFS')

if __name__ == '__main__':
    mode = sys.argv[1]
    if mode == 'plan': plan(); sys.exit()
    P = load(); T, A = timeline(P); C = chunks_of(P)
    if mode == 'sheet':
        ts = [float(x) for x in sys.argv[2:]] or [c['t0'] + .25 for c in C][::3]; ims = [cv2.resize(picture(t, P, T, A, C), (432, 768), interpolation=cv2.INTER_AREA) for t in ts]
        rows = [np.hstack(ims[i:i + 6] + [np.zeros_like(ims[0])] * (6 - len(ims[i:i + 6]))) for i in range(0, len(ims), 6)]; cv2.imwrite(HERE + '/tmp/sheet.jpg', np.vstack(rows), [1, 88]); print(len(ims), 'frames at', [round(t, 2) for t in ts]); print({k: round(v, 2) for k, v in T.items()})
    if mode == 'one': cv2.imwrite(HERE + f'/tmp/one.jpg', picture(float(sys.argv[2]), P, T, A, C), [1, 92])
    if mode == 'sound': sound(P, T)
    if mode == 'render':
        o = Out(HERE + '/out/short.mp4'); N = int(round(P['_dur'] * FPS))
        for n in range(N): o.write(picture(n / FPS, P, T, A, C))
        print('video', o.close(), N, 'frames'); sound(P, T)
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', HERE + '/out/short.mp4', '-i', HERE + '/out/mix.wav', '-map', '0:v', '-map', '1:a', '-c:v', 'copy', '-c:a', 'aac', '-b:a', '192k', '-shortest', '-movflags', '+faststart', HERE + '/out/final.part.mp4'], check=True); os.replace(HERE + '/out/final.part.mp4', HERE + '/out/final.mp4'); print('made', HERE + '/out/final.mp4')
