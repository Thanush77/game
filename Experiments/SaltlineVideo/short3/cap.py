# The Shorts' captions: the words follow the voice (each word's time comes from listening to the take).
import re, difflib
from eng import *

NUM = {'120': ['one', 'hundred', 'and', 'twenty'], '25%': ['twentyfive', 'percent'], '75%': ['seventyfive', 'percent'], '20': ['twenty'], '25': ['twentyfive'], '75': ['seventyfive'],
       'handcam': ['hand', 'cam'], '120fps': ['one', 'hundred', 'and', 'twenty', 'fps']}
def norm(w): return re.sub(r'[^a-z0-9%]', '', w.lower())

def word_times(spoken, heard, dur):
    """When each word of the written line is said. heard: [[word, t0, t1], ...] from the listening model (may write '120' for 'one hundred and twenty')."""
    sp = spoken.split(); sn = [norm(w) for w in sp]; hn, ht = [], []
    for w, a, b in heard:
        n = norm(w); parts = NUM.get(n, [n]) if n else []
        for i, p in enumerate(parts): hn.append(p); ht.append((a + (b - a) * i / len(parts), a + (b - a) * (i + 1) / len(parts)))
    T = [None] * len(sp)
    for tag, i0, i1, j0, j1 in difflib.SequenceMatcher(None, sn, hn, autojunk=False).get_opcodes():
        if tag == 'equal':
            for k in range(i1 - i0): T[i0 + k] = ht[j0 + k]
        elif tag == 'replace' and (i1 - i0) == (j1 - j0):
            for k in range(i1 - i0): T[i0 + k] = ht[j0 + k]
        elif tag == 'replace' and j1 > j0:                             # different number of words: share the heard stretch evenly
            a, b = ht[j0][0], ht[j1 - 1][1]
            for k in range(i1 - i0): T[i0 + k] = (a + (b - a) * k / (i1 - i0), a + (b - a) * (k + 1) / (i1 - i0))
    known = [(i, t) for i, t in enumerate(T) if t]                     # fill the gaps between known words
    if not known: return [(dur * i / len(sp), dur * (i + 1) / len(sp)) for i in range(len(sp))]
    for i in range(len(sp)):
        if T[i]: continue
        prev = max([k for k, _ in known if k < i], default=None); nxt = min([k for k, _ in known if k > i], default=None)
        a = T[prev][1] if prev is not None else 0.0; b = T[nxt][0] if nxt is not None else dur
        lo = (prev if prev is not None else -1) + 1; hi = (nxt if nxt is not None else len(sp)); n = hi - lo
        T[i] = (a + (b - a) * (i - lo) / n, a + (b - a) * (i - lo + 1) / n)
    return T

EMPH = re.compile(r"^(120|fps|25%|75%|20|iphone|cooler|quarter|private|cloud|unused|free|imagine)[.,?!]*$", re.I)

def tokens(spoken, heard, dur, t_at=0.0, tempo=1.0):
    """The words as they are shown (120, 25%, 20 minutes, hand-cam), each with the time it is said in the Short."""
    sp = spoken.split(); T = word_times(spoken, heard, dur); out = []; i = 0
    def put(s, a, b): out.append(dict(s=s, t0=t_at + a / tempo, t1=t_at + b / tempo, em=bool(EMPH.match(s))))
    while i < len(sp):
        n4 = [norm(w) for w in sp[i:i + 4]]; n2 = n4[:2]
        if n4 == ['one', 'hundred', 'and', 'twenty']: put('120' + re.sub(r'[A-Za-z]', '', sp[i + 3]), T[i][0], T[i + 3][1]); i += 4
        elif n2 == ['twentyfive', 'percent']: put('25%' + re.sub(r'[A-Za-z%]', '', sp[i + 1]), T[i][0], T[i + 1][1]); i += 2
        elif n2 == ['seventyfive', 'percent']: put('75%' + re.sub(r'[A-Za-z%]', '', sp[i + 1]), T[i][0], T[i + 1][1]); i += 2
        elif n2 == ['hand', 'cam']: put('hand-cam', T[i][0], T[i + 1][1]); i += 2
        elif n4[0] == 'twenty' and len(n4) > 1 and n4[1] == 'minutes': put('20', *T[i]); i += 1
        else: put(sp[i], *T[i]); i += 1
    return out

def up(s): return re.sub('IPHONE', 'iPHONE', s.upper())

def chunks(toks, maxc=15, maxw=3):
    """Groups of a few words that are shown together. A group ends at a comma, full stop or question mark."""
    out, cur = [], []
    for k in toks:
        if cur and (len(' '.join(x['s'] for x in cur)) + 1 + len(k['s']) > maxc or len(cur) >= maxw): out.append(cur); cur = []
        cur.append(k)
        if re.search(r'[.,?!]$', k['s']): out.append(cur); cur = []
    if cur: out.append(cur)
    return out

