"""SALTLINE playback: the beach and the sea's edge, live (26 December 2026).  python3 coast.py OUT/coast.bin   (20 s, no cloud)
The pictures' own shore is a scanned slab of sand 3 to 4 m high that hides the water's edge, and none at all from y = 4000 on; so nowhere from the road was there a beach with a sea running up on it. This lays one: the line where the
water ends (LINE, x for every 20 m of y), found from what 334 pictures show (their depths thrown on a map from above): it lies so that the sand takes half of the band between the first sand and the first water the road sees.
coast.bin: "CST1", w, h, n (int32), x0, y0, metres a pixel, 0 (float32); w x h pairs of uint16: how far seaward of that line (metres, -64 to 256), how much of the shore (sand or water, not the bank before it) the road sees there;
below them (y 3440 to 4000, x -50 to 130, a metre each: coast-slab.png) how high the pictures' own slab of sand lies (0 to 8 m) and where it is sand, so that the stones on it stay;
then a tile n x n of four bytes, all its levels: foam's lace, broad patches (both evenly spread over 0 to 255), the light on the sand's hummocks and ripples, shells, stones and weed (128: none)."""
import os, sys, struct, numpy as np
from scipy.ndimage import gaussian_filter, gaussian_filter1d, zoom
from scipy.spatial import cKDTree
EDGE = [78, 78, 78, 78, 79, 83, 88, 92, 96, 100, 103, 106, 109, 112, 113, 115, 116, 116, 115, 114, 112, 110, 107, 105, 101, 98, 94, 90, 87, 83, 79, 76, 72, 69, 67, 65, 63, 62, 62, 63, 64, 67, 70, 73, 77, 82, 87, 92, 98, 104, 110, 117, 124, 130, 130, 130, 130]
FAR = [-64, -64, -64, -63, -61, -58, -54, -50, -46, -43, -39, -36, -34, -32, -30, -29, -28, -28, -29, -30, -32, -34, -37, -40, -43, -46, -50, -54, -58, -63, -67, -71, -75, -79, -83, -87, -91, -95, -98, -101, -102, -101, -98, -95, -91, -87, -82, -76, -71, -65, -58, -51, -45, -41, -39, -39, -39]          # (-> LINE until 26 December, noon: 110 to 190 m of bare sand, and the sea a thin strip behind it: Andrew, 'so dead, not even alive')
NEAR = [-27, -30, -30, -29, -28, -25, -21, -15, -7, 3, 11, 14, 15, 14, 12, 14, 14, 12, 7, 2, -1, 0, 3, 6, 5, 4, 1, 0, 1, 0, -4, -12, -22, -29, -31, -30, -28, -28, -28, -26, -22, -14, -8, -4, -4, -5, -4, -1, 5, 12, 16, 21, 28, 37, 43, 49, 52]          # (-> LINE from 26 December, 07:00 to noon, but coast.bin was never made from it: the file in the repository and on the phone was FAR's. The breakers near by, but over the rail, from the side, hardly any sand was left)
LINE = [-64, -60, -53, -43, -31, -25, -21, -15, -7, 3, 4, 4, 6, 2, -2, -11, -18, -22, -23, -25, -27, -28, -31, -35, -37, -40, -44, -49, -54, -57, -60, -62, -63, -65, -66, -68, -70, -72, -74, -75, -76, -77, -76, -76, -75, -74, -73, -71, -70, -65, -58, -51, -42, -33, -25, -20, -17]          # (between the two. Of the shore the phone's own camera sees over the rail, 120 m into the water counted, sand is some 78 % looking along the road, 64 % at 33 degrees, 32 to 44 % from the side; FAR: 80, 69, 47 to 54; NEAR: 60, 40, 17 to 20. Medians of 20 places, by the pictures' depths)
def lines():
    y = np.arange(3280, 4721, 0.5); at = np.arange(len(LINE)) * 20.0 + 3440; l = gaussian_filter1d(np.interp(y, at, LINE), 28); e = gaussian_filter1d(np.interp(y, at, EDGE), 16)
    l += 1.5 * np.sin(y * 0.155 + 1.1 * np.sin(y * 0.041)) + 1.0 * np.sin(y * 0.29 + 1.7 * np.sin(y * 0.067) + 1.0); return y, l, np.maximum(e, l + 6.0)          # (a beach's cusps, 20 to 40 m from horn to horn)
