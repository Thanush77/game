# Short 1 of the two new paper-look Shorts (2 Jan 2027). Andrew shaped the lines on a call and locked them; he said "start" at 12:27.
# 4 seconds of real gameplay, then the paper desk: one endless board, the camera travels from place to place. Every line has a picture that shows what is said.
#   python3 s1.py plan VOICE | sheet t1 t2 ... | one t | render a b | sound | join
import sys, os, json, math, subprocess, glob, wave, re, difflib, numpy as np, cv2
sys.path.insert(0, '/home/claude/w/paper'); from pe import *
OUT = HERE + '/out1'; os.makedirs(OUT, exist_ok=True); TRAIL = 4.0; TOTAL = 60.0; TAKES = '/home/claude/w/shorts3/v5'
LINES = [('c1', "What if I told you that you could play a game like this on any iOS or Android devices, with no bigger system, no expensive hardware, no rented GPUs, and no cloud streaming?"),
         ('c2', "And that it runs fully locally on your mobile devices, smoothly, without heating up, even after hours of play?"),
         ('c3', "Sounds fake, right? So what if I told you that it's real?"),
         ('c4', "This is me, playing the actual game, running fully locally on an iPhone, as you can see."), ('c5', "It has already been tested and measured."),
         ('c6', "It is built entirely for mobile."), ('c7', "And what if I told you that it gets even better?"),
         ('c8', "You get groundbreaking graphics, the kind that make you stop and stare."),
         ('c9', "And you no longer have to worry about storage. Why?"),
         ('c10', "Because we designed the game's files to live in your own private cloud space, instead of filling up your phone."),
         ('c11', "We made this to remove the biggest problems that mobile players face."),
         ('c12', "It is for everyone who ever wished their phone could play games like this."), ('c13', "And this is only the beginning."),
         ('c14', "The full video and the hand cam are both waiting for you on my channel.")]
GAPS = dict(c1=.20, c2=.35, c3=.45, c4=.45, c5=.25, c6=.32, c7=.30, c8=.45, c9=.35, c10=.45, c11=.35, c12=.25, c13=.45, c14=.35); TAIL = 1.0          # silence before each line (the takes themselves are cut tight, so these are the whole pause). Longer where a thought must land: after the hook, after "real?", after "even better?", after "Why?", before "the beginning"
# Andrew, 2 Jan 14:53: "some unwanted pauses and no pauses for the wanted places". Every pause inside a take was measured; here each one is set on purpose.
PAUSE = {('c1', 'devices,'): .22, ('c1', 'system,'): .22, ('c1', 'hardware,'): .22, ('c2', 'smoothly,'): .12, ('c2', 'up,'): .15, ('c4', 'game,'): .15, ('c8', 'graphics,'): .15, ('c9', 'storage.'): .45, ('c10', 'space,'): .18}
PARTS = dict(c3=[('c3a', "Sounds fake, right?", .60), ('c3b', "So what if I told you that it's real?", 0.0)])          # one line read as separate sentences, with a real pause between them
VOICE2 = 'kk_lionyxbf'          # the separately read sentences (same voice blend, same speed)
def wav(path, x, ch=1): 
    with wave.open(path, 'wb') as w: w.setnchannels(ch); w.setsampwidth(2); w.setframerate(SR); w.writeframes((np.clip(x, -1, 1) * 32767).astype('<i2').tobytes())
nm = lambda s: re.sub(r"[^a-z0-9']", '', s.lower())
def align(text, heard):          # the script's own words, each with the time the listening model heard it
    sw = text.split(); a = [nm(x) for x in sw]; b = [nm(x[0]) for x in heard]; tm = [None] * len(sw)
    for i, j, n in difflib.SequenceMatcher(None, a, b, autojunk=False).get_matching_blocks():
        for k in range(n): tm[i + k] = (heard[j + k][1], heard[j + k][2])
    end = heard[-1][2] if heard else len(sw) * .3; known = [(-1, (0.0, 0.0))] + [(i, x) for i, x in enumerate(tm) if x] + [(len(sw), (end, end))]
    for (i0, x0), (i1, x1) in zip(known, known[1:]):
        for i in range(i0 + 1, i1): u0 = (i - i0 - 1) / (i1 - i0 - 1 + 1e-9) if i1 - i0 > 1 else 0; u1 = (i - i0) / (i1 - i0 - 1 + 1e-9) if i1 - i0 > 1 else 1; tm[i] = (x0[1] + (x1[0] - x0[1]) * u0, x0[1] + (x1[0] - x0[1]) * min(1, u1))
    return [[w, round(t[0], 3), round(t[1], 3)] for w, t in zip(sw, tm)]
def tighten(l, x, words):          # one take: silence cut off both ends, every pause inside it set to its planned length; the words keep their (moved) times
    n = int(.01 * SR); e = np.sqrt(np.convolve(x ** 2, np.ones(n) / n, 'same')); sil = e < e.max() * 10 ** (-36 / 20); k = np.where(~sil)[0]; a0 = max(0, k[0] - int(.012 * SR)); b0 = min(len(x), k[-1] + int(.045 * SR)); runs = []; i = a0
    while i < b0:
        if sil[i]:
            j = i
            while j < b0 and sil[j]: j += 1
            if (j - i) / SR >= .09 and i > a0 and j < b0: runs.append((i, j))
            i = j
        else: i += 1
    out = []; pos = a0; shift = [(0.0, -a0 / SR)]; note = []          # shift: from this time on, words move by this much
    for i, j in runs:
        mid = (i + j) // 2; d = (j - i) / SR; kb = max([q for q, w in enumerate(words) if w[1] <= mid / SR] or [0]); want = PAUSE.get((l, words[kb][0]), min(d, .16)); dl = want - d
        if dl >= 0: out += [x[pos:mid], np.zeros(int(dl * SR))]; pos = mid
        else: c = int(-dl * SR / 2); out.append(x[pos:mid - c]); pos = mid + c
        shift.append((mid / SR, shift[-1][1] + dl)); note.append(f'{words[kb][0]} {d:.2f}>{want:.2f}')
    out.append(x[pos:b0]); y = np.concatenate(out); f_ = int(.004 * SR); y[:f_] *= np.linspace(0, 1, f_); y[-f_:] *= np.linspace(1, 0, f_)
    mv = lambda t: t + [sh for t0, sh in shift if t0 <= t][-1]; return y, [[w, max(0.0, mv(a)), max(0.0, mv(b))] for w, a, b in words], note
