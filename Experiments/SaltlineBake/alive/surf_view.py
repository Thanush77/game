"""The surf of Alive.swift as its shader draws it (same lines, flat: the crests' height is shaded, not displaced), seen from the road:
eye 3 m over a road 4 m above the sea, the water's edge 30 m to the left. python3 surf_view.py OUT.jpg"""
import sys, numpy as np, cv2
W, H = 1200, 460; EYE = np.array([0, 0, 7.0]); SKY = np.array([.27, .35, .5]); SUN = np.array([6.4, 6.0, 5.4]) * 0.8; EXPO = 0.62
fr = lambda x: x - np.floor(x); ss = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1)); mix = lambda a, b, t: a + (b - a) * t
def hsh(x, y):
    q = [fr(x * .1031), fr(y * .1031), fr(x * .1031)]; d = q[0] * (q[1] + 33.33) + q[1] * (q[2] + 33.33) + q[2] * (q[0] + 33.33); q = [k + d for k in q]; return fr((q[0] + q[1]) * q[2])
def noise(x, y):
    i, j = np.floor(x), np.floor(y); f, g = x - i, y - j; f = f * f * (3 - 2 * f); g = g * g * (3 - 2 * g)
    return mix(mix(hsh(i, j), hsh(i + 1, j), f), mix(hsh(i, j + 1), hsh(i + 1, j + 1), f), g)
def tone(x): x = np.clip((x * (2.51 * x + .03)) / (x * (2.43 * x + .59) + .14), 0, 1); return np.where(x <= .0031308, 12.92 * x, 1.055 * np.maximum(x, .0031308) ** (1 / 2.4) - .055)
phase = lambda x, a, b, t: x / 13 + t / 6.5 + .55 * noise(a * .021, b * .021) + .18 * noise(a * .09 + 7, b * .09 + 7)
def height(x, f):
    up = np.where(f < .4, 1 - ss(.72, 1.25, f + 1), np.where(f < .72, ss(.54, .72, f), 1 - ss(.72, 1.25, f))); return .55 * up * up * (1 - ss(14, 40, x)) * ss(-.5, 9, x)
def frame(t):
    u, v = np.meshgrid((np.arange(W) - W / 2) / 700, (150 - np.arange(H)) / 700); yaw = np.radians(38); fw = np.array([np.cos(yaw), np.sin(yaw), 0]); rt = np.array([np.sin(yaw), -np.cos(yaw), 0])
    d = fw + u[..., None] * rt + v[..., None] * np.array([0, 0, 1.0]); hit = d[..., 2] < -1e-3; s = np.where(hit, EYE[2] / np.maximum(-d[..., 2], 1e-3), 0)
    a = EYE[0] + d[..., 0] * s; b = EYE[1] + d[..., 1] * s; x = b - 30
    base = np.where((x > 0)[..., None], mix(np.array([.05, .22, .24]), np.array([.02, .09, .13]), ss(0, 50, x)[..., None]), np.array([.42, .36, .27]))
    w = phase(x, a, b, t); f = fr(w); h = height(x, f); front = height(x + .6, fr(w + .6 / 13)) - h; k = np.floor(w + .45)
    n = noise(a * 1.7 + t * .25, b * 1.7 - t * .18) * .62 + noise(a * 5.3 - t * .4, b * 5.3) * .38; brk = noise(a * .055 + k * 7.31, b * .055 + k * 7.31)
    e0, e1 = mix(9, 20, brk), mix(6, 14, brk); q = np.clip((x - e0) / (e1 - e0), 0, 1); broke = q * q * (3 - 2 * q); age = np.where(f > .72, f - .72, np.where(f < .5, f + .28, 0)); face = ss(.55, .62, f) * (1 - ss(.72, .8, f))
    foam = np.maximum(face * ss(.12, .42, n + .25), ss(.3, .52, n - age * 1.05)) * broke
    A = np.clip(foam, 0, 1) * .92; g = np.clip(np.clip(front * 7, 0, 1) * .5 + h * .55, 0, 1) * (1 - A); white = np.array([.86, .88, .87]); alb = mix(np.array([.03, .2, .19]), white, (A / np.maximum(A + g, 1e-3))[..., None]); A = (A + g) * (1 - ss(30, 39, x))
    s_ = fr(phase(0, a, b, t) + .28); reach = .6 + (3.2 + 2.6 * brk) * np.sin(np.pi * s_ ** .62) + .5 * (n - .5); edge = reach + x
    lace = np.clip(ss(.42, .62, n) * np.exp(-np.maximum(edge, 0) * .7) + (1 - ss(.06, .28, edge)) * ss(.2, .45, n + .12), 0, 1) * .85; film = .32 * ss(0, .3, edge); B = lace + film * (1 - lace); balb = mix(np.array([.07, .075, .07]), white, (lace / np.maximum(B, 1e-3))[..., None]); B = np.where(edge < 0, 0, B)
    land = x < 1; A = np.where(x < -8, 0, np.where(land, B, A)); alb = np.where(land[..., None], balb, alb)
    lit = lambda c, k_=1.0: tone(c * (SKY + SUN / np.pi * k_) * EXPO)
    im = mix(lit(base), lit(alb, (.8 + .2 * np.clip(1 - front * 3, 0, 1))[..., None]), A[..., None]); return np.where(hit[..., None], im, np.array([.62, .72, .82]))
cv2.imwrite(sys.argv[1], (np.vstack([frame(20.0), frame(22.2)])[..., ::-1] * 255).clip(0, 255).astype(np.uint8))
