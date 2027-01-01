# The 60-second Short (1 Jan, 19:51: voice 4 = Kokoro liam; lines p1..p10 in the film's register), black studio look. Clean words; one colour (amber); ice blue only for "cooler".
#   python3 build4.py plan | sheet [times] | one T | sound | render        (plan = lays the voice out on the scenes -> plan3.json, out5/voice_raw.wav)
import sys, os, json, glob, math, subprocess, wave, re, functools, numpy as np, cv2
sys.path.insert(0, '/home/claude/w/shorts')
from eng import *
import cap
HERE = '/home/claude/w/shorts3'; FIN = HERE + '/fin3'; PREV = HERE + '/kp2'; SR = 48000; OUT = HERE + '/out5'; os.makedirs(OUT, exist_ok=True); os.makedirs(HERE + '/tmp', exist_ok=True)
LINES = [('p1', "The game on this screen is running on an iPhone."), ('p2', "Games that look like this are normally built for far more powerful machines."),
         ('p3', "But the picture is not the story. The story is how little the phone needed to draw it."), ('p4', "Around one hundred and twenty frames per second."),
         ('p5', "Less than a quarter of its graphics power."), ('p6', "And after twenty minutes, a phone cooler than when it started."),
         ('p7', "The game's files are designed to live in your own private cloud space, rather than fill your phone."), ('p8', "This was never about a single game."),
         ('p9', "It is about what gaming on a phone can become."), ('p10', "To everyone who plays on their phone: this one is yours."), ('end', "The full video and the hand cam are both on my channel.")]
# what is shown: groups of one or two rows. A row starting with ! is the key row (big, amber), with + a strong row (bigger, white), with ^ the key row in ice blue. ~N = N spoken words with nothing shown.
CH = dict(p1=[["The game on this screen"], ["is running on an", "!iPHONE"]], p2=[["Games that look like this"], ["are normally built for"], ["+far more powerful", "+machines."]],
          p3=[["But the picture", "+is not the story."], ["The story is"], ["!HOW LITTLE"], ["the phone needed", "to draw it."]], p4=[["Around ~7"]],
          p5=[["Less than", "!A QUARTER"], ["of its graphics power."]], p6=[["And after", "!20 MINUTES"], ["a phone", "^COOLER"], ["than when it started."]],
          p7=[["The game's files"], ["are designed to live in"], ["your own"], ["!PRIVATE CLOUD", "space,"], ["rather than", "+fill your phone."]],
          p8=[["This was never about"], ["+a single game."]], p9=[["It is about what"], ["gaming on a phone"], ["!CAN BECOME"]],
          p10=[["To everyone who plays", "on their phone:"], ["this one is", "!YOURS"]], end=[["The full video"], ["and the hand cam"], ["are both on", "!MY CHANNEL"]])
AMB = (255, 176, 80); ICE = (130, 200, 255); INK = (255, 255, 255); GREY = (196, 198, 204); CX = 515; CAPW = 850; CAPTOP = 1165
ORDER = ['K0', 'K7', 'K9A', 'K9B', 'K1C', 'K2', 'K3', 'K4', 'K5', 'K8', 'K6']; NFR = dict(K0=150, K7=135, K9A=90, K9B=102, K1C=43, K2=133, K3=165, K4=168, K5=192, K8=233, K6=215)
# each scene: how long it is on, and where in its own time it starts. Every scene plays at its own speed (no stretching); the last one holds its last picture under the two videos.
DUR = dict(K0=5.0, K7=4.5, K9A=3.0, K9B=3.4, K1C=1.4, K2=3.6, K3=5.0, K4=4.8, K5=6.2, K8=7.8, K6=10.8); S0 = dict(K2=.8, K3=.45)
# each line: the scene it is said over, and how long after that scene starts. p3 is two sentences: the second is laid on the next scene.
SAY = dict(p1=('K0', .45), p2=('K7', .35), p3=('K9A', .50), p3b=('K9B', .40), p4=('K2', .60), p5=('K3', 1.80), p6=('K4', .45), p7=('K5', .35), p8=('K8', .45), p9=('K8', 3.95), p10=('K6', .35), end=('K6', 4.10))
SHADE = dict(K9A=.55, K9B=.62)          # the two close shots have bright metal behind the words
VOICE = 'kk_liams'; CUT3 = 1.73; TWT = (1.9, 2.4, 2.9)          # TWT: when the three towers' lights come on in K7          # voice 4 of the test. p3 is cut in the silence between its two sentences