def plan(voice):
    R = {}
    for tj in glob.glob(TAKES + '/*/takes.json'):
        for r in json.load(open(tj)):
            if r['voice'] in (voice, VOICE2): R[(r['voice'], r['line'])] = dict(r, dir=os.path.dirname(tj))
    os.makedirs(OUT + '/takes', exist_ok=True); L = {}; spoken = 0.0
    for l, text in LINES:
        ys = []; ws = []; heard = []; t_ = 0.0
        for name, txt, after in PARTS.get(l, [(l, text, 0.0)]):
            r = R[(VOICE2 if l in PARTS else voice, name)]; y, w, note = tighten(l, rd(r['dir'] + '/' + r['file']), align(txt, r['words'])); ws += [[a, b + t_, c + t_] for a, b, c in w]; ys += [y, np.zeros(int(after * SR))]; t_ += len(y) / SR + after; heard.append(r['heard'])
            if note: print('  ', name, '; '.join(note))
        y = np.concatenate(ys); wav(f'{OUT}/takes/{l}.wav', y); L[l] = dict(file=f'{OUT}/takes/{l}.wav', sec=len(y) / SR, words=[[a, round(b, 3), round(c, 3)] for a, b, c in ws], heard=' '.join(heard)); spoken += len(y) / SR
    room = TOTAL - TRAIL - TAIL - sum(GAPS.values()); tempo = spoken / room; t = TRAIL          # tempo > 1: the reading is made that much quicker so the whole film is exactly 60 s
    for l, _ in LINES: t += GAPS[l]; L[l]['t0'] = round(t, 3); L[l]['words'] = [[w, round(t + a / tempo, 3), round(t + b / tempo, 3)] for w, a, b in L[l]['words']]; L[l]['sec'] = round(L[l]['sec'] / tempo, 3); t += L[l]['sec']
    json.dump(dict(voice=voice, tempo=round(tempo, 4), spoken=round(spoken, 2), end=round(t, 3), lines=L), open(OUT + '/plan.json', 'w'), indent=0); print('voice', voice, 'spoken (tight)', round(spoken, 2), 's, room', round(room, 2), 's, tempo x', round(tempo, 3), 'last word ends', round(t, 2))
    for l, text in LINES:
        if nm(L[l]['heard']) != nm(text): print('  heard differently', l, '|', L[l]['heard'])
if len(sys.argv) > 2 and sys.argv[1] == 'plan': plan(sys.argv[2]); sys.exit()
PL = json.load(open(OUT + '/plan.json'))['lines']; DUR = TOTAL
def Wd(l, a=0, b=None): return [(w, t0 - .05) for w, t0, t1 in PL[l]['words'][a:b]]          # a word is on the page just before it is spoken
def ix(l, s, k=0): return [i for i, w in enumerate(PL[l]['words']) if nm(w[0]).startswith(s)][k]
def T(l, s, k=0): return PL[l]['words'][ix(l, s, k)][1] - .05
def E(l, s, k=0): return PL[l]['words'][ix(l, s, k)][2]
def st(l): return PL[l]['words'][0][1]
def en(l): return PL[l]['words'][-1][2]
def rw(l, a, b, big=(), size=60, maxw=900): return rows_of(Wd(l, a, b), tuple(i - a for i in big), size, maxw)          # rows for the words a..b of a line; big = word numbers within the line

# ---------------------------------------------------------------- the real recordings
V2 = Vid(CUTS + 't2.mp4', .8); V7 = Vid(CUTS + 't7.mp4', 3.0); VT = Vid(CUTS + 'turn.mp4', 1.5); V1 = Vid(CUTS + 't1.mp4', .4); V5 = Vid(CUTS + 't5.mp4', 2.0); V5S = [Vid(CUTS + 't9.mp4', 1.0 + j * .12) for j in range(4)]; VS = Vid(CUTS + 'side.mp4', .5); VQ = Vid(CUTS + 'q6.mp4', 0.0); VY = Vid(CUTS + 'tyre.mp4', .3); V9 = Vid(CUTS + 't9.mp4', 1.0)
CRH = (30, 20, 1220, 640); HCA = Vid(HANDCAM, 18.0, CRH); HC = Vid(HANDCAM, 28.3, CRH); HC2 = Vid(HANDCAM, 8.3, CRH); HC2b = Vid(HANDCAM, 30.0, CRH); HC3 = Vid(HANDCAM, 19.5, CRH)          # the parts of the hand cam where the game shows the car from behind or from the side, never from the front
HK0 = T('c1', 'play') - .12          # Andrew, 2 Jan 14:54: show the hand cam from "play a game like this" and keep it on, about 15 seconds, so people see what is happening
def hk(t): return min(max(0.0, t - HK0), 8.0)          # one running clock for the hand cam at the first two places (18.0 to 26.0 s of the recording); the third place carries on with 28.3 onwards
VD = Vid(CUTS + 'driver.mp4', .6); VQ6 = Vid(CUTS + 'q6.mp4', .1); CUTT = (.95, 1.75, 2.35, 2.95)
SHOTS = [(V2, 0.0, .95, .50, .50, 1.00, 1.06), (V7, .95, 1.75, .42, .47, 1.03, 1.03), (VQ6, 1.75, 2.35, .30, .36, 1.00, 1.00), (VD, 2.35, 2.95, .44, .44, 1.00, 1.05), (V1, 2.95, 4.0, .50, .50, 1.00, 1.04)]          # recording, from, to, where the upright piece is cut (start, end), how close (start, end)
def trailer(t):
    for v, a, b, x0, x1, z0, z1 in SHOTS:
        if t < b or v is V1: u = (t - a) / (b - a); f = fullvid(v, t - a + (.05 if v is V1 else 0), x0 + (x1 - x0) * u, z0 + (z1 - z0) * u); break
    sp = label('REAL RECORDING FROM AN iPHONE', 30); k = c01((t - .15) / .2); blit(f, sp.im, trs(60, 1560), k * c01((3.9 - t) / .2)); return f

