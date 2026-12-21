"""Compact light for surface-light tiles (JSNT), 9 Dec 2026.

The bake stores each tile's light atlas as RGBA16F: 8 bytes a texel. Here indirect light (rgb) becomes RGB9E5 (Metal
.rgb9e5Float, 4 bytes, about 0.2% relative error) and the sun term (a, the sharp shadow edges) 8 bits (.r8Unorm, 1 byte):
8 -> 5 bytes a texel on the GPU. --half also halves the indirect resolution (8 -> 2 bytes), but only atlases packed with
at least 4 texels between charts survive it: the 9 Dec bakes use xatlas padding 2, and half resolution mixed neighbouring
charts (Sponza: mean 5.8, p99 148 8-bit levels; rejected). The phone reads any indirect size with the same light uv.

Tile header, light section, split format:
  light {format "split-rgb9e5-r8", width, height,              <- full-res size (light uv is unchanged)
         indirect {width, height, blob},                        <- W x H (or ceil(W/2) x ceil(H/2) with --half), uint32 RGB9E5
         sun {width, height, blob}}                             <- W x H, uint8 (a x 255)

Commands:
  python3 compact_light.py convert SRC.stream DST.stream [--half]   rewrite every tile of a finished game, keep everything else
  python3 compact_light.py compare SRC.stream DST.stream    atlas-level error of the split light against the original
  python3 compact_light.py verify DIR.stream [...]          every region's size and sha256 against manifest.json
"""
import hashlib, json, shutil, struct, sys, zlib
from pathlib import Path
import numpy as np

FORMAT = 'split-rgb9e5-r8'


def deflate(b):
    c = zlib.compressobj(9, zlib.DEFLATED, -15); return c.compress(b) + c.flush()


def inflate(b, n):
    d = zlib.decompressobj(-15); r = d.decompress(b) + d.flush(); assert len(r) == n, (len(r), n); return r


def rgb9e5(rgb):
    """float32 (...,3) -> uint32 RGB9E5, as EXT_texture_shared_exponent."""
    N, B = 9, 15; top = (2 ** N - 1) / 2 ** N * 2.0 ** (31 - B)
    c = np.clip(np.nan_to_num(rgb.astype(np.float64)), 0, top); m = c.max(-1)
    e = np.maximum(-B - 1, np.floor(np.log2(np.maximum(m, 1e-30)))) + 1 + B
    ms = np.floor(m / 2.0 ** (e - B - N) + 0.5); e = np.where(ms >= 2 ** N, e + 1, e)
    s = np.floor(c / 2.0 ** (e - B - N)[..., None] + 0.5).astype(np.uint32); s = np.minimum(s, 511)
    return s[..., 0] | (s[..., 1] << 9) | (s[..., 2] << 18) | (e.astype(np.uint32) << 27)


def from_rgb9e5(p):
    e = (p >> 27).astype(np.float64) - 15 - 9
    return (np.stack([p & 511, (p >> 9) & 511, (p >> 18) & 511], -1) * (2.0 ** e)[..., None]).astype(np.float32)


def covered(L):
    return (L[..., :3].sum(-1) > 0) | (L[..., 3] > 0)


def half(L, cov):
    """Coverage-weighted 2x2 average of rgb; low-res texels with nothing under them are filled from covered neighbours."""
    H, W = cov.shape; H2, W2 = (H + 1) // 2, (W + 1) // 2
    rgb = np.zeros((H2 * 2, W2 * 2, 3), np.float64); wt = np.zeros((H2 * 2, W2 * 2), np.float64)
    rgb[:H, :W] = L[..., :3] * cov[..., None]; wt[:H, :W] = cov
    s = rgb.reshape(H2, 2, W2, 2, 3).sum((1, 3)); w = wt.reshape(H2, 2, W2, 2).sum((1, 3))
    out = np.where(w[..., None] > 0, s / np.maximum(w, 1)[..., None], 0); have = w > 0
    for _ in range(4):                                   # edge fill: bilinear taps at chart borders never read black
        if have.all(): break
        acc = np.zeros_like(out); n = np.zeros(have.shape)
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                if dy == 0 and dx == 0: continue
                acc += np.roll(out * have[..., None], (dy, dx), (0, 1)); n += np.roll(have, (dy, dx), (0, 1))
        new = (~have) & (n > 0); out[new] = acc[new] / n[new][:, None]; have = have | new
    return out.astype(np.float32)