def rd(p, af=None): return np.frombuffer(subprocess.run(['ffmpeg', '-v', 'error', '-i', p] + (['-af', af] if af else []) + ['-f', 'f32le', '-ac', '1', '-ar', str(SR), '-'], capture_output=True).stdout, np.float32).astype(np.float64)
def wr(p, x):
    x = np.clip(x, -1, 1); x = x if x.ndim == 2 else np.stack([x, x], 1)
    with wave.open(p, 'wb') as w: w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes((x * 32767).astype('<i2').tobytes())
def load(): return json.load(open(HERE + '/plan3.json'))
def starts(): T = {}; t = 0.0; [(T.__setitem__(k, t), t := t + DUR[k]) for k in ORDER]; T['END'] = t; return T
def plan():          # the chosen voice's readings, laid where the scenes want them; the words' own times come with them
    V = json.load(open(HERE + '/tmp/v3_takes.json'))['V'][VOICE]; R = {r['line']: r for r in V}; T = starts(); P = {'_dur': T['END']}; v = np.zeros(int(T['END'] * SR) + SR)
    def lay(x, t):
        x = x / (np.sqrt((x[np.abs(x) > .02] ** 2).mean()) + 1e-9) * .10; x = np.tanh(x / .9) * .9; f = int(.006 * SR); x[:f] *= np.linspace(0, 1, f); x[-f:] *= np.linspace(1, 0, f); i = int(t * SR); v[i:i + len(x)] += x
    for l, text_ in LINES:
        r = R[l]; assert r['ok'], (l, r['heard']); wt = cap.word_times(text_, r['words'], r['sec']); x = rd(r['dir'] + '/' + r['file']); k, o = SAY[l]; t = T[k] + o
        if l == 'p3':
            n = int(CUT3 * SR); assert np.abs(x[n - 2400:n + 2400]).max() < .02, 'p3 is not silent at the cut'; lay(x[:n], t); k2, o2 = SAY['p3b']; t2 = T[k2] + o2; lay(x[n:], t2); ws = [[w, (t + a, t + z) if a < CUT3 else (t2 + a - CUT3, t2 + z - CUT3)] for w, (a, z) in zip(text_.split(), wt)]; ws = [[w, a, z] for w, (a, z) in ws]
        else: lay(x, t); ws = [[w, t + a, t + z] for w, (a, z) in zip(text_.split(), wt)]
        P[l] = dict(file=r['dir'] + '/' + r['file'], t0=t, sec=r['sec'], words=ws, utmos=r['utmos'], take=r['voice'])
    wr(OUT + '/voice_raw.wav', v[:int(T['END'] * SR)]); json.dump(P, open(HERE + '/plan3.json', 'w'), indent=1); print('length', round(T['END'], 2), 's'); print({k: round(x, 2) for k, x in T.items()})
    sp = sorted((P[l]['words'][0][1], P[l]['words'][-1][2], l) for l, _ in LINES); print('said', round(sum(b - a for a, b, _ in sp), 1), 's; silences between lines:', [round(b[0] - a[1], 2) for a, b in zip(sp, sp[1:])], 'natural', round(float(np.mean([P[l]['utmos'] for l, _ in LINES])), 2))

# ---------------------------------------------------------------- the timeline
def timeline(P):
    T = starts(); A = {}
    for k in ORDER: s0 = S0.get(k, 0.0); e = min(s0 + DUR[k], (NFR[k] - 1) / 30); A[k] = [(T[k], s0), (T[k] + e - s0, e)]          # at its own speed; when its pictures run out it holds the last one
    return T, A
def scene_at(t, T):
    for k in reversed(ORDER):
        if t >= T[k]: return k
    return ORDER[0]
def warp(t, a):
    if t <= a[0][0]: return a[0][1]
    for (t0, s0), (t1, s1) in zip(a, a[1:]):
        if t <= t1: return s0 + (s1 - s0) * clamp((t - t0) / max(1e-6, t1 - t0))
    return a[-1][1]
def when(k, s, T, A):
    for t in np.arange(A[k][0][0], A[k][-1][0] + 1e-6, 1 / 120):
        if warp(t, A[k]) >= s: return float(t)
    return float(A[k][-1][0])