# ---------------------------------------------------------------- pieces made for this film
@functools.lru_cache(maxsize=32)
def card(text, w, h, col, seed, size, fg=INK, weight=900, mono=False, edges='tblr'):          # a torn sheet with a word on it
    s0 = torn(w, h, col, seed, edges); s = S.__new__(S); s.__dict__ = dict(s0.__dict__); s.im = s0.im.copy(); ws = word(text, size, weight, fg, mono); x0 = (s.w - ws.w) // 2; y0 = (s.h - ws.h) // 2; a = ws.a[:, :, None]
    r = s.im[y0:y0 + ws.h, x0:x0 + ws.w]; r[:, :, :3] = (r[:, :, :3] * (1 - a) + np.array(fg, np.float32) * a * (r[:, :, 3:4] / 255.0)).astype(np.uint8); return s
@functools.lru_cache(maxsize=4)
def barspr(fill):          # a strip of ten boxes on a cream sheet: the phone's storage, with `fill` of them filled in red
    s0 = torn(760, 250, CREAM, 140, 'lr'); s = S.__new__(S); s.__dict__ = dict(s0.__dict__); im = s0.im.copy(); o = 26 + 40
    for i in range(10):
        x = o + i * 66
        if i < fill: im[o + 70:o + 150, x + 4:x + 60, :3] = (DEEP if i >= 8 else (60, 70, 190))
        cv2.rectangle(im, (x, o + 66), (x + 62, o + 154), (*INK, 255), 3, cv2.LINE_AA)
    s.im = im; return s
MEAS = ["Measured in one 20-minute test on an iPhone: 119.6 frames a second", "on average, using 21 to 23% of the graphics power. In that test the", "game was drawn at 60% of the screen's resolution and scaled up.", "Clips shown were recorded at full resolution, 85 to 120 frames a second."]

# ---------------------------------------------------------------- where each scene lies on the board, and when the camera gets there
PCPIC, PCSIZE = 'pc_0', 300          # the photo used for "a bigger system"
ST = dict(A=(0, 0), B=(0, 1900), C=(1250, 1900), D=(1250, 3800), E=(0, 3800), F=(0, 5700), G=(1250, 5700), H=(1250, 7600), I=(0, 7600), J=(0, 9500))
PREV = dict(C='c1', D='c2', E='c3', F='c5', G='c7', H='c8', I='c10', J='c12'); TR = .65          # the camera leaves a place as the last word there ends, and takes .65 s to the next
DEP = dict(A=-9.0, B=T('c1', 'with') - .40, **{s: en(l) - .10 for s, l in PREV.items()}); AT = {s: DEP[s] + .35 for s in DEP}; AT['A'] = TRAIL          # AT: when the pieces of a place start to land
ORDER = 'ABCDEFGHIJ'; ROT = dict(A=-1.0, B=1.1, C=-.9, D=1.2, E=-1.0, F=.8, G=-1.1, H=1.0, I=-.9, J=.8)
def cam(t):
    k = max(i for i, s in enumerate(ORDER) if i == 0 or t >= DEP[s]); s = ORDER[k]; x, y = ST[s][0] + 540.0, ST[s][1] + 960.0; r = ROT[s]; nxt = DEP[ORDER[k + 1]] if k + 1 < len(ORDER) else DUR; z = 1.0 + .07 * c01((t - AT[s]) / max(1.0, nxt - AT[s]))
    if k > 0 and t < DEP[s] + TR:          # on the way from the place before: soft at both ends, a little further back in the middle
        p = ORDER[k - 1]; u = ease((t - DEP[s]) / TR); x0, y0 = ST[p][0] + 540.0, ST[p][1] + 960.0; x = x0 + (x - x0) * u; y = y0 + (y - y0) * u; r = ROT[p] + (ROT[s] - ROT[p]) * u + 2.2 * math.sin(math.pi * u); z = 1.07 + (1.0 - 1.07) * u - .10 * math.sin(math.pi * u)
    g = ease((t - TRAIL) / .8) if k == 0 else 1.0          # the first place starts exactly as the gameplay shot ended: straight, still, then the desk comes alive
    return dict(x=x + 12 * math.sin(.6 * t + k) * g, y=y + 16 * math.sin(.45 * t + 2 * k) * g, z=1 + (z - 1) * g, r=(r + .35 * math.sin(.5 * t)) * g, x0=0.0, y0=0.0)
TRAVEL = [(DEP[s], DEP[s] + TR) for s in ORDER[1:]]

# ---------------------------------------------------------------- the scenes (each in its own 1080 x 1920 frame)
def sA(f, c, t):          # the last gameplay shot lands on the desk as a print; the question; two cards for the two kinds of phone
    u = ease((t - TRAIL) / .6); wp = 3550 + (900 - 3550) * u; sp = vprint(V1, t - 2.95 + .05, min(1920, wp)); put(f, c, sheet(620, 380, DEEP, 71), 930, 250, 1, 14, -.6); put(f, c, sheet(560, 700, CREAM, 72), 150, 1250, 1, -8, -.35)
    put(f, c, sp, 540, 960 + (560 - 960) * u, wp / (sp.w - 28), -2.5 * u, 0, shadow=.34 * u, lift=1 + 2 * (1 - u)); pin(f, c, 540, 318, t - TRAIL - .6); typed(f, c, 'REAL RECORDING FROM AN iPHONE', 350, 842, t - TRAIL - .7, 30, -2.5, cps=60) if t < HK0 + .3 else None
    put(f, c, vprint(HCA, hk(t), 900), 548, 556, 1, 2.2, .12, land=t - HK0); put(f, c, tape(), 135, 345, 1, -30, .2, op=c01((t - HK0 - .45) / .1)); put(f, c, tape(170, 52, 2), 965, 352, 1, 27, .2, op=c01((t - HK0 - .5) / .1)); typed(f, c, 'HAND CAM, iPHONE', 255, 838, t - HK0 - .5, 30, 2.2, cps=60)
    i = ix('c1', 'on'); phrase(f, c, rows_of([(w_, max(tw, TRAIL + .5 + .05 * k_)) for k_, (w_, tw) in enumerate(Wd('c1', 0, i))], (ix('c1', 'this'),), 58, 900), 540, 900, t, 58)
    for j, (s, x, r_, col, fg) in enumerate((('iOS', 300, -4, CREAM, INK), ('Android', 760, 3, DEEP, CREAM))): put(f, c, card(s, 400, 170, col, 150 + j, 96, fg), x, 1400, 1, r_, .2, land=t - T('c1', 'ios' if j == 0 else 'android') + .1)
    phrase(f, c, rw('c1', i, ix('c1', 'with'), (), 50), 540, 1185, t, 50)
