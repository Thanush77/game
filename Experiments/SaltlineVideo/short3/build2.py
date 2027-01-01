# The bright Short, second version (1 Jan, after "make it more amazing"): livelier lines and voice, things happening in every scene,
# each word coming up as it is said, key words big, one scene opening into the next through a ring.
#   python3 build2.py plan | sheet [times] | one T | sound | render
import sys, os, json, glob, math, subprocess, wave, re, functools, numpy as np, cv2
sys.path.insert(0, '/home/claude/w/shorts')
from eng import *
import cap
HERE = '/home/claude/w/shorts3'; FIN = HERE + '/fin2'; SR = 48000; OUT = HERE + '/out2'; os.makedirs(OUT, exist_ok=True); os.makedirs(HERE + '/tmp', exist_ok=True)
LINES = [('h', "No console. No gaming PC. Just an iPhone!"), ('a', "And it ran this game at around a hundred and twenty frames a second!"),
         ('c', "It barely broke a sweat! It used less than a quarter of its graphics power."), ('d', "Twenty minutes later, the phone was cooler than when it started. Cooler!"),
         ('e', "And the game's files are designed to live in your own private cloud space. Not on your phone!"), ('f', "So if you game on your phone, this one is for you!"),
         ('end', "The full video and the hand cam are both on my channel.")]
# what is shown: for each line a list of groups; a group is one or two rows; *...* = the accent colour; a row starting with ! is the big one; ~N = N spoken words with nothing shown (the 3D 120 is the word there)
CH = dict(h=[["NO CONSOLE"], ["NO GAMING PC"], ["JUST AN", "!*iPHONE*"]], a=[["AND IT RAN", "THIS GAME"], ["AT AROUND ~4"], ["FRAMES", "A SECOND"]],
          c=[["IT BARELY", "BROKE A SWEAT"], ["IT USED"], ["LESS THAN", "!*A QUARTER*"], ["OF ITS", "GRAPHICS POWER"]],
          d=[["*20 MINUTES*", "LATER"], ["THE PHONE WAS"], ["!*COOLER*"], ["THAN WHEN", "IT STARTED"], ["!*COOLER!*"]],
          e=[["AND THE", "GAME'S FILES"], ["ARE DESIGNED", "TO LIVE IN"], ["YOUR OWN"], ["*PRIVATE CLOUD*", "SPACE"], ["NOT ON", "!YOUR PHONE"]],
          f=[["SO IF", "YOU GAME"], ["ON YOUR PHONE"], ["THIS ONE IS"], ["!*FOR YOU!*"]], end=[["THE FULL VIDEO"], ["AND THE", "HAND CAM"], ["ARE BOTH ON"], ["!*MY CHANNEL*"]])
TEMPO = float(os.environ.get('TEMPO', '1'))          # the chosen voice talks very fast; a little slower, same pitch, so every word lands
GAP = dict(h=.30, a=.38, c=.38, d=.40, e=.42, f=.50, end=1.3); LEAD = .25
ACC = (110, 255, 96); INK = (255, 255, 255); CX = 515; CAPW = 850; CAPTOP = 1150; NFR = dict(B1=108, B2=144, B3=174, B4=168, B5=192, B6=216); ORDER = ['B1', 'B2', 'B3', 'B4', 'B5', 'B6']

def rd(p, af=None): return np.frombuffer(subprocess.run(['ffmpeg', '-v', 'error', '-i', p] + (['-af', af] if af else []) + ['-f', 'f32le', '-ac', '1', '-ar', str(SR), '-'], capture_output=True).stdout, np.float32).astype(np.float64)
def wr(p, x):
    x = np.clip(x, -1, 1); x = x if x.ndim == 2 else np.stack([x, x], 1)
    with wave.open(p, 'wb') as w: w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes((x * 32767).astype('<i2').tobytes())