def at(k, s, T): return T[k] + s - S0.get(k, 0.0)          # when this moment of a scene's own time is on
@functools.lru_cache(maxsize=8)
def frame(k, i):
    p = f'{FIN}/{k}_{i:04d}.jpg'
    if not os.path.exists(p) and os.path.exists(f'{FIN}/{k}_{i - 1:04d}.jpg') and os.path.exists(f'{FIN}/{k}_{i + 1:04d}.jpg'): return cv2.addWeighted(frame(k, i - 1), .5, frame(k, i + 1), .5, 0)          # the slow end of the last scene was rendered every second frame; the ones between are a blend
    if os.path.exists(p):
        im = cv2.imread(p)
        if im.shape[:2] != (H, W): im = cv2.resize(im, (W, H), interpolation=cv2.INTER_LANCZOS4); im = cv2.addWeighted(im, 1.3, cv2.GaussianBlur(im, (0, 0), 1.3), -.3, 0)          # rendered at 900x1600 like the film, brought up to full size and crisped a little
        return im
    c = sorted(glob.glob(f'{PREV}/{k}_*.jpg'), key=lambda f: abs(int(f[-8:-4]) - i)); return cv2.resize(cv2.imread(c[0]), (W, H), interpolation=cv2.INTER_CUBIC)          # until the full pictures are here
def scene_frame(k, t, A): return frame(k, int(clamp(round(warp(t, A[k]) * 30), 0, NFR[k] - 1)))

# ---------------------------------------------------------------- words: plain type, each word fading up into place as it is said
def groups_of(P):
    out = []
    for l, text_ in LINES:
        ws = P[l]['words']; i = 0
        for gi, rows in enumerate(CH[l]):
            g = dict(line=l, rows=[], last=gi == len(CH[l]) - 1); t0 = None; t1 = None
            for r in rows:
                kind = r[0] if r[0] in '!+^' else ' '; r = r.lstrip('!+^'); row = []
                for tok in r.split():
                    if tok.startswith('~'): g['hide_at'] = ws[i][1]; i += int(tok[1:]); continue
                    row.append(dict(s=tok, t0=ws[i][1], t1=ws[i][2])); t0 = ws[i][1] if t0 is None else t0; t1 = ws[i][2]; i += 1
                g['rows'].append(dict(kind=kind, words=row))
            g['t0'] = t0; g['t1'] = t1; out.append(g)
        assert i == len(ws), (l, i, len(ws))
    for a, b in zip(out, out[1:]): a['off'] = min(b['t0'] - .05, a['t1'] + 1.0) if a['line'] == b['line'] else min(a['t1'] + .35, b['t0'] - .08)
    out[-1]['off'] = 1e9
    for g in out:
        if 'hide_at' in g: g['off'] = g['hide_at'] - .04
    return out
STYLE = {' ': ('semi', 78, INK, .0), '+': ('xbold', 102, INK, -.01), '!': ('black', 150, AMB, -.015), '^': ('black', 150, ICE, -.015)}
@functools.lru_cache(maxsize=512)
def wsp(s, font, size, col, track): return text(s, font, size, col, track=track, shadow=14, shadow_op=.55)
def layout(rows):
    out = []; y = 0
    for kind, words in rows:
        font, size, col, track = STYLE[kind]
        while True:
            sps = [wsp(s, font, size, col, track) for s in words]; gap = size * .27; tw = sum(a.adv for a in sps) + gap * (len(sps) - 1)
            if tw <= CAPW or size <= 48: break
            size -= 4
        x = -tw / 2; asc = max(a.asc for a in sps)
        for a in sps: out.append((a, x, y + (asc - a.asc))); x += a.adv + gap
        y += size * (1.08 if kind in '!^' else 1.2)
    return out, y
_LC = {}
def caption(dst, G, t):
    for gi, g in enumerate(G):
        if not (g['t0'] - .08 <= t < g['off']) and not (gi == 0 and t < g['off']): continue
        if gi not in _LC: _LC[gi] = layout(tuple((r['kind'], tuple(w['s'] for w in r['words'])) for r in g['rows']))
        L, hb = _LC[gi]; y0 = CAPTOP + max(0, (230 - hb) / 2) * .5; words = [w for r in g['rows'] for w in r['words']]; fade = 1 - prog(t, g['off'] - .10, .10)
        for (a, x, y), w in zip(L, words):
            tw_ = -1 if (gi == 0 and w is words[0]) else w['t0'] - .05
            if t < tw_: continue
            k = eo(prog(t, tw_, .18)); put(dst, a, CX + x, y0 + y + 16 * (1 - k), min(k * 1.4, 1) * fade)
