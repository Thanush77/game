"""The open world's carts: a covered merchant wagon drawn by a horse, with a driver, built here from simple shapes and baked as
skins (8-frame walk: the horse's legs move) into the 'car' slot of an existing skins.pgs.

    python3 bake_cart.py IN_SKINS OUT_SKINS
"""
import json, math, struct, sys, zlib
from pathlib import Path
import numpy as np
sys.argv_saved = list(sys.argv); sys.argv = sys.argv[:1]
import bake_skins as B
sys.argv = sys.argv_saved

FRAMES = 8


def srgb_lin(c): return np.power(np.asarray(c, float), 2.2)


class Mesh:
    def __init__(self): self.p, self.n, self.c, self.f = [], [], [], []
    def add(self, p, n, f, colour):
        o = sum(len(x) for x in self.p); self.p.append(np.asarray(p, float)); self.n.append(np.asarray(n, float)); self.f.append(np.asarray(f) + o)
        self.c.append(np.tile(srgb_lin(colour), (len(p), 1)))
    def box(self, lo, hi, colour, M=np.eye(4)):
        lo, hi = np.asarray(lo, float), np.asarray(hi, float); P, N, F = [], [], []
        for ax in range(3):
            for s in (0, 1):
                n = np.zeros(3); n[ax] = 1 if s else -1; a, b = [k for k in range(3) if k != ax]
                q = []
                for u, v in ((0, 0), (1, 0), (1, 1), (0, 1)):
                    x = np.zeros(3); x[ax] = hi[ax] if s else lo[ax]; x[a] = (lo[a], hi[a])[u]; x[b] = (lo[b], hi[b])[v]; q.append(x)
                o = len(P); P += q; N += [n] * 4; F += [[o, o + 1, o + 2], [o, o + 2, o + 3]]
        P = (M @ np.c_[np.array(P), np.ones(len(P))].T).T[:, :3]; N = (M[:3, :3] @ np.array(N).T).T
        self.add(P, N, F, colour)
    def ellipsoid(self, c, r, colour, M=np.eye(4), seg=12, rings=8):
        P, N, F = [], [], []
        for i in range(rings + 1):
            th = math.pi * i / rings
            for j in range(seg):
                ph = 2 * math.pi * j / seg; d = np.array([math.sin(th) * math.cos(ph), math.sin(th) * math.sin(ph), math.cos(th)])
                P.append(np.asarray(c) + d * r); N.append(d / np.asarray(r) / np.linalg.norm(d / np.asarray(r)))
        for i in range(rings):
            for j in range(seg):
                a, b, cc, d = i * seg + j, i * seg + (j + 1) % seg, (i + 1) * seg + j, (i + 1) * seg + (j + 1) % seg; F += [[a, cc, b], [b, cc, d]]
        P = (M @ np.c_[np.array(P), np.ones(len(P))].T).T[:, :3]; N = (M[:3, :3] @ np.array(N).T).T
        self.add(P, N, F, colour)
    def cylinder(self, a, b, r, colour, seg=10):
        a, b = np.asarray(a, float), np.asarray(b, float); ax = b - a; L = np.linalg.norm(ax); ax /= L
        u = np.cross(ax, [0, 0, 1] if abs(ax[2]) < 0.9 else [1, 0, 0]); u /= np.linalg.norm(u); v = np.cross(ax, u); P, N, F = [], [], []
        for j in range(seg):
            ph = 2 * math.pi * j / seg; d = u * math.cos(ph) + v * math.sin(ph); P += [a + d * r, b + d * r]; N += [d, d]
        for j in range(seg):
            k = (j + 1) % seg; F += [[2 * j, 2 * k, 2 * j + 1], [2 * k, 2 * k + 1, 2 * j + 1]]
        self.add(P, N, F, colour)
    def done(self):
        p = np.concatenate(self.p); n = np.concatenate(self.n); n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
        return p, n, np.zeros((len(p), 2)), np.concatenate(self.c), np.concatenate(self.f).astype(np.int64)


def rot_y(a, pivot):
    c, s = math.cos(a), math.sin(a); M = np.eye(4); M[:3, :3] = [[c, 0, s], [0, 1, 0], [-s, 0, c]]
    T = np.eye(4); T[:3, 3] = pivot; Ti = np.eye(4); Ti[:3, 3] = -np.asarray(pivot); return T @ M @ Ti