def plan(pick):
    """pick: {line: take dict from voice2's table}. Lays the readings one after another and writes plan.json and the raw voice."""
    P = {}; t = LEAD; rows = []
    for l, text in LINES:
        b = dict(pick[l]); b['sec'] = b['sec'] / TEMPO; b['words'] = [[w_, a_ / TEMPO, z_ / TEMPO] for w_, a_, z_ in b['words']]; wt = cap.word_times(text, b['words'], b['sec']); P[l] = dict(file=b['dir'] + '/' + b['file'], t0=t, sec=b['sec'], words=[[w, t + a, t + z] for w, (a, z) in zip(text.split(), wt)], utmos=b['utmos'], take=b['voice'], p=b['p'])
        rows.append(f"{l:4s} {b['voice']:10s} natural {b['utmos']:.2f}  pitch {b['p']:.0f} Hz  {b['sec']:.2f} s  starts {t:.2f}"); t += b['sec'] + GAP[l]
    P['_dur'] = round(t, 3); json.dump(P, open(HERE + '/plan2.json', 'w'), indent=1); print('\n'.join(rows)); print('length', P['_dur'], ' mean natural', round(float(np.mean([P[l]['utmos'] for l, _ in LINES])), 2))
    v = np.zeros(int(SR * P['_dur']) + SR)
    for l, _ in LINES:
        x = rd(P[l]['file'], f'atempo={TEMPO}' if TEMPO != 1 else None); x = x / (np.sqrt((x[np.abs(x) > .02] ** 2).mean()) + 1e-9) * .10; x = np.tanh(x / .9) * .9; i = int(P[l]['t0'] * SR); n = min(len(x), len(v) - i); f = int(.006 * SR); x[:f] *= np.linspace(0, 1, f); x[-f:] *= np.linspace(1, 0, f); v[i:i + n] += x[:n]
    wr(OUT + '/voice_raw.wav', v); return P
def load(): return json.load(open(HERE + '/plan2.json'))

# ---------------------------------------------------------------- the timeline: which scene, and where in it, at each moment
def timeline(P):
    st = lambda l: P[l]['t0']; w = lambda l, i: P[l]['words'][i][1]; we = lambda l, i: P[l]['words'][i][2]; D = P['_dur']
    T = dict(B1=0.0, B2=st('a') - .10, B3=st('c') - .10, B4=st('d') - .10, B5=st('e') - .10, B6=st('f') - .10, END=D)
    def A_(k, pts, cap_):
        out = [(T[k], 0.0)]
        for t_, s_ in pts: out.append((max(t_, out[-1][0] + .12), s_))          # never backwards, never in no time
        tn = T[ORDER[ORDER.index(k) + 1]] if k != 'B6' else D; out.append((max(tn, out[-1][0] + .05), min(cap_, out[-1][1] + max(0, tn - out[-1][0])))); return out
    A = dict(B1=A_('B1', [(w('h', 2) - .10, .95), (w('h', 5) - .08, 1.9), (w('h', 7) + .12, 2.5)], 3.55),            # the controller goes on the second "No", the PC on "Just", the phone lands on "iPhone"
             B2=A_('B2', [(w('a', 5) - .05, 1.8), (w('a', 7), 2.2)], 4.75),                                            # back on "at", the 120 drops on "a hundred"
             B3=A_('B3', [(w('c', 5) - .15, 2.0), (w('c', 11) - .10, 3.75)], 5.75),                                    # in close on "It used", back out on "of its"
             B4=A_('B4', [(w('d', 6) - .12, 2.2), (w('d', 11) - .10, 4.3)], 5.55),                                     # the cool wave on "cooler", and again on the second
             B5=A_('B5', [(we('e', 13) + .05, 4.3), (w('e', 14) - .10, 4.95)], 6.35),                                  # the lock shuts after "space", down to the phone on "Not"
             B6=A_('B6', [(w('f', 7) - .05, 1.45), (w('f', 11), 2.3), (w('f', 11) + .6, 2.9)], 7.15))                  # lands on "this", paper on "you", then lifts away
    return T, A
def scene_at(t, T):
    for k in reversed(ORDER):
        if t >= T[k]: return k
    return 'B1'
def warp(t, a):
    if t <= a[0][0]: return a[0][1]
    for (t0, s0), (t1, s1) in zip(a, a[1:]):
        if t <= t1: return s0 + (s1 - s0) * clamp((t - t0) / max(1e-6, t1 - t0))
    return a[-1][1]