def encode(L, halve=False):
    """RGBA float (H,W,4) -> (indirect uint32, sun uint8 (H,W))."""
    L = L.astype(np.float32); ind = rgb9e5(half(L, covered(L)) if halve else L[..., :3])
    sun = np.round(np.clip(L[..., 3], 0, 1) * 255).astype(np.uint8)
    return ind, sun


def upsample(lo, H, W):
    """What the GPU's bilinear sampler returns at the full-res texel centres (clamp to edge)."""
    H2, W2 = lo.shape[:2]
    y = np.clip((np.arange(H) + 0.5) * H2 / H - 0.5, 0, H2 - 1); x = np.clip((np.arange(W) + 0.5) * W2 / W - 0.5, 0, W2 - 1)
    y0 = np.floor(y).astype(int); x0 = np.floor(x).astype(int); y1 = np.minimum(y0 + 1, H2 - 1); x1 = np.minimum(x0 + 1, W2 - 1)
    fy = (y - y0)[:, None, None]; fx = (x - x0)[None, :, None]
    return (lo[y0][:, x0] * (1 - fy) * (1 - fx) + lo[y0][:, x1] * (1 - fy) * fx + lo[y1][:, x0] * fy * (1 - fx) + lo[y1][:, x1] * fy * fx)


def tile_light(th, raw):
    """Full-res float32 RGBA light of a tile in either format; raw([offset, length, inflated]) returns the bytes."""
    l = th['light']; H, W = l['height'], l['width']
    if l.get('format', 'rgba16f') == 'rgba16f':
        return np.frombuffer(raw(l['blob']), np.float16).reshape(H, W, 4).astype(np.float32)
    i, s = l['indirect'], l['sun']
    lo = from_rgb9e5(np.frombuffer(raw(i['blob']), np.uint32).reshape(i['height'], i['width']))
    a = np.frombuffer(raw(s['blob']), np.uint8).reshape(s['height'], s['width']).astype(np.float32) / 255
    return np.concatenate([upsample(lo, H, W), a[..., None]], -1)


def split_section(L, offset, halve=False):
    """(light header section, [blobs]) for a tile whose blobs so far end at offset."""
    ind, sun = encode(L, halve); H, W = sun.shape; ib, sb = ind.tobytes(), sun.tobytes(); di, ds = deflate(ib), deflate(sb)
    sec = {'format': FORMAT, 'width': int(W), 'height': int(H),
           'indirect': {'width': int(ind.shape[1]), 'height': int(ind.shape[0]), 'format': 'rgb9e5', 'blob': [int(offset), len(di), len(ib)]},
           'sun': {'width': int(W), 'height': int(H), 'format': 'r8', 'blob': [int(offset + len(di)), len(ds), len(sb)]}}
    return sec, [di, ds]


def read_tile(b):
    assert b[:4] == b'JSNT', 'not a surface tile'
    n = struct.unpack('<I', b[8:12])[0]; th = json.loads(b[12:12 + n]); base = 12 + n
    return th, base, (lambda r: inflate(b[base + r[0]:base + r[0] + r[1]], r[2]))


def convert_tile(b, halve=False):
    th, base, raw = read_tile(b)
    if th['light'].get('format', 'rgba16f') == FORMAT: return b
    L = tile_light(th, raw); blobs = []; off = 0
    for k in ('vertices', 'indices', 'probes'):                        # keep these bytes exactly, re-placed one after another
        r = th[k]['blob']; blobs.append(b[base + r[0]:base + r[0] + r[1]]); th[k]['blob'] = [off, r[1], r[2]]; off += r[1]
    th['light'], extra = split_section(L, off, halve); blobs += extra
    hj = json.dumps(th, separators=(',', ':')).encode()
    return b'JSNT' + struct.pack('<II', 1, len(hj)) + hj + b''.join(blobs)