def sB(f, c, t):          # the hand cam keeps playing on top; below it four things the game does not need: each one lands, and the red pen crosses it out
    a = AT['B']; put(f, c, sheet(500, 300, GREY, 73), 990, 1620, 1, 9, -.5); put(f, c, vprint(HCA, hk(t), 900), 540, 470, 1, -1.5, 0, land=t - a + .1); put(f, c, tape(), 125, 262, 1, -30, .15, op=c01((t - a - .45) / .1)); put(f, c, tape(170, 52, 2), 958, 250, 1, 26, .15, op=c01((t - a - .5) / .1)); typed(f, c, 'HAND CAM, iPHONE', 245, 752, t - a - .5, 28, -1.5, cps=60)
    for j, (nmw, lab, spr, x, y, r_) in enumerate((('system', 'BIGGER SYSTEM', (PCPIC, PCSIZE), 270, 985, -4), ('hardware', 'EXPENSIVE HARDWARE', ('gpu5090_0', 430), 790, 995, 5), ('gpus', 'RENTED GPUs', ('gpusrv_1', 400), 270, 1356, 3), ('streaming', 'CLOUD STREAMING', None, 790, 1348, -3))):
        tl = T('c1', 'no', j) - .15; tx = T('c1', nmw); s_ = cutout(*spr) if spr else cloudspr(); put(f, c, s_, x, y, 1 if spr else .5, r_, 0, land=t - tl); typed(f, c, lab, x, y + (158 if j < 2 else 150), t - tl - .3, 26, r_ * .5, cps=60); cross(f, c, x, y, 310, 260, t - tx, 400 + 10 * j, 13); put(f, c, card('NO', 170, 106, DEEP, 160 + j, 68, CREAM), x + 135, y - 128, 1, r_ * 2, .3, land=t - T('c1', 'no', j) - .02)
def sC(f, c, t):          # it runs on the phone itself: the hand-cam print, a strip of frames for "smoothly", tally marks for the hours
    a = AT['C']; put(f, c, disc(300), 860, 430, 1, 0, -.8); put(f, c, vprint(HC, t - a, 900), 540, 470, 1, 2, 0, land=t - a + .1); put(f, c, tape(), 210, 240, 1, -28, .15, op=c01((t - a - .45) / .1)); put(f, c, tape(170, 52, 2), 880, 250, 1, 24, .15, op=c01((t - a - .55) / .1))
    i = ix('c2', 'smoothly'); phrase(f, c, rw('c2', 0, i, (ix('c2', 'locally'),), 54), 540, 760, t, 54); ts = T('c2', 'smoothly')
    for j in range(4): put(f, c, vprint(V5S[j], t - ts, 230, 8), 175 + j * 243 + 26 * ease((t - ts) / 2.5), 1200, 1, -2 + j, .1, land=t - ts - .07 * j)
    typed(f, c, 'SMOOTH', 170, 1095, t - ts - .2, 26, -2); tally(f, c, 660, 1335, 6, t - T('c2', 'hours'), .13, 90, 26); typed(f, c, 'HOURS OF PLAY. NO HEAT.', 330, 1385, t - T('c2', 'without') - .1, 26, 1.5)
def sD(f, c, t):          # FAKE? is stamped, struck out, and REAL is stamped over it
    put(f, c, sheet(900, 520, CREAM, 81), 540, 560, 1, -2, 0, land=t - AT['D'] + .1); stamp(f, c, 'FAKE?', 540, 560, t - T('c3', 'fake') - .05, -7, .1, 210); tr = T('c3', 'right'); pen(f, c, stroke((170, 610), (910, 520), 420, 30), (t - tr - .15) / .22, 16, INK, .15)
    phrase(f, c, rw('c3', ix('c3', 'so', 1), ix('c3', "it's") + 1, (), 56), 540, 900, t, 56); stamp(f, c, 'REAL', 540, 1200, t - T('c3', 'real') - .02, 6, .4, 280); pen(f, c, ring(540, 1200, 430, 210, 421), (t - T('c3', 'real') - .3) / .4, 12)
def sE(f, c, t):          # the proof: the hand cam, the label that says what was tested, and the test record with its stamp
    a = AT['E']; put(f, c, sheet(600, 420, DEEP, 82), 120, 300, 1, -12, -.6); put(f, c, vprint(HC2, t - a, 940) if t - a < 5.45 else vprint(HC2b, t - a - 5.45, 940), 540, 500, 1, -1.5, 0, land=t - a + .1); pin(f, c, 540, 248, t - a - .4); typed(f, c, 'HAND CAM', 215, 768, t - a - .5, 30, -1.5); typed(f, c, 'Tested on iPhone. Android version to follow.', 545, 834, t - a - .8, 31, -1.5, fg=INK, bg=YEL, cps=60)
    phrase(f, c, rw('c4', 0, ix('c4', 'as'), (ix('c4', 'actual'),), 50), 540, 880, t, 50); pen_arrow(f, c, (900, 900), (770, 640), (t - T('c4', 'as')) / .5, 430)
    b = st('c5') - .25; put(f, c, sheet(900, 330, CREAM, 83), 540, 1395, 1, 1.2, .1, land=t - b); typeline(f, c, 'TEST RECORD: 20 MINUTES, ON AN iPHONE', 130, 1262, t - b - .4, 28, rot=1.2, cps=60)
    for i, s in enumerate(MEAS): typeline(f, c, s, 130, 1318 + 31 * i, t - b - .6 - .1 * i, 19, (70, 72, 76), cps=120, rot=1.2)
    tick(f, c, 820, 1290, t - T('c5', 'tested'), .8, 431); stamp(f, c, 'MEASURED', 700, 1480, t - T('c5', 'measured') - .02, -8, .45, 76)