def when(k, s, T, A):          # the moment scene k reaches its own time s
    for t in np.arange(A[k][0][0], A[k][-1][0] + 1e-6, 1 / 120):
        if warp(t, A[k]) >= s: return float(t)
    return float(A[k][-1][0])
@functools.lru_cache(maxsize=8)
def frame(k, i):
    p = f'{FIN}/{k}_{i:04d}.jpg'
    if os.path.exists(p): return cv2.imread(p)
    c = sorted(glob.glob(f'{HERE}/cp1/{k}_*.jpg'), key=lambda f: abs(int(f[-8:-4]) - i)); return cv2.resize(cv2.imread(c[0]), (W, H), interpolation=cv2.INTER_CUBIC)          # until the full pictures are here: the nearest small test picture
def scene_frame(k, t, A): return frame(k, int(clamp(round(warp(t, A[k]) * 30), 0, NFR[k] - 1)))

# ---------------------------------------------------------------- words on the picture: each word comes up as it is said
def groups_of(P):
    out = []
    for l, text in LINES:
        ws = P[l]['words']; i = 0
        for gi, rows in enumerate(CH[l]):
            g = dict(line=l, rows=[], last=gi == len(CH[l]) - 1); t0 = None; t1 = None
            for r in rows:
                big = r.startswith('!'); r = r.lstrip('!'); row = []; acc = False
                for tok in r.split():
                    if tok.startswith('~'): n = int(tok[1:]); t1 = ws[i + n - 1][2]; i += n; continue
                    if tok.startswith('*'): acc = True
                    s_ = tok.strip('*'); row.append(dict(s=s_, acc=acc, t0=ws[i][1], t1=ws[i][2])); t0 = ws[i][1] if t0 is None else t0; t1 = ws[i][2]; i += 1
                    if tok.endswith('*'): acc = False
                g['rows'].append(dict(big=big, words=row))
            g['t0'] = t0; g['t1'] = t1; out.append(g)
        assert i == len(ws), (l, i, len(ws))
    for a, b in zip(out, out[1:]): a['off'] = b['t0'] - .05 if a['line'] == b['line'] else min(a['t1'] + .32, b['t0'] - .08)
    out[-1]['off'] = 1e9; return out