def wagon(frame):
    m = Mesh(); wood = (0.42, 0.28, 0.16); dark = (0.18, 0.12, 0.08); canvas = (0.82, 0.76, 0.62); horse = (0.36, 0.22, 0.12); mane = (0.10, 0.07, 0.05)
    m.box([-150, -40, 30], [10, 40, 38], wood)                                           # bed
    for y in (-40, 37): m.box([-150, y, 38], [10, y + 3, 64], wood)                      # sides
    m.box([-150, -40, 38], [-147, 40, 64], wood); m.box([7, -40, 38], [10, 40, 64], wood)
    for k in range(9):                                                                   # canvas hoop cover
        a0, a1 = math.pi * k / 9, math.pi * (k + 1) / 9
        y0, z0, y1, z1 = -42 * math.cos(a0), 64 + 44 * math.sin(a0), -42 * math.cos(a1), 64 + 44 * math.sin(a1)
        nm = np.array([0, -math.cos((a0 + a1) / 2), math.sin((a0 + a1) / 2)])
        m.add([[-145, y0, z0], [-10, y0, z0], [-10, y1, z1], [-145, y1, z1]], [nm] * 4, [[0, 1, 2], [0, 2, 3]], canvas)
    for x in (-120, -25):                                                                # wheels and axles
        for y in (-47, 47):
            m.cylinder([x, y - 3, 24], [x, y + 3, 24], 24, dark, seg=14)
        m.cylinder([x, -47, 24], [x, 47, 24], 3, dark)
    for y in (-22, 22): m.cylinder([10, y, 40], [92, y, 52], 2.5, wood)                  # shafts
    m.box([-8, -14, 38], [6, 14, 56], wood)                                              # driver's seat and driver
    m.cylinder([-2, 0, 56], [-2, 0, 88], 10, (0.30, 0.36, 0.22)); m.ellipsoid([-2, 0, 96], [7, 7, 8], (0.80, 0.62, 0.50))
    m.cylinder([-2, -8, 80], [18, -12, 64], 3, (0.30, 0.36, 0.22)); m.cylinder([-2, 8, 80], [18, 12, 64], 3, (0.30, 0.36, 0.22))
    # horse: body, neck, head, tail, legs that swing through a walk (left hind, left fore, right hind, right fore a quarter apart)
    m.ellipsoid([108, 0, 74], [44, 16, 18], horse)
    m.cylinder([138, 0, 80], [158, 0, 108], 9, horse); m.ellipsoid([168, 0, 108], [16, 7, 8], horse); m.box([136, -2, 84], [158, 2, 112], mane)
    m.cylinder([66, 0, 82], [52, 0, 46], 3.5, mane)
    ph = 2 * math.pi * frame / FRAMES
    for (x, y, off) in ((76, -9, 0.0), (138, -9, 0.25), (76, 9, 0.5), (138, 9, 0.75)):
        a = 0.42 * math.sin(ph + 2 * math.pi * off); top = [x, y, 64]
        M = rot_y(a, top); foot = (M @ np.array([x, y, 2, 1]))[:3]; knee = (M @ np.array([x, y, 32, 1]))[:3]
        bend = rot_y(-0.5 * max(0, math.sin(ph + 2 * math.pi * off)), knee); foot = (bend @ np.r_[foot, 1])[:3]
        m.cylinder(top, knee, 4.8, horse); m.cylinder(knee, foot, 3.6, horse); m.box(foot - [3, 3, 2], foot + [3, 3, 2], mane)
    p, n, uv, c, f = m.done(); p[:, 0] -= 10                                             # centre the whole length on the origin
    return p, n, uv, c, f


def main():
    src, dst = Path(sys.argv[1]), Path(sys.argv[2])
    import mitsuba as mi
    mi.set_variant('llvm_ad_rgb')
    raw = src.read_bytes(); hl = struct.unpack('<I', raw[4:8])[0]; h = json.loads(raw[8:8 + hl]); blobs = bytearray(raw[8 + hl:])
    B.posed = lambda model, blob, f: wagon(f)
    views, size, ss = 32, 256, 2
    frames, radius, height, cs, ss_ = B.bake_model(mi, 'car', {'clips': [{'first': 0, 'frames': FRAMES, 'fps': 8.0}], 'texture': None}, None, views, size, 1, ss)
    def put(b):
        c = zlib.compressobj(6, zlib.DEFLATED, -15); z = c.compress(bytes(b)) + c.flush(); o = len(blobs); blobs.extend(z); return [o, len(z), len(b)]
    hgt, wid = cs[0].shape[:2]
    h['models']['car'] = {'views': views, 'frames': len(frames), 'width': wid, 'height': hgt, 'radius': radius, 'cardHeight': height,
                          'clips': [{'first': 0, 'frames': len(frames), 'fps': 8.0}], 'colour': put(np.stack(cs).tobytes()), 'shape': put(np.stack(ss_).tobytes())}
    header = json.dumps(h).encode(); dst.write_bytes(b'PGS1' + struct.pack('<I', len(header)) + header + bytes(blobs))
    from PIL import Image
    Image.fromarray(np.concatenate([cs[0][..., :3], cs[FRAMES * 0 + 8 if len(cs) > 8 else 0][..., :3]], 1)).save(dst.with_suffix('.png'))
    print('wagon: radius', round(radius), 'height', round(height), 'slices', len(cs), wid, 'x', hgt, '->', dst, dst.stat().st_size)


if __name__ == '__main__': main()