def shade(dst, y0=1090, y1=1560, k=.42):          # the floor under the words a little darker, so plain white type reads over reflections
    r = dst[y0:y1].astype(np.float32); m = np.clip(np.minimum(np.arange(y1 - y0) / 110, (y1 - y0 - np.arange(y1 - y0)) / 60), 0, 1)[:, None, None]; dst[y0:y1] = (r * (1 - k * m)).astype(np.uint8)
def floorfade(dst, a, y0=1210, y1=1430, lo=.06):          # the close side view opens with a lamp mirrored white in the floor, bottom left: the floor falls to black there until the camera has pulled back
    if a <= 0: return
    u = np.clip((np.arange(H - y0) - 0) / (y1 - y0), 0, 1); u = u * u * (3 - 2 * u); dst[y0:] = (dst[y0:].astype(np.float32) * (1 - (1 - lo) * a * u)[:, None, None]).astype(np.uint8)
_yy, _xx = np.mgrid[0:H, 0:W].astype(np.float32); K7M = (1 - .6 * np.clip(1 - _xx / 520, 0, 1) ** .7 * np.clip(1 - np.abs(_yy - 520) / 330, 0, 1) ** .7)[:, :, None]
def label(dst, s, cy, op, col=GREY, size=26, dot=None, cx=None):
    if op <= 0: return
    sp = text(s, 'semi', size, col, track=.16, shadow=8, shadow_op=.5); x = (CX if cx is None else cx) - sp.adv / 2 + (14 if dot else 0); put(dst, sp, x, cy - sp.lh / 2, op)
    if dot: cv2.circle(dst, (int(x - 20), int(cy)), 7, tuple(int(c * op + dst[int(cy), int(x - 20)][i] * (1 - op)) for i, c in enumerate(rgb(dot))), -1, cv2.LINE_AA)
NOTE = ["Measured in one 20-minute test: 119.6 frames a second on average, using 21 to 23%", "of the graphics power. In that test the game was drawn at 60% of the screen's", "resolution and scaled up. Clips shown were recorded at full resolution, 85 to 120 fps."]
def note(dst, op):
    if op <= 0: return
    for i, s in enumerate(NOTE): sp = text(s, 'med', 21, (176, 178, 186), shadow=6, shadow_op=.5); put(dst, sp, CX - sp.adv / 2, 1424 + i * 26, op)
def numblock(dst, t, P, T):          # the number: a small label, a thin line, 120 counting up in amber while it is said, "frames per second" beside it as it is said
    w = P['p4']['words']; t0 = w[1][1] - .05
    if t < t0 or t >= T['K3']: return
    fade = 1 - prog(t, T['K3'] - .10, .10); k = eo(prog(t, t0, .2)); label(dst, 'MEASURED IN A 20-MINUTE TEST', 1170, k * fade); x0 = CX - 140 * k; cv2.line(dst, (int(x0), 1198), (int(CX + 140 * k), 1198), rgb(GREY), 2, cv2.LINE_AA)
    n = int(round(120 * eo(prog(t, w[1][1], max(.5, w[4][2] - w[1][1] - .1))))); sp = wsp(str(n), 'black', 156, AMB, -.02); full = wsp('120', 'black', 156, AMB, -.02); a1 = wsp('frames', 'semi', 54, INK, 0); a2 = wsp('per second', 'semi', 54, INK, 0); tw = full.adv + 30 + max(a1.adv, a2.adv); x = CX - tw / 2
    put(dst, sp, x + full.adv - sp.adv, 1204 + 14 * (1 - k), k * fade)          # the number counts up with its right edge fixed, beside the two short lines
    for a, i, yy in ((a1, 5, 1246), (a2, 6, 1310)): kk = eo(prog(t, w[i][1] - .05, .18)); put(dst, a, x + full.adv + 30, yy + 10 * (1 - kk), min(1, kk * 1.4) * fade)