def sF(f, c, t):          # a dark sheet: built entirely for mobile; then a red strip: it gets even better
    a = AT['F']; put(f, c, sheet(1200, 2000, DARK, 84), 540, 960, 1, -.6, -.05, shadow=.4); put(f, c, vprint(HC3, t - a, 560), 540, 430, 1, 2.5, .1, land=t - a + .15); pen(f, c, ring(540, 430, 350, 215, 440), (t - T('c6', 'mobile') - .1) / .4, 11)
    phrase(f, c, rw('c6', 0, None, (ix('c6', 'mobile'),), 64), 540, 700, t, 64, col=CREAM); b = st('c7') - .2; u = ease((t - b) / .45); sx = -900 + 1440 * u
    put(f, c, sheet(1400, 400, DEEP, 85, 'tb'), sx, 1330, 1, -1.5, .5, lift=1.4); phrase(f, c, rw('c7', 0, None, (ix('c7', 'better'),), 50, 820), sx, 1185, t, 50, d=.5, col=CREAM, gap=1.05)
def sG(f, c, t):          # the graphics: three real recordings pinned up; the pen rings what to stare at
    a = AT['G']; put(f, c, disc(330), 200, 980, 1, 0, -.8); put(f, c, vprint(V7, t - a + 1.0, 940), 540, 470, 1, -2, 0, land=t - a + .1); put(f, c, vprint(VY, t - a, 470), 290, 980, 1, 4, .15, land=t - T('c8', 'graphics') + .5); put(f, c, vprint(VQ, t - a, 470), 800, 1010, 1, -5, .2, land=t - T('c8', 'graphics') + .25)
    pin(f, c, 540, 215, t - a - .4); string(f, c, (540, 215), (290, 850), ease((t - T('c8', 'graphics') + .1) / .4), 26); string(f, c, (540, 215), (800, 880), ease((t - T('c8', 'graphics') - .1) / .4), 26)
    phrase(f, c, rw('c8', 0, ix('c8', 'the'), (ix('c8', 'groundbreaking'),), 56, 980), 540, 1190, t, 56); pen(f, c, ring(600, 500, 300, 170, 450), (t - T('c8', 'stop')) / .4, 11); typed(f, c, 'STOP AND STARE', 760, 740, t - T('c8', 'stare') + .1, 28, -2)
def sH(f, c, t):          # storage: the full bar is crossed out; the files go up red strings into a paper cloud stamped PRIVATE
    a = AT['H']; tn = T('c9', 'no'); b = st('c10') - .2; put(f, c, barspr(9), 540, 1120, 1, -1.5, 0, land=t - a + .1); typeline(f, c, 'PHONE STORAGE: ALMOST FULL', 215, 1010, t - a - .5, 28, rot=-1.5); cross(f, c, 540, 1130, 700, 170, t - tn - .1, 460, 15)
    phrase(f, c, rw('c9', 0, None, (ix('c9', 'storage'),), 52, 940), 540, 1260, t, 52) if t < b + .1 else None; put(f, c, cloudspr(), 540, 400, 1, 0, .3, land=t - b + .05); tf = T('c10', 'files')
    for j, (x0, x1) in enumerate(((330, 420), (750, 660))): string(f, c, (x0, 1000), (x1, 530), ease((t - tf + .3 - .1 * j) / .45), 18); pin(f, c, x0, 1000, t - tf - .1)
    for i in range(8):
        v = (t - tf - .2 * i) / 1.0
        if 0 < v < 1: e = ease(v); x0, x1 = ((330, 420), (750, 660))[i % 2]; put(f, c, sheet(84, 110, CREAM, 90 + i), x0 + (x1 - x0) * e, 1000 - 470 * e, 1, 30 * (i % 3 - 1) * (1 - e), .15, op=min(1, v * 6, (1 - v) * 5), shadow=.3)
    stamp(f, c, 'PRIVATE', 560, 420, t - T('c10', 'private') - .05, -7, .45, 70); typed(f, c, 'DESIGNED TO LIVE IN YOUR OWN PRIVATE CLOUD SPACE', 540, 730, t - T('c10', 'live'), 25, 1.2, cps=60)
    if t >= b + .1: phrase(f, c, rw('c10', ix('c10', 'instead'), None, (ix('c10', 'phone'),), 52, 940), 540, 1260, t, 52)
def sI(f, c, t):          # the three problems hang on strings; the strings are cut; then a note to the people it is for
    a = AT['I']; tr = T('c11', 'remove')
    for j, (s, x, w) in enumerate((('BIG MACHINES', 232, 384), ('HEAT', 556, 216), ('STORAGE', 852, 316))):
        tau = max(0.0, t - tr - .22 * j); y = 455 + 40 * (j % 2); ty = (1690, 1640, 1700)[j]; tl = math.sqrt((ty - y) / 2600); u = min(tau, tl); k = u / tl; xx = x + (40, -20, -50)[j] * k; put(f, c, card(s, w, 150, (CREAM, GREY, CREAM)[j], 170 + j, 50), xx, y + 2600 * u * u, 1, (-4, 3, -2)[j] + ((-13, 9, -8)[j] - (-4, 3, -2)[j]) * k, .1, land=t - a - .1 * j, lift=1.5 + 2 * math.sin(math.pi * k)); cross(f, c, xx, ty, w * .8, 120, (tau - tl - .12) / .3, 40 + j, 9); string(f, c, (x, 250), (x, y - 70), 1, 6, fall=min(1.0, tau * 1.6)) if tau < .6 else string(f, c, (x, 250), (x + 10 * math.sin(3 * t + j), 345), 1, 3); pin(f, c, x, 250, t - a - .1 * j + .1)
    phrase(f, c, rw('c11', 0, None, (ix('c11', 'remove'),), 52, 940), 540, 640, t, 52); b = st('c12') - .2; put(f, c, sheet(920, 470, CREAM, 86), 540, 1290, 1, 1.5, 0, land=t - b)
    phrase(f, c, rw('c12', 0, None, (ix('c12', 'everyone'),), 46, 800), 540, 1100, t, 46, d=.1, gap=1.1)
