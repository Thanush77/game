# One file to choose the voice by ear: the same opening lines in several voices, each under a big number.  python3 -I voicetest.py
import json, subprocess, numpy as np, cv2, os
from PIL import Image, ImageDraw, ImageFont
HERE = '/home/claude/w/shorts3'; OUT = HERE + '/out4'; SR = 48000; W, H, FPS = 1080, 1920, 30
V = json.load(open(HERE + '/tmp/v3_takes.json'))['V']
PICK = [('cb_defn1', .90), ('kk_georges', 1), ('or_zac2', 1), ('kk_liams', 1), ('kk_feonyxs', 1), ('kk_fenrirs', 1)]          # (voice, speed): six different men, in an order that keeps neighbours unlike each other
LN = ['p1', 'p2', 'p3']; GAP = .40; LEAD = 1.0; BETWEEN = .9
F = '/usr/share/fonts/opentype/inter/'
def font(n, s): return ImageFont.truetype(F + n, s)
def rd(f, af=None): return np.frombuffer(subprocess.run(['ffmpeg', '-v', 'error', '-i', f] + (['-af', af] if af else []) + ['-ac', '1', '-ar', str(SR), '-f', 'f32le', '-'], capture_output=True).stdout, np.float32).copy()
def wrap(d, s, f, w):
    out = []; cur = ''
    for x in s.split():
        t = (cur + ' ' + x).strip()
        if d.textlength(t, font=f) <= w: cur = t
        else: out.append(cur); cur = x
    return out + [cur]
yy, xx = np.mgrid[0:H, 0:W].astype(np.float32); g = np.clip(1 - np.hypot((xx - W / 2) / 900, (yy - 700) / 1100), 0, 1) ** 1.6
BG = np.dstack([14 + 34 * g, 14 + 32 * g, 16 + 30 * g]).astype(np.uint8)
def card(num, total, said, now):
    im = Image.fromarray(BG.copy()); d = ImageDraw.Draw(im)
    if num:
        t = 'V O I C E'; f = font('Inter-SemiBold.otf', 44); d.text(((W - d.textlength(t, font=f)) / 2, 470), t, font=f, fill=(170, 170, 176))
        f = font('InterDisplay-Black.otf', 520); t = str(num); d.text(((W - d.textlength(t, font=f)) / 2, 500), t, font=f, fill=(255, 176, 80))
        f = font('Inter-Medium.otf', 34); t = f'{num} of {total}'; d.text(((W - d.textlength(t, font=f)) / 2, 1120), t, font=f, fill=(120, 120, 128))
        f = font('Inter-SemiBold.otf', 50); y = 1240
        for i, s in enumerate(said):
            for l in wrap(d, s, f, 880): d.text(((W - d.textlength(l, font=f)) / 2, y), l, font=f, fill=(255, 255, 255) if i == now else (110, 110, 116)); y += 66
            y += 22
    else:
        f = font('InterDisplay-Black.otf', 120); t = 'VOICE TEST'; d.text(((W - d.textlength(t, font=f)) / 2, 700), t, font=f, fill=(255, 255, 255))
        f = font('Inter-Medium.otf', 46)
        for k, t in enumerate([f'{total} voices, the same lines.', 'Tell me the number you like.']): d.text(((W - d.textlength(t, font=f)) / 2, 880 + 70 * k), t, font=f, fill=(170, 170, 176))
    return np.asarray(im)[:, :, ::-1]
audio = [np.zeros(int(1.8 * SR), np.float32)]; seg = [(None, None, 1.8)]; t = 1.8; log = []
for n, (v, sp) in enumerate(PICK, 1):
    T = {r['line']: r for r in V[v]}; audio.append(np.zeros(int(LEAD * SR), np.float32)); seg.append((n, -1, LEAD)); t += LEAD
    for i, l in enumerate(LN):
        r = T[l]; assert r['ok'], (v, l, r['heard']); x = rd(r['dir'] + '/' + r['file'], f'atempo={sp}' if sp != 1 else None); x = x / (np.sqrt((x[np.abs(x) > .02] ** 2).mean()) + 1e-9) * .10; x = np.tanh(x / .9) * .9
        f = int(.006 * SR); x[:f] *= np.linspace(0, 1, f); x[-f:] *= np.linspace(1, 0, f); x = np.concatenate([x, np.zeros(int((GAP if i < len(LN) - 1 else BETWEEN) * SR), np.float32)]); audio.append(x); seg.append((n, i, len(x) / SR)); log.append((n, v, l, round(t, 2), round(len(x) / SR, 2))); t += len(x) / SR
a = np.concatenate(audio); sf = OUT + '/raw.wav'
subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'f32le', '-ar', str(SR), '-ac', '1', '-i', '-', '-af', 'highpass=f=75,acompressor=threshold=-22dB:ratio=2.2:attack=6:release=140:makeup=1.5,loudnorm=I=-15:TP=-1.5:LRA=11', '-ar', str(SR), sf], input=a.tobytes(), check=True)
vw = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-', '-i', sf, '-c:v', 'libx264', '-crf', '20', '-preset', 'veryfast', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '192k', '-shortest', OUT + '/tmp_voicetest.mp4'], stdin=subprocess.PIPE)
said = [dict((r['line'], r['text']) for r in V[PICK[0][0]])[l] for l in LN]; done = 0.0; nf = 0
for n, i, dur in seg:
    im = card(n, len(PICK), said, i).tobytes(); done += dur; k = int(round(done * FPS)) - nf
    for _ in range(k): vw.stdin.write(im)
    nf += k
vw.stdin.close(); assert vw.wait() == 0; os.replace(OUT + '/tmp_voicetest.mp4', OUT + '/voicetest.mp4')
cv2.imwrite(HERE + '/tmp/vt.jpg', np.hstack([cv2.resize(card(None, len(PICK), said, -1), (540, 960)), cv2.resize(card(3, len(PICK), said, 1), (540, 960))]), [1, 90])
print('length', round(t, 1), 's'); [print(x) for x in log]