@functools.lru_cache(maxsize=4)
def thumb(p, w=452):
    im = cv2.imread(p); h = int(w * 9 / 16); im = cv2.resize(im, (w, h), interpolation=cv2.INTER_AREA); b = 3; c = np.full((h + 2 * b, w + 2 * b, 3), 235, np.uint8); c[b:b + h, b:b + w] = im; sp = Sp(c, rmask(w + 2 * b, h + 2 * b, 14)); return sp, Sp(np.zeros_like(sp.bgr), cv2.GaussianBlur(np.pad(sp.a, 0), (0, 0), 16) * .6)
def endcards(dst, t, TC):
    for i, (p, lab, cx) in enumerate((('/mnt/user-data/outputs/video/Thumbnail main.jpg', 'FULL VIDEO', 286), ('/mnt/user-data/outputs/video/Thumbnail hand-cam.jpg', 'HAND CAM', 774))):
        a = TC[i]
        if t < a: continue
        k = eo(prog(t, a, .35)); sp, sh = thumb(p); cy = 850 + 24 * (1 - k); blit(dst, sh, cx, cy + 14, k * .9, 1.03, 'c'); blit(dst, sp, cx, cy, min(1, k * 1.3), 1, 'c'); label(dst, lab, cy + 172, eo(prog(t, a + .12, .25)), INK, 30, cx=cx)
def cardtimes(P, T, A): w = P['end']['words']; a = max(w[1][1] - .05, at('K6', 3.72, T)); return a, max(w[5][1] - .05, a + .25)

def picture(t, P, T, A, G, EV):
    k = scene_at(t, T); f = scene_frame(k, t, A).copy(); s = warp(t, A[k])
    if k == 'K2': floorfade(f, clamp((70 - s * 30) / 8, 0, 1))
    if k == 'K7': f[:] = (f.astype(np.float32) * K7M).astype(np.uint8)          # a lamp shows faintly in the left tower's face, top left: that corner a little darker
    shade(f, k=SHADE.get(k, .42))
    label(f, 'REAL RECORDING FROM THE PHONE', 1452, max(min(prog(t, .25, .3), 1 - prog(t, T['K7'] - .3, .25)), min(prog(t, T['K2'] + .1, .25), 1 - prog(t, EV['back2'] - .1, .2))), dot=(255, 70, 60))
    note(f, min(prog(t, EV['num'] + .2, .3), 1 - prog(t, T['K5'] - .25, .2)))
    if k == 'K3' and s >= 4.15:          # beside the chip once the camera is back out: the share that was lit
        kk = eo(prog(t, EV['pct'], .3)); sp = wsp('23%', 'black', 92, AMB, -.02); put(f, sp, 946 - sp.adv / 2, 640 + 14 * (1 - kk), kk); label(f, 'OF GRAPHICS', 772, kk, size=21, cx=946); label(f, 'POWER', 802, kk, size=21, cx=946)
    if k == 'K4' and s >= .45:           # inside the ring: the minutes
        n = int(round(20 * clamp((s - .35) / 1.35))); kk = eo(prog(s, .45, .3)); a = wsp(str(n), 'black', 104, INK, -.02); b = wsp('MIN', 'semi', 34, GREY, .14); tw = a.adv + 14 + b.adv; put(f, a, 540 - tw / 2, 330 + 10 * (1 - kk), kk); put(f, b, 540 - tw / 2 + a.adv + 14, 330 + a.asc - b.asc - 6, kk)
    if k == 'K6': endcards(f, t, EV['cards'])
    numblock(f, t, P, T); caption(f, G, t); return f
def events(P, T, A): return dict(pull=at('K0', 1.25, T), tw=[at('K7', x, T) for x in TWT], sweep=at('K9A', .15, T), wake=at('K1C', .12, T), back2=at('K2', 1.8, T), num=P['p4']['words'][1][1], flip=at('K3', .6, T), pct=at('K3', 4.15, T), wave=at('K4', 2.2, T), wave2=at('K4', 4.3, T), lock=at('K5', 4.3, T), glow=at('K8', 3.2, T), hz=at('K8', 3.9, T), flare=at('K6', 2.3, T), cards=cardtimes(P, T, A))