def sJ(f, c, t):          # a dark sheet, a red strip for the last thought, then the two videos pinned up
    a = AT['J']; put(f, c, sheet(1200, 2000, DARK, 87), 540, 960, 1, .6, -.05, shadow=.4); u = ease((t - a - .05) / .45); sx = -900 + 1440 * u; put(f, c, sheet(1400, 330, DEEP, 88, 'tb'), sx, 300, 1, -1.5, .5, lift=1.4); phrase(f, c, rw('c13', 0, None, (ix('c13', 'beginning'),), 46, 860), sx, 178, t, 46, d=.5, col=CREAM, gap=1.02)
    t1, t2 = st('c14') - .2, T('c14', 'hand') - .15; put(f, c, thumb('/mnt/user-data/outputs/video/Thumbnail main.jpg', 700), 510, 700, 1, -2.5, 0, land=t - t1); put(f, c, thumb('/mnt/user-data/outputs/video/Thumbnail hand-cam.jpg', 700), 560, 1130, 1, 2, .1, land=t - t2)
    pin(f, c, 840, 520, t - t1 - .45); pin(f, c, 880, 950, t - t2 - .45); string(f, c, (840, 520), (880, 950), ease((t - t2 - .5) / .4), 30); typed(f, c, 'FULL VIDEO', 270, 905, t - t1 - .5, 28, -2.5); typed(f, c, 'HAND CAM', 800, 1335, t - t2 - .5, 28, 2)
    phrase(f, c, rw('c14', ix('c14', 'on'), None, (ix('c14', 'channel'),), 44, 700), 540, 1380, t, 44, col=CREAM)
SC = dict(A=sA, B=sB, C=sC, D=sD, E=sE, F=sF, G=sG, H=sH, I=sI, J=sJ)
def picture(t):
    t = max(0.0, t)
    if t < TRAIL: return trailer(t)
    c = cam(t); f = base2(c)
    for s in ORDER:
        if t >= DEP[s] - .05 and abs(c['x'] - ST[s][0] - 540) < 1500 and abs(c['y'] - ST[s][1] - 960) < 2300: SC[s](f, local(c, *ST[s]), t)
    g = ease((t - TRAIL) / .8); return finish(f) if g >= 1 else cv2.addWeighted(finish(f), g, f, 1 - g, 0)          # the darker corners come in with the desk; the gameplay shot itself is left as recorded
ACT = [(TRAIL - .02, TRAIL + .65)] + TRAVEL
def frame(n):
    t = n / FPS
    if any(a <= t <= b for a, b in ACT): return np.mean([picture(max(TRAIL, t + (i - 2) / 5 / FPS * .8) if t >= TRAIL else t).astype(np.float32) for i in range(5)], 0).astype(np.uint8)
    return picture(t)

# ---------------------------------------------------------------- sound: the voice, a real engine under the gameplay, and a recorded sound for every move. No music.
SFD3 = ['/home/claude/w/sfx3/', '/home/claude/w/shorts/sfx2/', '/home/claude/w/sfx/']
def find3(n): c = [x for d in SFD3 for x in glob.glob(d + '*' + n + '*')]; assert c, n; return sorted(c, key=len)[0]
def engine(dur):          # recorded engine loops (CC0, thirteen steps of rising revs) run up through the five shots, with a recorded gear change on every cut: chosen because their sound sits where a phone speaker can play it
    n = int(dur * SR); t = np.arange(n) / SR; e = np.zeros(n); cuts = [0.0, *CUTT, 4.0]; steps = [(2, 4), (4, 6), (6, 8), (8, 10), (10, 12)]
    for (a, b), (s0, s1) in zip(zip(cuts, cuts[1:]), steps):
        ia, ib = int(a * SR), min(n, int((b + .04) * SR)); m = ib - ia; u = np.arange(m) / m; rate = 1.0 + .10 * u; ph = np.cumsum(rate); seg = np.zeros(m)
        for k, w in ((s0, 1 - u), (s1, u)):          # from one rev step to the next inside the shot
            x = rd(find3(f'motorseamless{k + 1:02d}')); i = ph % (len(x) - 1); i0 = i.astype(int); fr = i - i0; seg += w * (x[i0] * (1 - fr) + x[i0 + 1] * fr)
        f_ = int(.03 * SR); seg[:f_] *= np.linspace(.35, 1, f_); seg[-f_:] *= np.linspace(1, .35, f_); e[ia:ib] += seg[:ib - ia]
    tail = rd(find3('motorseamless13'))[:n - int(4.0 * SR)]; k4 = int(4.0 * SR); e[k4:k4 + len(tail)] += tail[:n - k4] * np.linspace(1, 0, len(tail[:n - k4])) ** 2 * .8          # the revs die away under the landing
    for q, c_ in enumerate(CUTT):
        g = rd(find3(f'sounds-0--gear{(3, 8, 2, 12)[q]:02d}')); g = g / (np.abs(g).max() + 1e-9) * np.abs(e).max() * .9; i = int((c_ - .05) * SR); g = g[:n - i]; e[i:i + len(g)] += g
    return e * np.interp(t, [0, .05, dur], [0, 1, 1])
def kit():          # every sound by the job it does. REC: public-domain recordings picked by measurement; the rest is made from scratch in synth.py (air whoosh, riser, sub hit, pop, bell)
    import synth as Y; K = dict(whoosh=[Y.whoosh(.50, 260, 2600, 520, .48, 1), Y.whoosh(.60, 220, 2200, 430, .50, 2), Y.whoosh(.44, 320, 3100, 680, .46, 3)], arrive=[Y.whoosh(.40, 300, 2800, 1500, .78, 4, 1.1)], swish=[Y.whoosh(.26, 900, 4200, 1600, .5, 7, .9)],
        riser=[Y.riser(1.25, 5)], riser2=[Y.riser(.70, 6)], boom=[Y.boom()], pop=[Y.pop(430, 1250), Y.pop(520, 1500, .10), Y.pop(360, 1000, .12)], ding=[Y.ding(1568.0)], ding2=[Y.ding(2093.0, 1.0)], thud=[Y.thud()], tick=[Y.tick(q) for q in range(7)])
    for role, names in REC.items(): K[role] = [rd(n if n.startswith('/') else find3(n), af) for n, af in names]
    return K