def lines_of(toks, maxc=22):
    """The sentence broken into lines no longer than maxc letters."""
    out, cur = [], []
    for k in toks:
        if cur and len(' '.join(x['s'] for x in cur)) + 1 + len(k['s']) > maxc: out.append(cur); cur = []
        cur.append(k)
    if cur: out.append(cur)
    return out

# ---------------------------------------------------------------- styles
def pop(dst, toks, t, cy=1130, name='black', size=104, ink=(255, 255, 255), acc=(255, 204, 0), maxc=15, maxw=3, stroke=7, upper=True, gap=None, hold=.25, cx=W / 2 - 20, big=1.18, maxwpx=860):
    """A few words at a time, large. The word being said is in the accent colour; key words are larger."""
    ch = chunks(toks, maxc, maxw); gap = size * .30 + stroke * 2 if gap is None else gap
    for i, c in enumerate(ch):
        t0 = c[0]['t0'] - .05; t1 = ch[i + 1][0]['t0'] - .05 if i + 1 < len(ch) else c[-1]['t1'] + hold
        if i == 0 and t0 < .35: t0 = -.3                                # a Short's first words are on its very first frame
        if not (t0 <= t < t1): continue
        k = back(prog(t, t0, .16), 2.2); sc = lerp(.72, 1.0, k); op = prog(t, t0, .07); sps = []
        for w in c:
            said = t >= w['t0'] - .03; s = up(w['s']) if upper else w['s']; col = acc if (w['em'] or (said and t < w['t1'] + .05)) else ink
            sps.append((text(s, name, int(size * (big if w['em'] else 1)), col, stroke=stroke, shadow=10), w))
        tw = sum(s.adv for s, _ in sps) + gap * (len(sps) - 1)
        rows = [sps] if tw <= maxwpx or len(sps) == 1 else [sps[:(len(sps) + 1) // 2], sps[(len(sps) + 1) // 2:]]
        rh = size * 1.10; y = cy - rh * len(rows) / 2 - size * .08
        for row in rows:
            rw = sum(s.adv for s, _ in row) + gap * (len(row) - 1); x = cx - rw * sc / 2; ra = max(s.asc for s, _ in row)
            for s, w in row:
                bump = 1 + .10 * pulse(t, w['t0'] - .03, .22); yy = y + (ra - s.asc) * sc
                blit(dst, s, x + (s.dx + s.w / 2) * sc, yy + (s.dy + s.h / 2) * sc, op, sc * bump, 'c'); x += (s.adv + gap) * sc
            y += rh

def oneword(dst, toks, t, cy=1100, name='anton', maxpx=820, maxsize=250, ink=(255, 255, 255), acc=(255, 140, 40), hold=.22, cx=W / 2 - 20, stroke=0, upper=True, join=7):
    """One or two short words at a time, very large."""
    ch = chunks(toks, join, 2)
    for i, c in enumerate(ch):
        t0 = c[0]['t0'] - .05; t1 = ch[i + 1][0]['t0'] - .05 if i + 1 < len(ch) else c[-1]['t1'] + hold
        if i == 0 and t0 < .35: t0 = -.3                                # a Short's first words are on its very first frame
        if not (t0 <= t < t1): continue
        s = ' '.join(up(w['s']) if upper else w['s'] for w in c); em = any(w['em'] for w in c)
        sp, sz = fit(s, name, maxpx, fill=acc if em else ink, stroke=stroke, shadow=12);
        if sz > maxsize: sp = text(s, name, maxsize, acc if em else ink, stroke=stroke, shadow=12)
        k = back(prog(t, t0, .14), 2.6); blit(dst, sp, cx, cy, prog(t, t0, .06), lerp(.6, 1, k), 'c')

def kara(dst, toks, t, y=1010, name='archivo', size=62, ink=(150, 158, 176), acc=(190, 240, 80), lit=(255, 255, 255), maxc=24, x=70, lh=1.24, upper=False, t_in=None, t_out=None):
    """The whole sentence, left aligned; each word lights as it is said."""
    t_in = toks[0]['t0'] - .12 if t_in is None else t_in; t_out = toks[-1]['t1'] + .3 if t_out is None else t_out
    if t_in < .35: t_in = -.3
    if not (t_in <= t < t_out): return
    op = prog(t, t_in, .12) * (1 - prog(t, t_out - .10, .10))
    for r, row in enumerate(lines_of(toks, maxc)):
        xx = x
        for w in row:
            said = t >= w['t0'] - .03; col = (acc if w['em'] else lit) if said else ink
            s = text(up(w['s']) if upper else w['s'], name, size, col, shadow=6); put(dst, s, xx, y + r * size * lh, op); xx += s.adv + size * .30

def typed(dst, toks, t, y=1040, name='mono', size=58, ink=(190, 240, 255), acc=(120, 255, 240), maxc=24, x=70, lh=1.25, t_out=None, maxrows=3):
    """Typed out letter by letter as the words are said, with a block cursor; a few lines at a time."""
    t_in = toks[0]['t0'] - .08; t_out = toks[-1]['t1'] + .3 if t_out is None else t_out
    if not (t_in <= t < t_out): return
    op = 1 - prog(t, t_out - .10, .10); cur = None; cw = font(name, size).getlength('M'); rows = lines_of(toks, maxc); pages = [rows[i:i + maxrows] for i in range(0, len(rows), maxrows)]
    pg = [p for p in pages if t >= p[0][0]['t0'] - .06] or [pages[0]]
    for r, row in enumerate(pg[-1]):
        xx = x
        for w in row:
            k = prog(t, w['t0'] - .04, max(.08, (w['t1'] - w['t0']) * .7)); n = int(math.ceil(len(w['s']) * k))
            if n > 0: s = text(up(w['s'])[:n], name, size, acc if w['em'] else ink, shadow=6); put(dst, s, xx, y + r * size * lh, op); cur = (xx + n * cw + 4, y + r * size * lh)
            xx += (len(w['s']) + 1) * cw
    if cur and int(t * 3.2) % 2 == 0: blit(dst, rrect(int(size * .5), int(size * .86), 3, acc, 1.0), cur[0], cur[1] + size * .16, op)

def soft_lines(dst, toks, t, cy=1120, name='bold', size=72, ink=(255, 255, 255), acc=(255, 190, 120), maxc=20, lh=1.16, cx=W / 2 - 20, t_out=None, stroke=5, maxrows=2):
    """The sentence in centred lines, two at a time; each word fades in as it is said."""
    t_out = toks[-1]['t1'] + .35 if t_out is None else t_out
    if t >= t_out or t < toks[0]['t0'] - .1: return
    rows = lines_of(toks, maxc); pages = [rows[i:i + maxrows] for i in range(0, len(rows), maxrows)]; sp_ = size * .27
    for pi, pg in enumerate(pages):
        p0 = pg[0][0]['t0'] - .08; p1 = pages[pi + 1][0][0]['t0'] - .08 if pi + 1 < len(pages) else t_out
        if not (p0 <= t < p1): continue
        op_all = 1 - prog(t, p1 - .10, .10); y = cy - len(pg) * size * lh / 2
        for row in pg:
            sps = [text(w['s'], name, size, acc if w['em'] else ink, stroke=stroke, shadow=12, shadow_op=.9) for w in row]; rw = sum(s.adv for s in sps) + sp_ * (len(sps) - 1); x = cx - rw / 2
            for s, w in zip(sps, row):
                k = eo(prog(t, w['t0'] - .06, .22)); put(dst, s, x, y + (1 - k) * 14, k * op_all); x += s.adv + sp_
            y += size * lh

def stack(dst, toks, t, y0=330, name='black', width=900, ink=(255, 255, 255), acc=(255, 60, 60), maxc=12, x=64, maxrows=4, maxsize=210, gap=8, t_out=None, bottom=1480):
    """Big lines that fill the width and pile up, each line arriving as it is said."""
    t_out = toks[-1]['t1'] + .35 if t_out is None else t_out
    if not toks or t >= t_out or t < toks[0]['t0'] - .1: return
    rows = lines_of(toks, maxc); pages = [rows[i:i + maxrows] for i in range(0, len(rows), maxrows)]
    for pi, pg in enumerate(pages):
        p0 = pg[0][0]['t0'] - .06; p1 = pages[pi + 1][0][0]['t0'] - .06 if pi + 1 < len(pages) else t_out
        if not (p0 <= t < p1): continue
        y = y0; op_all = 1 - prog(t, p1 - .10, .10)
        for row in pg:
            s = up(' '.join(w['s'] for w in row)); em = any(w['em'] for w in row); sp, sz = fit(s, name, width, fill=acc if em else ink, shadow=8)
            if sz > maxsize: sp = text(s, name, maxsize, acc if em else ink, shadow=8)
            k = eo(prog(t, row[0]['t0'] - .06, .18))
            if k > 0 and y + sp.h <= bottom + 40: blit(dst, sp, x - (1 - k) * 90, y, k * op_all)
            y += sp.h + gap