# ---------------------------------------------------------------- sound: the voice, and six short recorded sounds on things that are seen to happen. No music.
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
    put_(EV['pull'], 'swish-3.', -13)                                                     # the camera comes back from the screen
    for i, x in enumerate(EV['tw']): put_(x, 'rollover6', -13 - i)                        # the towers' lights come on, one after another: three low thumps
    put_(EV['sweep'], 'sfx100v2_air_03', -17, 'lowpass=f=6000')                           # the strip of light crosses the lenses
    put_(EV['wake'], 'rollover6', -10)                                                    # the screen wakes
    put_(EV['num'] - .08, 'swish-8.', -11)                                                # the streaks of light start
    put_(EV['flip'], 'swish-5.', -14)                                                     # the phone turns its back
    put_(EV['wave'] - .05, 'sfx100v2_air_02', -15, 'lowpass=f=6500', fade=.25)            # the light turns cool
    put_(EV['wave2'] - .05, 'sfx100v2_air_02', -20, 'lowpass=f=5000', fade=.25)           # and once more, fainter
    put_(EV['lock'], 'rpg-sfx-lock_03', -9)                                               # the lock closes
    put_(EV['hz'], 'swish-7.', -14); put_(EV['hz'] + .05, 'sfx100v2_air_01', -18, 'lowpass=f=4000', fade=1.2)          # the line of light opens along the floor
    put_(EV['flare'], 'swish-1.', -15)                                                    # the breath of light on the phone
    put_(EV['cards'][0], 'interface2', -13); put_(EV['cards'][1], 'interface3', -13)      # the two videos
    m = v + F; wr(OUT + '/mix_raw.wav', m); json.dump(L, open(OUT + '/sounds.json', 'w'))
    r = subprocess.run(['ffmpeg', '-v', 'info', '-i', OUT + '/mix_raw.wav', '-af', 'loudnorm=I=-14:TP=-1.5:LRA=11:print_format=json', '-f', 'null', '-'], capture_output=True, text=True).stderr; j = json.loads(r[r.rindex('{'):r.rindex('}') + 1])
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', OUT + '/mix_raw.wav', '-af', f"loudnorm=I=-14:TP=-1.5:LRA=11:measured_I={j['input_i']}:measured_TP={j['input_tp']}:measured_LRA={j['input_lra']}:measured_thresh={j['input_thresh']}:offset={j['target_offset']}:linear=true", '-ar', str(SR), OUT + '/mix.wav'], check=True)
    print('sounds', L); print('voice level', round(20 * math.log10(vr), 1), 'dB; loudest effect vs voice peak', round(20 * math.log10(np.abs(F).max() / np.abs(v).max()), 1), 'dB; before levelling', j['input_i'], 'LUFS')

if __name__ == '__main__' and sys.argv[1] != 'none':
    mode = sys.argv[1]
    if mode == 'plan': plan(); sys.exit()
    P = load(); T, A = timeline(P); G = groups_of(P); EV = events(P, T, A)
    if mode == 'sheet':
        ts = [float(x) for x in sys.argv[2:]] or [g['t0'] + .3 for g in G][::2]; ims = [cv2.resize(picture(t, P, T, A, G, EV), (432, 768), interpolation=cv2.INTER_AREA) for t in ts]
        rows = [np.hstack(ims[i:i + 6] + [np.zeros_like(ims[0])] * (6 - len(ims[i:i + 6]))) for i in range(0, len(ims), 6)]; cv2.imwrite(HERE + '/tmp/sheet4.jpg', np.vstack(rows), [1, 88]); print(len(ims), 'frames'); print({k: round(v, 2) for k, v in T.items()}); print({k: (round(v, 2) if not isinstance(v, (tuple, list)) else [round(x, 2) for x in v]) for k, v in EV.items()})
    if mode == 'one': cv2.imwrite(HERE + '/tmp/one4.jpg', picture(float(sys.argv[2]), P, T, A, G, EV), [1, 92])
    if mode == 'sound': sound(P, EV)
    if mode == 'render':
        o = Out(OUT + '/short.mp4'); N = int(round(P['_dur'] * FPS))
        for n in range(N): o.write(picture(n / FPS, P, T, A, G, EV))
        print('video', o.close(), N, 'frames'); sound(P, EV)
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', OUT + '/short.mp4', '-i', OUT + '/mix.wav', '-map', '0:v', '-map', '1:a', '-c:v', 'copy', '-c:a', 'aac', '-b:a', '192k', '-shortest', '-movflags', '+faststart', OUT + '/final.part.mp4'], check=True); os.replace(OUT + '/final.part.mp4', OUT + '/final.mp4'); print('made', OUT + '/final.mp4')