@functools.lru_cache(maxsize=512)
def wsprite(s, size, acc): return text(s, 'mont', size, ACC if acc else INK, stroke=max(8, size // 10)), text(s, 'mont', size, (0, 0, 0), stroke=max(8, size // 10))
def layout(gkey, rows):          # where every word of a group sits (worked out once, so words never move as others arrive)
    out = []; y = 0
    for big, words in rows:
        size = 132 if big else 92
        while True:
            sps = [wsprite(s, int(size * (1.0 if big or not acc else 1.08)), acc) for s, acc in words]; gap = size * .28; tw = sum(a.adv for a, _ in sps) + gap * (len(sps) - 1)
            if tw <= CAPW or size <= 56: break
            size -= 4
        x = -tw / 2; asc = max(a.asc for a, _ in sps)
        for (a, b), (s, acc) in zip(sps, words): out.append((a, b, x, y + (asc - a.asc), size)); x += a.adv + gap
        y += size * 1.13
    return out, y
_LC = {}
def caption(dst, G, t):
    for gi, g in enumerate(G):
        if not (g['t0'] - .08 <= t < g['off']) and not (gi == 0 and t < g['off']): continue
        if gi not in _LC: _LC[gi] = layout(gi, tuple((r['big'], tuple((w['s'], w['acc']) for w in r['words'])) for r in g['rows']))
        L, hb = _LC[gi]; y0 = CAPTOP + max(0, (236 - hb) / 2) * .55; words = [w for r in g['rows'] for w in r['words']]; shake = g['line'] == 'd' and g['last']
        for (a, b, x, y, size), w in zip(L, words):
            tw_ = -1 if (gi == 0 and w is words[0]) else w['t0'] - .05
            if t < tw_: continue
            k = back(prog(t, tw_, .16), 2.6); sc = lerp(.55, 1.0, k); op = prog(t, tw_, .05); jx = 7 * math.sin(t * 46) * (1 - prog(t, tw_, .45)) if shake else 0
            cx = CX + x + (a.dx + a.w / 2) + jx; cy = y0 + y + (a.dy + a.h / 2)
            blit(dst, b, cx, cy + size * .075, op * .9, sc, 'c'); blit(dst, a, cx, cy, op, sc, 'c')
@functools.lru_cache(maxsize=8)
def pill(s, size=30):
    t_ = text(s, 'montb', size, (255, 255, 255)); w = int(t_.adv) + 86; h = size + 30; c = Canvas(w, h); c.rr((0, 0, w, h), h / 2, fill=(0, 0, 0), op=.42); c.ell((24, h / 2 - 8, 40, h / 2 + 8), fill=(255, 64, 64)); return c.sprite(), t_, w, h
def tag(dst, s, cy, op):
    if op <= 0: return
    bg, t_, w, h = pill(s); x = CX - w / 2; blit(dst, bg, x, cy - h / 2, op); put(dst, t_, x + 54, cy - t_.lh / 2 - 1, op)
NOTE = ["Measured in one 20-minute test: 119.6 frames a second on average, using", "21 to 23% of the graphics power. In that test the game was drawn at 60% of", "the screen's resolution and scaled up. Clips shown: full resolution, 85 to 120 fps."]
@functools.lru_cache(maxsize=2)
def notesp():
    L = [text(s, 'med', 22, (255, 255, 255)) for s in NOTE]; w = int(max(s.adv for s in L)) + 40; h = 27 * len(L) + 20; c = Canvas(w, h); c.rr((0, 0, w, h), 16, fill=(0, 0, 0), op=.40); return c.sprite(), L, w, h
def note(dst, op):
    if op <= 0: return
    bg, L, w, h = notesp(); x = CX - w / 2; y = 1412; blit(dst, bg, x, y, op)
    for i, s in enumerate(L): put(dst, s, x + 20, y + 9 + i * 27, op)
@functools.lru_cache(maxsize=4)
def thumb(p, w=452):
    im = cv2.imread(p); h = int(w * 9 / 16); im = cv2.resize(im, (w, h), interpolation=cv2.INTER_AREA); b = 12; c = np.full((h + 2 * b, w + 2 * b, 3), 255, np.uint8); c[b:b + h, b:b + w] = im; return Sp(c, rmask(w + 2 * b, h + 2 * b, 26))
def rot(sp, deg):
    M = cv2.getRotationMatrix2D((sp.w / 2, sp.h / 2), deg, 1.0); cs = abs(M[0, 0]); sn = abs(M[0, 1]); nw = int(sp.w * cs + sp.h * sn) + 2; nh = int(sp.w * sn + sp.h * cs) + 2; M[0, 2] += nw / 2 - sp.w / 2; M[1, 2] += nh / 2 - sp.h / 2
    return Sp(cv2.warpAffine(sp.bgr, M, (nw, nh), flags=cv2.INTER_LINEAR), cv2.warpAffine(sp.a, M, (nw, nh), flags=cv2.INTER_LINEAR))
@functools.lru_cache(maxsize=4)
def cardsp(p, deg): r = rot(thumb(p), deg); return r, Sp(np.zeros_like(r.bgr), cv2.GaussianBlur(r.a, (0, 0), 14) * .38)
def endcards(dst, t, TC):
    for i, (p, lab, cx, deg) in enumerate((('/mnt/user-data/outputs/video/Thumbnail main.jpg', 'FULL VIDEO', 292, -3.5), ('/mnt/user-data/outputs/video/Thumbnail hand-cam.jpg', 'HAND CAM', 788, 3.5))):
        a = TC[i]
        if t < a: continue
        k = back(prog(t, a, .30), 2.0); r, sh = cardsp(p, deg); cy = 850 + 6 * math.sin(t * 1.7 + i * 2); blit(dst, sh, cx + 6, cy + 16, prog(t, a, .1), lerp(.6, 1, k), 'c'); blit(dst, r, cx, cy, prog(t, a, .08), lerp(.6, 1, k), 'c')
        ls = text(lab, 'mont', 46, (255, 255, 255), stroke=6, shadow=8, shadow_op=.5); blit(dst, ls, cx, cy + 196, prog(t, a + .1, .12), 1, 'c')
@functools.lru_cache(maxsize=64)
def sticker(txt, size=124, deg=8.0): return rot(text(txt, 'mont', size, ACC, stroke=13, shadow=12, shadow_op=.5), deg)
def cardtimes(P, T, A): w = P['end']['words']; a = max(w[1][1] - .05, when('B6', 3.72, T, A)); return a, max(w[5][1] - .05, a + .25)

def picture(t, P, T, A, G, EV):
    k = scene_at(t, T); f = scene_frame(k, t, A); s = warp(t, A[k])
    if k != 'B1' and t < T[k] + .16:          # one scene opens into the next through a growing ring
        g = scene_frame(ORDER[ORDER.index(k) - 1], t, A); u = (t - T[k]) / .16; r = int(30 + 1350 * u ** 1.6); m = np.zeros((H, W), np.uint8); cv2.circle(m, (540, 760), r, 255, -1, cv2.LINE_AA); f = np.where(m[..., None] > 127, f, g); cv2.circle(f, (540, 760), r, (255, 255, 255), 20, cv2.LINE_AA)
    else: f = f.copy()
    tag(f, 'REAL RECORDING FROM THE PHONE', 1440, min(prog(t, EV['land'] + .25, .25), 1 - prog(t, EV['back2'] - .1, .2)))
    note(f, min(prog(t, EV['num'] + .45, .25), 1 - prog(t, T['B5'] - .25, .2)))
    if k == 'B3' and s >= 4.15: blit(f, sticker('23%'), 838, 585 + 4 * math.sin(t * 2.2), prog(t, EV['pct'], .08), lerp(.5, 1, back(prog(t, EV['pct'], .24), 2.4)), 'c')
    if k == 'B4' and s >= .45: blit(f, sticker(f'{int(round(20 * clamp((s - .35) / 1.35)))} MIN', 96, -4.0), 540, 392, prog(s, .45, .15), lerp(.6, 1, back(prog(s, .45, .3), 2.2)) * (1 + .10 * pulse(s, 1.7, .3)), 'c')
    if k == 'B6': endcards(f, t, EV['cards'])
    caption(f, G, t); return f
def events(P, T, A): return dict(fl1=when('B1', .85, T, A), fl2=when('B1', 1.9, T, A), land=when('B1', 2.5, T, A), back2=when('B2', 1.8, T, A), num=when('B2', 2.6, T, A), pct=when('B3', 4.15, T, A), wave=when('B4', 2.2, T, A), wave2=when('B4', 4.3, T, A), lock=when('B5', 4.3, T, A), paper=when('B6', 2.3, T, A), cards=cardtimes(P, T, A))

# ---------------------------------------------------------------- sound: the voice, and short recorded sounds on things that are seen to happen. No music.
SF = '/home/claude/w/sfx/'; SF2 = '/home/claude/w/shorts/sfx2/'
def find(name):
    c = glob.glob(SF + '*' + name + '*') + glob.glob(SF2 + '*' + name + '*'); assert c, name; return sorted(c, key=len)[0]
def sound(P, EV):
    v = rd(OUT + '/voice_raw.wav', 'highpass=f=75,acompressor=threshold=-22dB:ratio=2.2:attack=6:release=140:makeup=1.5'); n = int(SR * P['_dur']) + 1; v = np.pad(v, (0, max(0, n - len(v))))[:n]; vr = np.sqrt((v[np.abs(v) > .02] ** 2).mean())
    F = np.zeros(n); L = []
    def put_(t, name, db, af=None, fade=None):          # db: the sound's level against the voice's; and never louder than 10 dB under the voice's own peaks
        x = rd(find(name), af); x = x / (np.abs(x).max() + 1e-9)
        if fade: m = int(fade * SR); x[-m:] *= np.linspace(1, 0, m) ** 2
        r = np.sqrt((x[np.abs(x) > .05] ** 2).mean()); g = min(vr * 10 ** (db / 20) / r, np.abs(v).max() * 10 ** (-10 / 20)); i = int(max(0, t) * SR); x = x[:max(0, n - i)] * g; F[i:i + len(x)] += x; L.append((round(t, 2), os.path.basename(find(name))[-24:], db))
    put_(EV['fl1'] - .03, 'swish-8.', -10); put_(EV['fl2'] - .03, 'swish-3.', -10); put_(EV['land'] - .02, 'plop_02', -9)          # the controller and the PC knocked away; the phone lands
    put_(EV['num'] - .03, 'rollover6', -10)                                                                                       # the 120 lands
    put_(EV['wave'] - .05, 'sfx100v2_air_02', -15, 'lowpass=f=6500', fade=.25)                                                    # the cool wave
    put_(EV['lock'], 'rpg-sfx-lock_03', -9)                                                                                       # the lock shuts
    put_(EV['paper'] - .02, 'pack-bubble.', -11)                                                                                  # paper flies
    put_(EV['cards'][0], 'interface2', -12); put_(EV['cards'][1], 'interface3', -12)                                              # the two videos
    m = v + F; wr(OUT + '/mix_raw.wav', m); json.dump(L, open(OUT + '/sounds.json', 'w'))
    r = subprocess.run(['ffmpeg', '-v', 'info', '-i', OUT + '/mix_raw.wav', '-af', 'loudnorm=I=-14:TP=-1.5:LRA=11:print_format=json', '-f', 'null', '-'], capture_output=True, text=True).stderr; j = json.loads(r[r.rindex('{'):r.rindex('}') + 1])
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', OUT + '/mix_raw.wav', '-af', f"loudnorm=I=-14:TP=-1.5:LRA=11:measured_I={j['input_i']}:measured_TP={j['input_tp']}:measured_LRA={j['input_lra']}:measured_thresh={j['input_thresh']}:offset={j['target_offset']}:linear=true", '-ar', str(SR), OUT + '/mix.wav'], check=True)
    print('sounds', L); print('voice level', round(20 * math.log10(vr), 1), 'dB; loudest effect vs voice peak', round(20 * math.log10(np.abs(F).max() / np.abs(v).max()), 1), 'dB; before levelling', j['input_i'], 'LUFS')

if __name__ == "__main__" and sys.argv[1] != "none":
    mode = sys.argv[1]; P = load(); T, A = timeline(P); G = groups_of(P); EV = events(P, T, A)
    if mode == 'sheet':
        ts = [float(x) for x in sys.argv[2:]] or [g['t0'] + .3 for g in G][::2]; ims = [cv2.resize(picture(t, P, T, A, G, EV), (432, 768), interpolation=cv2.INTER_AREA) for t in ts]
        rows = [np.hstack(ims[i:i + 6] + [np.zeros_like(ims[0])] * (6 - len(ims[i:i + 6]))) for i in range(0, len(ims), 6)]; cv2.imwrite(HERE + '/tmp/sheet2.jpg', np.vstack(rows), [1, 88]); print(len(ims), 'frames at', [round(t, 2) for t in ts]); print({k: round(v, 2) for k, v in T.items()}); print({k: (round(v, 2) if not isinstance(v, tuple) else [round(x, 2) for x in v]) for k, v in EV.items()})
    if mode == 'one': cv2.imwrite(HERE + '/tmp/one2.jpg', picture(float(sys.argv[2]), P, T, A, G, EV), [1, 92])
    if mode == 'sound': sound(P, EV)
    if mode == 'render':
        o = Out(OUT + '/short.mp4'); N = int(round(P['_dur'] * FPS))
        for n in range(N): o.write(picture(n / FPS, P, T, A, G, EV))
        print('video', o.close(), N, 'frames'); sound(P, EV)
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', OUT + '/short.mp4', '-i', OUT + '/mix.wav', '-map', '0:v', '-map', '1:a', '-c:v', 'copy', '-c:a', 'aac', '-b:a', '192k', '-shortest', '-movflags', '+faststart', OUT + '/final.part.mp4'], check=True); os.replace(OUT + '/final.part.mp4', OUT + '/final.mp4'); print('made', OUT + '/final.mp4')