FX4 = '/home/claude/w/sfx4/'; TR_ = 'silenceremove=start_periods=1:start_threshold=-46dB'          # public-domain recordings fetched on 2 Jan (whooshes and risers), picked by measurement: one smooth swell, energy where a phone can play it, no clipping
REC = dict(whoosh=[(FX4 + 'whoosh-03.ogg', TR_), (FX4 + 'whoosh-05.ogg', TR_), (FX4 + 'whoosh-08.ogg', TR_)], swish=[(FX4 + 'whoosh-09.ogg', TR_)], slidelong=[(FX4 + 'whooshlong-00.ogg', TR_)], riser=[(FX4 + 'riser-02.ogg', TR_)], riser2=[(FX4 + 'riser-05.ogg', TR_)], shutter=[('shutter-camera--photo.', None)], scribble=[('pencil-sounds--pencil_write.', 'highpass=f=300')], snip=[('hair_scissors_01', None)], paper=[('sfx--paper_02', 'lowpass=f=7000'), ('sfx--paper_01', 'lowpass=f=7000')], slide=[('sfx--paper_04', 'lowpass=f=7000')])
def sound():
    tempo = json.load(open(OUT + '/plan.json'))['tempo']; n = int(SR * DUR) + 1; v = np.zeros(n)
    for l, _ in LINES:
        x = rd(PL[l]['file'], f'atempo={tempo}'); x = x / (np.sqrt((x[np.abs(x) > .02] ** 2).mean()) + 1e-9) * .10; x = np.tanh(x / .9) * .9; i = int(PL[l]['t0'] * SR); x = x[:n - i]; v[i:i + len(x)] += x
    wav(OUT + '/voice.wav', v); v = rd(OUT + '/voice.wav', 'highpass=f=75,acompressor=threshold=-22dB:ratio=2.2:attack=6:release=140:makeup=1.5'); v = np.pad(v, (0, max(0, n - len(v))))[:n]; vr = np.sqrt((v[np.abs(v) > .02] ** 2).mean()); vp = np.abs(v).max(); F = np.zeros(n); Lg = []; K = kit()
    def ev(t, role, db, k=0, cut=None, rate=1.0, cap=-9.0):          # db: level against the voice's own loudness; cap: never louder than this against the voice's peak
        x = K[role][k % len(K[role])]
        if rate != 1.0: x = np.interp(np.arange(0, len(x) - 1, rate), np.arange(len(x)), x)
        if cut: x = x[:int(cut * SR)].copy(); f_ = int(.03 * SR); x[-f_:] *= np.linspace(1, 0, f_)
        x = x / (np.abs(x).max() + 1e-9); r = np.sqrt((x[np.abs(x) > .05] ** 2).mean()); g = vr * 10 ** (db / 20) / r
        if cap is not None: g = min(g, vp * 10 ** (cap / 20))
        i = int(max(0, t) * SR); x = x[:max(0, n - i)] * g; F[i:i + len(x)] += x; Lg.append((round(t, 2), role, db))
    def rise(t_hit, role, db, last=None, cap=-9.0):          # a riser is placed so that it ends exactly on the hit; last: use only its last so-many seconds
        x = K[role][0]; d = len(x) / SR; K['_r'] = [x if not last or last >= d else x[-int(last * SR):] * np.minimum(1, np.arange(int(last * SR)) / (.08 * SR))]; ev(t_hit - len(K['_r'][0]) / SR, '_r', db, cap=cap); Lg[-1] = (Lg[-1][0], role, db)
    def typ(t, k=4):          # a typed label: a few key presses, not one per letter
        for i in range(k): ev(t + i * .065 + .01 * (i % 2), 'tick', -21, i)
    travel = lambda t, k=0: ev(t + .02, 'whoosh', -12, k); pop = lambda t, k=0, db=-13: ev(t, 'pop', db, k); word = lambda t: ev(t + .03, 'pop', -15, 2); pen = lambda t, d=.3: ev(t, 'scribble', -17, cut=d); land = lambda t, k=0: ev(t, 'paper', -19, k)
    def hit(t, db=-7):          # the big beat: the sub hit with a stamp-like thump over it, so it is also heard on a phone speaker
        ev(t, 'boom', db, cap=-6.0); ev(t, 'thud', db - 4)
    # ---- the 4 seconds of gameplay: engine, a sweep of air on every cut, a rise into the hit as the picture lands on the desk
    e = engine(4.7); e = e / (np.sqrt((e ** 2).mean()) + 1e-9) * vr * 10 ** (-3 / 20); F[:len(e)] += e
    for q, tc in enumerate(CUTT): ev(tc - .16, 'whoosh', -9, q, cap=None)
    rise(4.0, 'riser', -9, 1.3, cap=None); hit(4.0, -4); ev(4.02, 'paper', -16)
    # ---- A: the question; the hand cam drops in on "play"
    ev(HK0 - .05, 'arrive', -13); ev(HK0 + .40, 'shutter', -15); pop(HK0 + .47, 1, -17); typ(HK0 + .55); word(T('c1', 'this'))
    for j, w in enumerate(('ios', 'android')): pop(T('c1', w) - .1 + .42, j)
    for q, s_ in enumerate(ORDER[1:]): travel(DEP[s_], q)          # the camera travels
    # ---- B: four things it does not need
    land(AT['B'] + .42)
    for j, w in enumerate(('system', 'hardware', 'gpus', 'streaming')): tl = T('c1', 'no', j) - .15; pop(tl + .40, j, -15); ev(T('c1', 'no', j) + .40, 'thud', -13); pen(T('c1', w), .34)
    # ---- C: locally, smoothly, hours
    a = AT['C']; land(a + .42); word(T('c2', 'locally')); ts = T('c2', 'smoothly'); ev(ts + .05, 'slidelong', -17, cut=1.1); typ(ts + .2, 3); pen(T('c2', 'hours'), .7); typ(T('c2', 'without') + .1)
    # ---- D: fake? ... real
    a = AT['D']; land(a + .42); ev(T('c3', 'fake') + .05, 'thud', -9); pen(T('c3', 'right') + .15, .24); tr = T('c3', 'real'); rise(tr + .02, 'riser2', -13, .75); hit(tr + .02, -6); pen(tr + .3, .4)
    # ---- E: the proof
    a = AT['E']; ev(a + .40, 'shutter', -15); pop(a + .45, 1, -17); typ(a + .5, 3); typ(a + .8); word(T('c4', 'actual')); pen(T('c4', 'as'), .45); b = st('c5') - .25; land(b + .45, 1); typ(b + .4); ev(T('c5', 'tested') + .05, 'ding', -15); ev(T('c5', 'measured') + .02, 'thud', -9)
    # ---- F: built for mobile; it gets even better
    a = AT['F']; ev(a + .3, 'slide', -17); land(a + .6); word(T('c6', 'mobile')); pen(T('c6', 'mobile') + .1, .4); b = st('c7') - .2; ev(b, 'arrive', -14); word(T('c7', 'better')); rise(AT['G'] + .42, 'riser2', -15, .6)
    # ---- G: the graphics
    a = AT['G']; ev(a + .40, 'shutter', -15); tg = T('c8', 'graphics'); pop(tg - .25 + .42, 0, -16); pop(tg - .5 + .42, 1, -16); hit(T('c8', 'groundbreaking') + .05, -9); pen(T('c8', 'stop'), .4); typ(T('c8', 'stare') - .1)
    # ---- H: storage
    a = AT['H']; land(a + .42); typ(a + .5); pen(T('c9', 'no') + .1, .4); word(T('c9', 'storage')); ev(T('c9', 'why') + .04, 'ding2', -16); b = st('c10') - .2; ev(b + .1, 'arrive', -15); tf = T('c10', 'files'); pop(tf + .1, 1, -17)
    for i in range(4): ev(tf + .25 + .36 * i, 'pop', -17, 0, rate=1.0 + .12 * i)          # the files go up: four pops, each a little higher
    ev(T('c10', 'private') + .05, 'thud', -9); typ(T('c10', 'live')); word(T('c10', 'phone'))
    # ---- I: the problems are cut away; for everyone
    a = AT['I']; land(a + .42); [pop(a + .1 * j + .08, j, -18) for j in range(3)]; tr = T('c11', 'remove'); [ev(tr + .22 * j, 'snip', -14) for j in range(3)]; ev(tr + .1, 'whoosh', -15, 1); [land(tr + .22 * j + .64, j) for j in range(3)]; pen(tr + 1.0, .5); b = st('c12') - .2; land(b + .45, 1); ev(T('c12', 'everyone') + .05, 'ding', -15)
    # ---- J: only the beginning; the two videos
    a = AT['J']; ev(a, 'slide', -17); tb = T('c13', 'beginning'); rise(tb + .03, 'riser2', -13, .75); hit(tb + .03, -7); t1, t2 = st('c14') - .2, T('c14', 'hand') - .15; ev(t1 + .42, 'shutter', -15); ev(t2 + .42, 'shutter', -15, 0, rate=1.06); pop(t1 + .47, 0, -17); pop(t2 + .47, 1, -17); typ(t1 + .55, 3); typ(t2 + .55, 3); ev(T('c14', 'channel') + .06, 'ding', -14); ev(T('c14', 'channel') + .06, 'boom', -12)
    m = np.clip(v + F, -1, 1); wav(OUT + '/mix_raw.wav', np.stack([m, m], 1), 2); wav(OUT + '/sfx_only.wav', np.clip(F, -1, 1))
    r = subprocess.run(['ffmpeg', '-v', 'info', '-i', OUT + '/mix_raw.wav', '-af', 'loudnorm=I=-14:TP=-1.5:LRA=11:print_format=json', '-f', 'null', '-'], capture_output=True, text=True).stderr; j = json.loads(r[r.rindex('{'):r.rindex('}') + 1])
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', OUT + '/mix_raw.wav', '-af', f"loudnorm=I=-14:TP=-1.5:LRA=11:measured_I={j['input_i']}:measured_TP={j['input_tp']}:measured_LRA={j['input_lra']}:measured_thresh={j['input_thresh']}:offset={j['target_offset']}:linear=true", '-ar', str(SR), OUT + '/mix.wav'], check=True)
    json.dump(Lg, open(OUT + '/sounds.json', 'w')); sp = np.abs(v) > .02; fr_ = np.sqrt((F[sp] ** 2).mean()); print(len(Lg), 'sounds; effects under the voice while it speaks:', round(20 * math.log10(fr_ / vr), 1), 'dB; loudest effect after the opening vs voice peak', round(20 * math.log10(np.abs(F[int(4.6 * SR):]).max() / vp), 1), 'dB; before levelling', j['input_i'], 'LUFS')