def ranks(a): o = np.argsort(a, axis=None); r = np.empty(a.size, np.float32); r[o] = np.linspace(0, 1, a.size); return r.reshape(a.shape)
def noise(n, seed, power, stretch=1.0):
    r = np.random.RandomState(seed); fy = np.fft.fftfreq(n)[:, None] * n; fx = np.fft.fftfreq(n)[None, :] * n; k = np.hypot(fx * stretch, fy); k[0, 0] = 1e9
    a = np.fft.ifft2(np.fft.fft2(r.randn(n, n)) * k ** -power).real; return (a - a.mean()) / a.std()
def cells(n, count, seed, wx, wy):          # how near the border between two cells (1: on it), round the tile
    r = np.random.RandomState(seed); p = r.rand(count, 2); q = np.concatenate([p + [i, j] for i in (-1, 0, 1) for j in (-1, 0, 1)]); g = (np.arange(n) + 0.5) / n; x, y = np.meshgrid(g, g); d, _ = cKDTree(q).query(np.stack([(x + wx).ravel(), (y + wy).ravel()], -1), k=2)
    e = (d[:, 1] - d[:, 0]).reshape(n, n) * np.sqrt(count); return np.exp(-e * 3.2)
def tile(n=512):
    wx, wy = noise(n, 1, 1.7) * 0.012, noise(n, 2, 1.7) * 0.012; b = noise(n, 3, 1.5)
    lace = ranks(1.0 * cells(n, 60, 4, wx * 2, wy * 2) + 0.75 * cells(n, 330, 5, wx, wy) + 0.4 * cells(n, 1500, 6, wx, wy) + 0.28 * b); broad = ranks(noise(n, 7, 1.35))
    h = 0.055 * noise(n, 8, 1.55) + 0.010 * noise(n, 9, 0.9); g = np.arange(n) / n; x, y = np.meshgrid(g, g); h += 0.010 * np.sin(6.2831853 * (17 * x + 3 * y) + 2.6 * noise(n, 10, 1.9)) * (0.4 + 0.6 * broad)          # (wind ripples)
    r = np.random.RandomState(11); pit = np.zeros((n, n)); pit[r.randint(0, n, 700), r.randint(0, n, 700)] = 1; h -= 0.9 * gaussian_filter(pit, 3.2, mode='wrap')          # (trodden)
    s = np.array([-0.37489, 0.55580]); lx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * n / 2; ly = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * n / 2; light = -(lx * s[0] + ly * s[1]) / 0.742; light = np.tanh(light / light.std() * 0.55)
    p = np.zeros((n, n)); 
    for k, much, wide in ((900, 1.0, 0.7), (260, -1.3, 1.0), (90, -1.6, 1.7), (60, 1.4, 1.2)): a = np.zeros((n, n)); a[r.randint(0, n, k), r.randint(0, n, k)] = 1; a = gaussian_filter(a, wide, mode='wrap'); p += much * a / a.max()
    return np.stack([lace * 255, broad * 255, 128 + 110 * light, 128 + 110 * np.clip(p, -1, 1)], -1)
def png(f):          # (8 bits, red green blue, written by OpenCV)
    import cv2; return cv2.imread(f)[..., [1, 2, 0]]
def make(x0=-210, y0=3300, w=380, h=1400):
    yl, l, e = lines(); gx, gy = np.meshgrid(x0 + np.arange(w) + 0.5, y0 + np.arange(h) + 0.5); d, _ = cKDTree(np.stack([l, yl], -1)).query(np.stack([gx.ravel(), gy.ravel()], -1)); s = d.reshape(gx.shape) * np.where(gx < np.interp(gy, yl, l), 1, -1)
    s = gaussian_filter(s, 0.7); z = np.clip((np.interp(gy, yl, e) + 1.5 - gx) / 3.0, 0, 1); return np.round(np.stack([(np.clip(s, -64, 256) + 64) / 320, z], -1) * 65535).astype(np.uint16), x0, y0
if __name__ == '__main__':
    m, x0, y0 = make(); t = tile(); k = np.zeros((560, m.shape[1], 2), np.uint16); o = png(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'coast-slab.png')); k[:, 160:340] = o[..., :2].astype(np.uint16) * 257; m = np.concatenate([m, k]); out = b'CST1' + struct.pack('<iiiffff', m.shape[1], m.shape[0], t.shape[0], x0, y0, 1.0, 0.0) + m.tobytes()
    while True:
        out += np.clip(np.round(t), 0, 255).astype(np.uint8).tobytes()
        if t.shape[0] == 1: break
        t = t.reshape(t.shape[0] // 2, 2, t.shape[1] // 2, 2, 4).mean((1, 3))
    open(sys.argv[1], 'wb').write(out); print('coast.bin', len(out))