def convert(src, dst, halve=False):
    src, dst = Path(src), Path(dst)
    if dst.exists(): raise SystemExit(f'{dst} exists: give a new game name (the phone keys Telegram uploads by file name)')
    shutil.copytree(src, dst)
    raw = (dst/'base.jsnw').read_bytes(); n = struct.unpack('<I', raw[8:12])[0]; hd = json.loads(raw[12:12 + n]); rest = raw[12 + n:]
    sf = hd['surface']; man = json.loads((dst/'manifest.json').read_text()); before = after = 0
    for t in sf['tiles']:
        p = dst/'regions'/f"{t['name']}.jsnr"; b = p.read_bytes(); nb = convert_tile(b, halve); p.write_bytes(nb)
        before += len(b); after += len(nb); t['bytes'] = len(nb)
        man['regions'][t['name']] = {'bytes': len(nb), 'sha256': hashlib.sha256(nb).hexdigest()}
    sf['lightFormat'] = FORMAT; hd['streamed']['regions'] = man['regions']
    hj = json.dumps(hd, separators=(',', ':')).encode()
    (dst/'base.jsnw').write_bytes(raw[:4] + struct.pack('<II', struct.unpack('<I', raw[4:8])[0], len(hj)) + hj + rest)
    (dst/'manifest.json').write_text(json.dumps(man, indent=1))
    print(json.dumps({'tiles': len(sf['tiles']), 'tileBytesBefore': before, 'tileBytesAfter': after, 'ratio': round(before / max(after, 1), 2)}))


def tone8(x):
    x = np.clip((x * (2.51 * x + 0.03)) / (x * (2.43 * x + 0.59) + 0.14), 0, 1)
    return 255 * np.where(x <= 0.0031308, 12.92 * x, 1.055 * np.power(np.maximum(x, 0.0031308), 1 / 2.4) - 0.055)


def compare(src, dst):
    """Light only, no albedo: tone(light / pi x exposure) in 8-bit levels, over texels the bake covered."""
    src, dst = Path(src), Path(dst)
    raw = (src/'base.jsnw').read_bytes(); n = struct.unpack('<I', raw[8:12])[0]; sf = json.loads(raw[12:12 + n])['surface']; ex = sf.get('exposure', 1)
    res = {}; ind_all = []; sun_all = []; gpu0 = gpu1 = 0
    for t in sf['tiles']:
        a, _, ra = read_tile((src/'regions'/f"{t['name']}.jsnr").read_bytes()); b, _, rb = read_tile((dst/'regions'/f"{t['name']}.jsnr").read_bytes())
        A = tile_light(a, ra); B = tile_light(b, rb); c = covered(A)
        e = np.abs(tone8(A[..., :3] / np.pi * ex) - tone8(B[..., :3] / np.pi * ex)).max(-1)[c]; ind_all.append(e); sun_all.append(np.abs(A[..., 3] - B[..., 3])[c])
        H, W = A.shape[:2]; gpu0 += H * W * 8; l = b['light']; gpu1 += (l['indirect']['width'] * l['indirect']['height'] * 4 + W * H if l.get('format') == FORMAT else H * W * 8)
    e = np.concatenate(ind_all); s = np.concatenate(sun_all)
    res = {'indirectMean8bit': round(float(e.mean()), 3), 'indirectP99_8bit': round(float(np.percentile(e, 99)), 2), 'indirectMax8bit': round(float(e.max()), 2),
           'sunMaxAbs': round(float(s.max()), 4), 'gpuLightBytesBefore': gpu0, 'gpuLightBytesAfter': gpu1, 'gpuRatio': round(gpu0 / max(gpu1, 1), 2)}
    print(json.dumps(res))


def verify(paths):
    bad = 0
    for d in map(Path, paths):
        man = json.loads((d/'manifest.json').read_text()); wrong = []
        for name, r in man['regions'].items():
            p = d/'regions'/f'{name}.jsnr'
            if not p.exists(): wrong.append(f'{name}: missing'); continue
            b = p.read_bytes()
            if len(b) != r['bytes'] or hashlib.sha256(b).hexdigest() != r['sha256']: wrong.append(f'{name}: {len(b)} bytes, sha256 differs')
        print(f"{d.name}: {len(man['regions']) - len(wrong)} of {len(man['regions'])} regions match" + ('' if not wrong else ' | ' + '; '.join(wrong[:5])))
        bad += len(wrong)
    return bad


if __name__ == '__main__':
    cmd, *p = sys.argv[1:] or ['-h']
    if cmd == 'convert': convert(*[x for x in p if x != '--half'], halve='--half' in p)
    elif cmd == 'compare': compare(*p)
    elif cmd == 'verify': sys.exit(1 if verify(p) else 0)
    else: print(__doc__)
