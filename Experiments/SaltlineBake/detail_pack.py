#!/usr/bin/env python3
# SALTLINE: the small shape and shine of surfaces, for the phone.
#
# A baked level carries one colour picture a surface plus baked light. Close to the camera that reads flat: asphalt has no
# stones, rock no grain, bark no ridges, zinc no spangle. The scans those colours came from (Poly Haven, CC0) also hold a
# normal map, a roughness map and an ambient-occlusion map; this script turns them into one small tiling "detail" layer a
# kind of surface, which the game lays over the baked picture near the eye (Surface.swift, s_frag: detailTex).
#
#   python3 detail_pack.py OUT_DIR [--into LEVEL.stream] [--size 1024]
#
# OUT_DIR gets, for each kind (asphalt, gravel, rock, bark, steel):
#   <kind>.png       the top level as a picture, 1024 x 1024 RGBA (to look at; this is the packing the task names)
#   detail<k>.jsnr   the same with its whole mip chain, as the phone loads it (a region of the level, like a tile)
#   detail.json      the list of layers (what goes into the level's header as surface.detail)
#
# Packing (every level of the chain):
#   R, G   the normal's tilt toward +u and +v, 0.5 = none. v runs DOWN the picture, the way Metal reads rows, so the game
#          adds (r, g) straight along its own u and v (Poly Haven's nor_gl has green pointing up the picture: flipped here).
#   B      roughness, relative: 0.5 = this level's mean. The mean itself (0 to 1) is in the header ("roughness").
#   A      how open the point is to the sky (ambient occlusion), relative: 0.5 = this level's mean.
# Relative, so laying the layer over a surface never changes its average brightness or shine: near and far match.
# Smaller levels are averaged from the scan's normals as vectors, and where those disagree (bumps smaller than a texel) the
# roughness goes up by their spread (Toksvig), so glints do not crawl or sparkle where a pixel covers many stones.
#
# --into LEVEL.stream adds the layers to a finished level (after surface_bake.py stream): regions/detail<k>.jsnr, their size
# and sha256 in manifest.json and in base.jsnw's region list, surface.detail in base.jsnw's header, and first place in
# prefetch-order.json. The phone then fetches and checks them like any other region. A level without them plays as before.
#
# Needs python3 with numpy and pillow. api.polyhaven.com must be reachable (it is from the GitHub runner).
import hashlib, io, json, os, struct, sys, urllib.request, zlib
import numpy as np
from PIL import Image

UA = {'User-Agent': 'saltline-bake/1.0'}
API = 'https://api.polyhaven.com'
SRC = 2048                                                   # the scans are read at 2k and averaged down from there
# kind, scans to try in turn (the first that answers is used), size of one repeat in metres if the scan does not say
KINDS = [
    ('asphalt', ['asphalt_02', 'asphalt_04', 'asphalt_01'], 2.0),
    ('gravel', ['gravel_road', 'forest_ground_04', 'brown_mud_02'], 2.0),
    ('rock', ['rock_boulder_dry', 'rock_06', 'rock_face_03', 'coast_land_rocks_01', 'aerial_grass_rock'], 2.5),
    ('bark', ['bark_brown_02', 'bark_willow', 'bark_brown_01'], 1.2),
    ('steel', [], 0.6),                                      # galvanised steel: no scan asked for; made here (see zinc())
]


def fetch(url, path):
    if os.path.exists(path) and os.path.getsize(path) > 0: return path
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=300) as r, open(path + '.part', 'wb') as f:
        f.write(r.read())
    os.replace(path + '.part', path); return path


def api(path):
    return json.load(urllib.request.urlopen(urllib.request.Request(API + path, headers=UA), timeout=60))


def picture(entry, path, grey):
    """One map of a scan as a float array 0-1, SRC x SRC (x 3 unless grey)."""
    res = entry.get('2k') or entry.get('1k') or entry[sorted(entry)[0]]
    f = res.get('jpg') or res.get('png') or res[sorted(res)[0]]
    ext = '.png' if f is res.get('png') and res.get('jpg') is None else '.jpg'
    im = Image.open(fetch(f['url'], path + ext)).convert('L' if grey else 'RGB')
    if im.size != (SRC, SRC): im = im.resize((SRC, SRC), Image.BILINEAR)
    return np.asarray(im, np.float32) / 255.0