if __name__ == '__main__':
    mode = sys.argv[1]
    if mode == 'sheet':
        ts = [float(x) for x in sys.argv[2:]]; ims = [cv2.resize(picture(t), (324, 576), interpolation=cv2.INTER_AREA) for t in ts]; rows = [np.hstack(ims[i:i + 8] + [np.zeros_like(ims[0])] * (8 - len(ims[i:i + 8]))) for i in range(0, len(ims), 8)]; cv2.imwrite(HERE + '/tmp/sheet1.jpg', np.vstack(rows), [1, 84]); print(len(ims))
    if mode == 'one': cv2.imwrite(HERE + '/tmp/one1.jpg', picture(float(sys.argv[2])), [1, 92])
    if mode == 'times': print({s: round(AT[s], 2) for s in ORDER}, 'end of speech', round(en('c14'), 2))
    if mode == 'render':
        a, b = int(sys.argv[2]), int(sys.argv[3]); o = f'{OUT}/part_{a:05d}.mp4'
        ff = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-', '-c:v', 'libx264', '-crf', '17', '-preset', 'medium', '-pix_fmt', 'yuv420p', o + '.tmp.mp4'], stdin=subprocess.PIPE)
        for n in range(a, b): ff.stdin.write(frame(n).tobytes())
        ff.stdin.close(); assert ff.wait() == 0; os.replace(o + '.tmp.mp4', o); print('made', o)
    if mode == 'sound': sound()
    if mode == 'join':
        ps = sorted(glob.glob(OUT + '/part_*.mp4')); ps = [p for p in ps if not p.endswith('.tmp.mp4')]; open(OUT + '/list.txt', 'w').write(''.join(f"file '{p}'\n" for p in ps)); subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', OUT + '/list.txt', '-c', 'copy', OUT + '/video.mp4'], check=True); sound()
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', OUT + '/video.mp4', '-i', OUT + '/mix.wav', '-map', '0:v', '-map', '1:a', '-c:v', 'copy', '-c:a', 'aac', '-b:a', '192k', '-t', str(TOTAL), '-movflags', '+faststart', OUT + '/final.part.mp4'], check=True); os.replace(OUT + '/final.part.mp4', OUT + '/final.mp4'); os.remove(OUT + '/video.mp4'); print('made', OUT + '/final.mp4')