def scan(asset, cache):
    """A Poly Haven texture set: unit normals (v down), roughness, openness, and the width of one repeat in metres (or None)."""
    f = api('/files/' + asset)
    if 'nor_gl' not in f: raise RuntimeError('no normal map')
    n = picture(f['nor_gl'], os.path.join(cache, asset + '_nor'), False) * 2.0 - 1.0
    n[..., 1] = -n[..., 1]                                    # green pointed up the picture; rows run down it
    n /= np.maximum(np.linalg.norm(n, axis=2, keepdims=True), 1e-4)
    arm = picture(f['arm'], os.path.join(cache, asset + '_arm'), False) if 'arm' in f and ('Rough' not in f or 'AO' not in f) else None
    if 'Rough' in f: rough = picture(f['Rough'], os.path.join(cache, asset + '_rough'), True)
    elif arm is not None: rough = arm[..., 1]
    else: raise RuntimeError('no roughness map')
    if 'AO' in f: ao = picture(f['AO'], os.path.join(cache, asset + '_ao'), True)
    elif arm is not None: ao = arm[..., 0]
    elif 'Displacement' in f:                                 # no occlusion map: hollows (below the height round them) are the shaded parts
        h = picture(f['Displacement'], os.path.join(cache, asset + '_disp'), True)
        wide = np.asarray(Image.fromarray((h * 255).astype(np.uint8)).resize((SRC // 16, SRC // 16), Image.BOX).resize((SRC, SRC), Image.BICUBIC), np.float32) / 255.0
        ao = np.clip(1.0 + (h - wide) * 4.0, 0.2, 1.0)
    else: ao = np.ones((SRC, SRC), np.float32)
    metres = None
    try:
        d = api('/info/' + asset).get('dimensions')           # millimetres across and up, where the scan records them
        if d and float(d[0]) > 50: metres = float(d[0]) / 1000.0
    except Exception:
        pass
    return n, rough, ao, metres


def zinc():
    """Galvanised steel, made here (not a scan): the zinc on a guardrail freezes into crystals a couple of centimetres across
    (spangle), each a facet tilted a fraction of a degree its own way and a little smoother or rougher than its neighbours,
    over a faint grain from the rolling. One repeat is 0.6 m. Tiles without a seam."""
    rng = np.random.default_rng(41); G = 28                   # 28 x 28 crystals a repeat: about 21 mm each
    seeds = (rng.random((G, G, 2)) * 0.8 + 0.1).astype(np.float32)
    tilt = ((rng.random((G, G, 2)) - 0.5) * 0.07).astype(np.float32)          # up to 2 degrees
    rgh = (0.34 + (rng.random((G, G)) - 0.5) * 0.22).astype(np.float32)
    y, x = np.mgrid[0:SRC, 0:SRC].astype(np.float32); u = x / SRC * G; v = y / SRC * G
    iu = np.floor(u).astype(np.int32); iv = np.floor(v).astype(np.int32)
    best = np.full((SRC, SRC), 1e9, np.float32); second = np.full((SRC, SRC), 1e9, np.float32)
    bt = np.zeros((SRC, SRC, 2), np.float32); br = np.zeros((SRC, SRC), np.float32)
    for dj in (-1, 0, 1):
        for di in (-1, 0, 1):
            ci = iu + di; cj = iv + dj; s = seeds[cj % G, ci % G]
            d = (ci + s[..., 0] - u) ** 2 + (cj + s[..., 1] - v) ** 2
            near = d < best
            second = np.where(near, best, np.minimum(second, d)); best = np.where(near, d, best)
            bt = np.where(near[..., None], tilt[cj % G, ci % G], bt); br = np.where(near, rgh[cj % G, ci % G], br)
    edge = np.clip((np.sqrt(second) - np.sqrt(best)) * 9.0, 0.0, 1.0)        # 0 on the line between two crystals
    grain = np.sin(y / SRC * 2 * np.pi * 220.0) * 0.004                       # rolling marks, 220 a repeat, running along u
    n = np.dstack([bt[..., 0], bt[..., 1] + grain, np.ones((SRC, SRC), np.float32)]).astype(np.float32)
    n /= np.linalg.norm(n, axis=2, keepdims=True)
    rough = np.clip(br + (1.0 - edge) * 0.10, 0.05, 1.0).astype(np.float32)   # the joins between crystals are duller
    ao = (0.94 + 0.06 * edge).astype(np.float32)
    return n, rough, ao, 0.6


def chain(n, rough, ao, size):
    """Every level from size x size down to 1 x 1, packed RGBA8, and the top level's mean roughness and openness."""
    n = n.copy(); n[..., 0] -= n[..., 0].mean(); n[..., 1] -= n[..., 1].mean()            # no overall lean
    n /= np.maximum(np.linalg.norm(n, axis=2, keepdims=True), 1e-4)
    levels = []; means = None; s = size
    while s >= 1:
        f = SRC // s
        nb = n.reshape(s, f, s, f, 3).mean((1, 3)); rb = rough.reshape(s, f, s, f).mean((1, 3)); ab = ao.reshape(s, f, s, f).mean((1, 3))
        ln = np.clip(np.linalg.norm(nb, axis=2), 1e-4, 1.0); nu = nb / ln[..., None]
        spread = (1.0 - ln) / ln                                                          # how much the normals under this texel disagree
        r = np.clip(rb ** 4 + 2.0 * spread, 0.0, 1.0) ** 0.25                             # (alpha = roughness squared; alpha squared grows by twice the spread)
        if means is None: means = (float(r.mean()), float(ab.mean()))
        px = np.empty((s, s, 4), np.float32)
        px[..., 0] = nu[..., 0] * 0.5 + 0.5; px[..., 1] = nu[..., 1] * 0.5 + 0.5
        px[..., 2] = 0.5 * r / max(float(r.mean()), 1e-3); px[..., 3] = 0.5 * ab / max(float(ab.mean()), 1e-3)
        levels.append(np.clip(np.round(px * 255.0), 0, 255).astype(np.uint8)); s //= 2
    return levels, means


def region(kind, source, metres, levels, means):
    raw = b''.join(l.tobytes() for l in levels); c = zlib.compressobj(9, zlib.DEFLATED, -15); blob = c.compress(raw) + c.flush()
    head = {'format': 'jsnow-detail-1', 'class': kind, 'source': source, 'size': int(levels[0].shape[0]), 'levels': len(levels),
            'millimetres': int(round(metres * 1000)), 'roughness': round(means[0], 4), 'open': round(means[1], 4),
            'channels': 'rgba8, level 0 first, rows top to bottom. r g: normal tilt toward +u and +v (v down), 0.5 none; b: roughness, 0.5 = the level\'s mean; a: open to the sky, 0.5 = the level\'s mean',
            'blob': [0, len(blob), len(raw)]}
    hj = json.dumps(head, separators=(',', ':')).encode()
    return b'JSND' + struct.pack('<II', 1, len(hj)) + hj + blob, head


def build(out, size):
    os.makedirs(out, exist_ok=True); cache = os.path.join(out, 'src'); layers = []
    for kind, tries, default_m in KINDS:
        got = None
        if kind == 'steel':
            got = ('made here (zinc spangle)',) + zinc()
        for asset in tries:
            if got: break
            try:
                got = (asset,) + scan(asset, cache)
            except Exception as ex:
                print('DETAIL', kind, ': no', asset, '(%s)' % str(ex)[:80], flush=True)
        if not got:
            print('DETAIL', kind, ': NO SCAN FOUND, this kind gets no detail', flush=True); continue
        source, n, rough, ao, metres = got; metres = metres or default_m
        levels, means = chain(n, rough, ao, size)
        Image.fromarray(levels[0], 'RGBA').save(os.path.join(out, kind + '.png'))
        name = 'detail%d' % len(layers); data, head = region(kind, source, metres, levels, means)
        open(os.path.join(out, name + '.jsnr'), 'wb').write(data)
        layers.append({'region': name, 'class': kind, 'millimetres': head['millimetres'], 'source': source, 'roughness': head['roughness'], 'open': head['open'],
                       'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()})
        tilt = levels[0][..., :2].astype(np.float32) / 255.0 * 2.0 - 1.0
        print('DETAIL %-8s from %-26s one repeat %.2f m, %d x %d, %d levels, %.2f MB; mean roughness %.2f, open %.2f, typical tilt %.3f'
              % (kind, source, metres, size, size, len(levels), len(data) / 1e6, means[0], means[1], float(np.sqrt((tilt ** 2).sum(2)).mean())), flush=True)
    info = {'format': 'jsnow-detail-1', 'size': size, 'levels': int(np.log2(size)) + 1, 'layers': layers,
            'note': 'scanned surface detail near the camera (Experiments/SaltlineBake/detail_pack.py); scans: Poly Haven, CC0'}
    json.dump(info, open(os.path.join(out, 'detail.json'), 'w'), indent=1)
    print('DETAIL wrote', len(layers), 'layers to', out, '(%.1f MB for the phone to fetch, %.0f MB on its GPU)'
          % (sum(l['bytes'] for l in layers) / 1e6, len(layers) * size * size * 4 * 4 / 3 / 1e6), flush=True)
    return info


def into(out, info, stream):
    """Add the layers to a finished level: nothing of the level is changed until every file has been written beside it."""
    if not info['layers']: print('DETAIL nothing to add'); return
    base = os.path.join(stream, 'base.jsnw'); man = os.path.join(stream, 'manifest.json'); order = os.path.join(stream, 'prefetch-order.json')
    b = open(base, 'rb').read()
    if b[:4] != b'JSNW': raise SystemExit('DETAIL: %s is not a level' % base)
    version, n = struct.unpack('<II', b[4:12]); head = json.loads(b[12:12 + n]); rest = b[12 + n:]       # (blobs are placed from the header's end: its length may change)
    if 'surface' not in head or 'streamed' not in head: raise SystemExit('DETAIL: this level has no surface light; nothing added')
    m = json.load(open(man))
    for l in info['layers']:
        data = open(os.path.join(out, l['region'] + '.jsnr'), 'rb').read()
        assert hashlib.sha256(data).hexdigest() == l['sha256'] and len(data) == l['bytes']
        open(os.path.join(stream, 'regions', l['region'] + '.jsnr'), 'wb').write(data)
        entry = {'bytes': l['bytes'], 'sha256': l['sha256']}
        head['streamed']['regions'][l['region']] = entry; m['regions'][l['region']] = entry
    head['surface']['detail'] = {'format': info['format'], 'size': info['size'], 'levels': info['levels'],
                                 'layers': [{k: l[k] for k in ('region', 'class', 'millimetres', 'source', 'roughness', 'open')} for l in info['layers']]}
    hj = json.dumps(head, separators=(',', ':')).encode()
    open(base + '.new', 'wb').write(b'JSNW' + struct.pack('<II', version, len(hj)) + hj + rest)
    json.dump(m, open(man + '.new', 'w'), indent=1)
    if os.path.exists(order):                               # first on the loading screen's list, so they are on the phone before the drive starts
        o = json.load(open(order)); names = {l['region'] for l in info['layers']}
        o['order'] = [{'name': l['region'], 'bytes': l['bytes'], 'sha256': l['sha256']} for l in info['layers']] + [e for e in o.get('order', []) if e.get('name') not in names]
        json.dump(o, open(order + '.new', 'w'), separators=(',', ':')); os.replace(order + '.new', order)
    os.replace(man + '.new', man); os.replace(base + '.new', base)
    print('DETAIL added to', stream, ':', ', '.join('%s (%s)' % (l['region'], l['class']) for l in info['layers']), flush=True)


if __name__ == '__main__':
    a = sys.argv[1:]
    if not a or a[0].startswith('-'): raise SystemExit('python3 detail_pack.py OUT_DIR [--into LEVEL.stream] [--size 1024]')
    size = int(a[a.index('--size') + 1]) if '--size' in a else 1024
    if size & (size - 1) or not 64 <= size <= SRC: raise SystemExit('--size: a power of two from 64 to %d' % SRC)
    made = build(a[0], size)
    if '--into' in a: into(a[0], made, a[a.index('--into') + 1])
