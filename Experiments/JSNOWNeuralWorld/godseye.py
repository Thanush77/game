"""God's Eye test: read a game's FILES without running the game, and reproduce the pictures the real game made.

The gate would run while the files pass through on their way to Telegram. Here it reads LibreQuake's archives
directly (no engine code is loaded or executed for any render) and does three things:
  A. inventory - what the files reveal: levels, geometry, textures, baked lighting, entities, sounds, models;
  B. direct    - our own software renderer draws the level from the files at the camera positions the real game
                 recorded, and the result is compared with the real game's frames (held-out play);
  C. cells     - "stored views": colour + distance cube maps on a fixed lattice chosen from the files alone,
                 re-projected to those same camera positions, again compared with the real game's frames.
Only the camera model (status-bar height, pixel aspect) is calibrated, on 8 training frames.
Static world only: the weapon, HUD, flames, moving entities and view bob are not drawn, so they count as error.
Run 1 (godseye-v1) FAILED: the reader drew brush entities that the game does not spawn in single-player play
(spawn flag 512) and left out closed doors. Run 2 applies the engine's spawn rule; the gate is unchanged.
LibreQuake (open licence); not GTA; not a phone measurement.
"""
import argparse, json, mmap, re, struct, time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from PIL import Image

from data import load_episode, sha

GATE = {'directMaxMAE': 10.0, 'directMaxFractionOfHoldFirst': .5, 'cellsMaxMAE': 12.0, 'cellsMaxFractionOfHoldFirst': .6}  # fixed before the first run
SRC_W, SRC_H, OUT_W, OUT_H, EYE = 320, 200, 160, 96, 22.


class Pak:
    def __init__(self, path):
        f = open(path, 'rb'); self.b = mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ)
        magic, off, n = struct.unpack('<4sii', self.b[:12])
        if magic != b'PACK': raise ValueError('not a PAK archive')
        self.files = {}
        for i in range(n//64):
            name, o, s = struct.unpack('<56sii', self.b[off+i*64:off+i*64+64]); self.files[name.split(b'\0')[0].decode()] = (o, s)

    def read(self, name): o, s = self.files[name]; return self.b[o:o+s]


def lumps(raw):
    version, *l = struct.unpack('<31i', raw[:124])
    if version != 29: raise ValueError(f'unsupported level version {version}')
    return lambda i: raw[l[2*i]:l[2*i]+l[2*i+1]]


class Level:
    def __init__(self, raw, palette, colormap):
        L = lumps(raw); self.palette, self.colormap = palette, colormap
        self.entities = [dict(re.findall(r'"([^"]*)"\s+"([^"]*)"', e)) for e in re.findall(r'\{([^{}]*)\}', L(0).decode('latin1'))]
        self.planes = np.frombuffer(L(1), '<f4').reshape(-1, 5)[:, :4].astype(np.float64)
        verts = np.frombuffer(L(3), '<f4').reshape(-1, 3).astype(np.float64)
        texinfo = np.frombuffer(L(6), np.dtype([('v', '<f4', (2, 4)), ('miptex', '<i4'), ('flags', '<i4')]))
        faces = np.frombuffer(L(7), np.dtype([('plane', '<i2'), ('side', '<i2'), ('firstedge', '<i4'), ('numedges', '<i2'),
                                              ('texinfo', '<i2'), ('styles', 'u1', 4), ('lightofs', '<i4')]))
        light = np.frombuffer(L(8), np.uint8); edges = np.frombuffer(L(12), '<u2').reshape(-1, 2); surfedges = np.frombuffer(L(13), '<i4')
        models = np.frombuffer(L(14), np.dtype([('mins', '<f4', 3), ('maxs', '<f4', 3), ('origin', '<f4', 3), ('head', '<i4', 4),
                                                ('visleafs', '<i4'), ('firstface', '<i4'), ('numfaces', '<i4')]))
        self.nodes = np.frombuffer(L(5), np.dtype([('plane', '<i4'), ('children', '<i2', 2), ('box', '<i2', 6), ('firstface', '<u2'), ('numfaces', '<u2')]))
        self.leaf_contents = np.frombuffer(L(10), np.dtype([('contents', '<i4'), ('visofs', '<i4'), ('box', '<i2', 6), ('firstmark', '<u2'),
                                                            ('nummark', '<u2'), ('ambient', 'u1', 4)]))['contents']
        self.head = int(models[0]['head'][0])
        tl = L(2); n = struct.unpack('<i', tl[:4])[0]; self.tex = []
        for o in struct.unpack(f'<{n}i', tl[4:4+4*n]):
            if o < 0: self.tex.append(('', np.zeros((16, 16), np.uint8))); continue
            name, w, h, o0 = struct.unpack('<16sIII', tl[o:o+28])
            self.tex.append((name.split(b'\0')[0].decode('latin1').lower(), np.frombuffer(tl[o+o0:o+o0+w*h], np.uint8).reshape(h, w)))
        drawn = [(0, np.zeros(3))]                       # the world, plus walls, and doors/buttons at their rest position
        for e in self.entities:
            # The engine's own spawn rule, read from the data: flag 512 = "not in a normal-skill single-player game".
            if (e.get('model', '').startswith('*') and not int(e.get('spawnflags', 0)) & 512
                    and e.get('classname') in ('func_wall', 'func_illusionary', 'func_door', 'func_door_secret', 'func_button')):
                drawn.append((int(e['model'][1:]), np.array([float(x) for x in e.get('origin', '0 0 0').split()])))
        self.faces = []; self.lightmapBytes = len(light); self.drawn_models = [m for m, _ in drawn]
        for mi, shift in drawn:
            for fi in range(models[mi]['firstface'], models[mi]['firstface']+models[mi]['numfaces']):
                f = faces[fi]; ti = texinfo[f['texinfo']]; name, tex = self.tex[ti['miptex']]
                if f['numedges'] < 3: continue
                se = surfedges[f['firstedge']:f['firstedge']+f['numedges']]
                v = verts[np.where(se >= 0, edges[np.abs(se), 0], edges[np.abs(se), 1])] + shift
                sign = -1. if f['side'] else 1.; n3 = self.planes[f['plane'], :3]*sign; d = self.planes[f['plane'], 3]*sign + n3@shift
                S = ti['v'].astype(np.float64).copy(); S[:, 3] -= S[:, :3]@shift
                st = v@S[:, :3].T + S[:, 3]; lo = np.floor(st.min(0)/16); lw, lh = (np.ceil(st.max(0)/16)-lo+1).astype(int)
                sky = name.startswith('sky') and tex.shape == (128, 256); special = bool(ti['flags'] & 1) or name.startswith(('sky', '*'))
                lm = None
                if not special and f['lightofs'] >= 0:
                    k = sum(1 for s in f['styles'] if s != 255)
                    lm = light[f['lightofs']:f['lightofs']+k*lw*lh].reshape(k, lh, lw).astype(np.float64).sum(0)*264
                e = np.roll(v, -1, 0) - v; length = np.linalg.norm(e, axis=1); keep = length > 1e-6
                en = np.cross(n3, e[keep])/length[keep, None]
                self.faces.append(dict(v=v, n=n3, d=d, S=S, tex=tex, sky=sky, special=special, lo=lo*16, lm=lm, lwh=(lw, lh),
                                       en=en, eo=(v[keep]*en).sum(1)))
        self.N = np.array([f['n'] for f in self.faces]); self.D = np.array([f['d'] for f in self.faces])

    def empty(self, p):
        n = self.head
        while n >= 0:
            node = self.nodes[n]; pl = self.planes[node['plane']]; n = int(node['children'][0] if pl[:3]@p - pl[3] >= 0 else node['children'][1])
        return self.leaf_contents[-1-n] == -1


class Camera:
    def __init__(self, o, yaw, pitch_up, w, h, xs, ys, xc, yc):
        cy, sy, cp, sp = np.cos(yaw), np.sin(yaw), np.cos(pitch_up), np.sin(pitch_up)
        self.o = np.asarray(o, float); self.f = np.array([cy*cp, sy*cp, sp]); self.r = np.array([sy, -cy, 0.]); self.u = np.cross(self.r, self.f)
        self.w, self.h, self.xs, self.ys, self.xc, self.yc = w, h, xs, ys, xc, yc
        self.dirs = self.f + ((np.arange(w)-xc)/xs)[None, :, None]*self.r + ((yc-np.arange(h))/ys)[:, None, None]*self.u


def game_camera(scene, view_rows, aspect):
    return Camera(np.array(scene['origin'])+[0, 0, EYE], np.radians(scene['angles'][1]), -np.radians(scene['angles'][0]),
                  SRC_W, SRC_H, SRC_W/2, SRC_W/2*aspect, SRC_W/2-.5, view_rows/2-.5)


def render(lv, cam, t=0.):
    """Software renderer: per face, intersect pixel rays with the face plane inside the face's screen box."""
    h, w = cam.h, cam.w; z = np.full((h, w), np.inf); img = np.zeros((h, w, 3), np.uint8)
    for i in np.nonzero(lv.N@cam.o - lv.D > .01)[0]:
        F = lv.faces[i]; c = F['v'] - cam.o; zc = c@cam.f
        if zc.max() < .5: continue
        if zc.min() < .5: x0, x1, y0, y1 = 0, w, 0, h
        else:
            px = cam.xc + cam.xs*(c@cam.r)/zc; py = cam.yc - cam.ys*(c@cam.u)/zc
            x0, x1 = max(int(np.floor(px.min())), 0), min(int(np.ceil(px.max()))+1, w)
            y0, y1 = max(int(np.floor(py.min())), 0), min(int(np.ceil(py.max()))+1, h)
            if x0 >= x1 or y0 >= y1: continue
        D = cam.dirs[y0:y1, x0:x1]; den = D@F['n']
        with np.errstate(divide='ignore', invalid='ignore'): tt = (F['d'] - F['n']@cam.o)/den
        ok = (den < -1e-9) & (tt > .5) & (tt < z[y0:y1, x0:x1])
        if not ok.any(): continue
        idx = np.nonzero(ok); P = cam.o + tt[idx][:, None]*D[idx]
        sd = P@F['en'].T - F['eo']; inside = (sd.min(1) >= -.05) | (sd.max(1) <= .05)
        if not inside.any(): continue
        idx = (idx[0][inside], idx[1][inside]); P = P[inside]; st = P@F['S'][:, :3].T + F['S'][:, 3]; tex = F['tex']
        if F['sky']:
            E = P - cam.o; E[:, 2] *= 3; E /= np.linalg.norm(E, axis=1, keepdims=True)
            s = (t*8 + 378*E[:, 0]).astype(int) & 127; v = (t*8 + 378*E[:, 1]).astype(int) & 127; sh = int(t*2)
            front = tex[(v+sh) & 127, (s+sh) & 127]; colour = getattr(lv, 'special_palette', lv.palette)[np.where(front != 0, front, tex[v, 128+s])]
        else:
            texel = tex[np.floor(st[:, 1]).astype(int) % tex.shape[0], np.floor(st[:, 0]).astype(int) % tex.shape[1]]
            if F['special']: colour = getattr(lv, 'special_palette', lv.palette)[texel]
            else:
                if F['lm'] is None: rows = 63
                else:
                    lw, lh = F['lwh']; a = np.clip((st[:, 0]-F['lo'][0])/16, 0, lw-1); b = np.clip((st[:, 1]-F['lo'][1])/16, 0, lh-1)
                    a0 = np.minimum(a.astype(int), max(lw-2, 0)); b0 = np.minimum(b.astype(int), max(lh-2, 0)); fa = a-a0; fb = b-b0
                    a1 = np.minimum(a0+1, lw-1); b1 = np.minimum(b0+1, lh-1); m = F['lm']
                    light = m[b0, a0]*(1-fa)*(1-fb) + m[b0, a1]*fa*(1-fb) + m[b1, a0]*(1-fa)*fb + m[b1, a1]*fa*fb
                    rows = (np.maximum((65280-light)/4, 64)/256).astype(int).clip(0, 63)   # the engine's own light-to-shade rule
                colour = lv.palette[lv.colormap[rows, texel]]
        yy, xx = idx[0]+y0, idx[1]+x0; img[yy, xx] = colour; z[yy, xx] = tt[idx]
    return img, z


def load_model(raw):
    """A game model file (weapon, monster, flame): skin, texture coordinates, triangles and every animation frame."""
    ident, version = struct.unpack('<4si', raw[:8])
    if ident != b'IDPO' or version != 6: raise ValueError('not a supported model file')
    scale = np.array(struct.unpack('<3f', raw[8:20])); origin = np.array(struct.unpack('<3f', raw[20:32]))
    skins, sw, sh, nv, nt, nf = struct.unpack('<6i', raw[48:72]); o = 84; skin = None
    for _ in range(skins):
        group = struct.unpack('<i', raw[o:o+4])[0]; o += 4; count = 1
        if group: count = struct.unpack('<i', raw[o:o+4])[0]; o += 4 + 4*count
        if skin is None: skin = np.frombuffer(raw[o:o+sw*sh], np.uint8).reshape(sh, sw)
        o += sw*sh*count
    st = np.frombuffer(raw[o:o+12*nv], '<i4').reshape(-1, 3); o += 12*nv; tris = np.frombuffer(raw[o:o+16*nt], '<i4').reshape(-1, 4); o += 16*nt; frames = []
    def pose(o):
        v = np.frombuffer(raw[o+24:o+24+4*nv], np.uint8).reshape(-1, 4); return (v[:, :3]*scale + origin, v[:, 3].astype(int)), o+24+4*nv
    for _ in range(nf):
        kind = struct.unpack('<i', raw[o:o+4])[0]; o += 4
        if kind == 0: f, o = pose(o); frames.append(f)
        else:
            count = struct.unpack('<i', raw[o:o+4])[0]; o += 12 + 4*count; first = None
            for _ in range(count):
                f, o = pose(o); first = first or f
            frames.append(first)
    return dict(skin=skin, st=st, tris=tris, frames=frames, w=sw, h=sh)


def angle_vectors(angles):
    p, y, r = np.radians(angles); sp, cp, sy, cy, sr, cr = np.sin(p), np.cos(p), np.sin(y), np.cos(y), np.sin(r), np.cos(r)
    return (np.array([cp*cy, cp*sy, -sp]), np.array([-sr*sp*cy + cr*sy, -sr*sp*sy - cr*cy, -sr*cp]), np.array([cr*sp*cy + sr*sy, cr*sp*sy - sr*cy, cr*cp]))


def draw_model(img, zbuf, cam, mdl, frame, origin, angles, ambient, shade, lv, normals):
    """Draw one model the way the engine does: same turn, same light rule (light row per corner, colour table per pixel).
    zbuf None = always in front of the world (the gun)."""
    a = np.array(angles, float); a[0] = -a[0]; f, rt, up = angle_vectors(a); M = np.stack([f, -rt, up], 1)
    pos, ni = mdl['frames'][frame % len(mdl['frames'])]; c = pos@M.T + np.array(origin) - cam.o
    toward = np.array([-1., 0, 0]); cos = normals[ni]@np.array([toward@f, -(toward@rt), toward@up])
    light = np.maximum((255-ambient)*64 + np.where(cos < 0, shade*64*cos, 0), 0)
    zc = c@cam.f; zs = np.where(zc > 1, zc, 1.); px = cam.xc + cam.xs*(c@cam.r)/zs; py = cam.yc - cam.ys*(c@cam.u)/zs
    zm = np.full(img.shape[:2], np.inf) if zbuf is None else zbuf
    for front, i0, i1, i2 in mdl['tris']:
        k = [i0, i1, i2]
        if zc[k].min() < 4: continue
        s = mdl['st'][k, 1] + np.where((mdl['st'][k, 0] != 0) & (front == 0), mdl['w']//2, 0); t = mdl['st'][k, 2]; x, y = px[k], py[k]
        area = (x[1]-x[0])*(y[2]-y[0]) - (x[2]-x[0])*(y[1]-y[0])
        if area <= 1e-6: continue                      # the engine's rule: triangles facing away are not drawn
        x0, x1 = max(int(np.floor(x.min())), 0), min(int(np.ceil(x.max()))+1, cam.w); y0, y1 = max(int(np.floor(y.min())), 0), min(int(np.ceil(y.max()))+1, cam.h)
        if x0 >= x1 or y0 >= y1: continue
        gx, gy = np.meshgrid(np.arange(x0, x1), np.arange(y0, y1))
        w0 = ((x[1]-gx)*(y[2]-gy) - (x[2]-gx)*(y[1]-gy))/area; w1 = ((x[2]-gx)*(y[0]-gy) - (x[0]-gx)*(y[2]-gy))/area; w2 = 1-w0-w1
        z = w0*zc[i0] + w1*zc[i1] + w2*zc[i2]; ok = (w0 >= 0) & (w1 >= 0) & (w2 >= 0) & (z < zm[y0:y1, x0:x1])
        if not ok.any(): continue
        ss = (w0*s[0] + w1*s[1] + w2*s[2]).astype(int).clip(0, mdl['w']-1); tt = (w0*t[0] + w1*t[1] + w2*t[2]).astype(int).clip(0, mdl['h']-1)
        row = ((w0*light[i0] + w1*light[i1] + w2*light[i2]).astype(int) >> 8).clip(0, 63)
        img[y0:y1, x0:x1][ok] = lv.palette[lv.colormap[row, mdl['skin'][tt, ss]]][ok]; zm[y0:y1, x0:x1][ok] = z[ok]


def build_cell(lv, o, n):
    pts, cols = [], []
    for yaw, pitch in ((0, 0), (90, 0), (180, 0), (270, 0), (0, 90), (0, -90)):
        cam = Camera(o, np.radians(yaw), np.radians(pitch), n, n, n/2, n/2, n/2-.5, n/2-.5); img, z = render(lv, cam); m = np.isfinite(z)
        pts.append((cam.o + z[m][:, None]*cam.dirs[m]).astype(np.float32)); cols.append(img[m])
    return np.concatenate(pts), np.concatenate(cols)


def choose_cells(lv, p, count=4, grid=(64., 64., 32.)):
    """Lattice points near p that are in open space with a clear line to p. The lattice depends only on the level."""
    g = np.array(grid); base = np.round(p/g)*g; found = []
    for dx in range(-2, 3):
        for dy in range(-2, 3):
            for dz in (-1, 0, 1):
                q = base + g*[dx, dy, dz]
                if lv.empty(q) and all(lv.empty(p+(q-p)*s) for s in np.linspace(.1, .9, 9)): found.append((float(np.linalg.norm(q-p)), tuple(q)))
    return [q for _, q in sorted(found)[:count]]


def splat(cam, pts, cols):
    c = pts - cam.o; zc = c@cam.f; ok = zc > 1.; c, zc, cols = c[ok], zc[ok], cols[ok]
    x0 = np.floor(cam.xc + cam.xs*(c@cam.r)/zc).astype(int); y0 = np.floor(cam.yc - cam.ys*(c@cam.u)/zc).astype(int)
    zb = np.full(cam.h*cam.w, np.inf); passes = []
    for ax in (0, 1):
        for ay in (0, 1):
            xi = x0+ax; yi = y0+ay; m = (xi >= 0) & (xi < cam.w) & (yi >= 0) & (yi < cam.h)
            idx = yi[m]*cam.w + xi[m]; np.minimum.at(zb, idx, zc[m]); passes.append((idx, m))
    img = np.zeros((cam.h*cam.w, 3), np.float32)
    for idx, m in passes:
        win = zc[m] <= zb[idx]*1.01; img[idx[win]] = cols[m][win]
    hole = ~np.isfinite(zb).reshape(cam.h, cam.w); img = img.reshape(cam.h, cam.w, 3)
    for _ in range(cam.w):                                   # fill the few holes from their neighbours
        if not hole.any(): break
        pi = np.pad(img, ((1, 1), (1, 1), (0, 0))); pv = np.pad(~hole, 1).astype(np.float32); acc = np.zeros_like(img); cnt = np.zeros(hole.shape, np.float32)
        for dy, dx in ((0, 1), (2, 1), (1, 0), (1, 2)):
            wgt = pv[dy:dy+cam.h, dx:dx+cam.w]; acc += pi[dy:dy+cam.h, dx:dx+cam.w]*wgt[..., None]; cnt += wgt
        new = hole & (cnt > 0); img[new] = acc[new]/cnt[new][:, None]; hole = hole & ~new
    return img.round().clip(0, 255).astype(np.uint8), float((~np.isfinite(zb)).mean())


def shrink(img): return np.asarray(Image.fromarray(img).resize((OUT_W, OUT_H), Image.Resampling.BILINEAR)).astype(np.float32)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--content', type=Path, required=True); p.add_argument('--data', type=Path, required=True); p.add_argument('--out', type=Path, required=True)
    p.add_argument('--stride', type=int, default=10); p.add_argument('--cell-frames', type=int, default=16); p.add_argument('--cube', type=int, default=256)
    a = p.parse_args(); started = time.time()
    paks = [Pak(a.content/'pak0.pak'), Pak(a.content/'pak1.pak')]
    find = lambda name: next(k for k in paks if name in k.files).read(name)
    palette = np.frombuffer(find('gfx/palette.lmp'), np.uint8).reshape(256, 3); colormap = np.frombuffer(find('gfx/colormap.lmp'), np.uint8)[:16384].reshape(64, 256)
    names = [n for k in paks for n in k.files]; inv = {'files': len(names), 'bytes': sum(s for k in paks for _, s in k.files.values()), 'levels': 0,
                                                       'faces': 0, 'vertices': 0, 'entities': 0, 'bakedLightBytes': 0, 'sounds': sum(n.endswith('.wav') for n in names),
                                                       'models': sum(n.endswith(('.mdl', '.spr')) for n in names)}
    for k in paks:
        for n in k.files:
            if n.startswith('maps/') and n.endswith('.bsp') and not n.startswith('maps/b_'):
                try: L = lumps(k.read(n))
                except ValueError: continue
                inv['levels'] += 1; inv['faces'] += len(L(7))//20; inv['vertices'] += len(L(3))//12; inv['bakedLightBytes'] += len(L(8))
                inv['entities'] += L(0).count(b'"classname"')
    inv['secondsToRead'] = time.time()-started; print('A inventory', json.dumps(inv), flush=True)

    cache = {}
    def level(name):
        if name not in cache: cache[name] = Level(find(f'maps/{name}.bsp'), palette, colormap)
        return cache[name]
    manifest = json.loads((a.data/'manifest.json').read_text())
    scenes = lambda r: json.loads((a.data/r['path']).with_suffix('.snapshots.json').read_text())
    first = next(r for r in manifest['episodes'] if r['split'] == 'train'); frames, _ = load_episode(a.data/first['path'], first['sha256']); sc = scenes(first)
    calibration = []
    for view_rows in (152, 176, 200):
        for aspect in (5/6, 1.):
            e = [np.abs(shrink(render(level(sc[k]['map']), game_camera(sc[k], view_rows, aspect), sc[k]['time'])[0])[:70] - frames[k][:70]).mean()
                 for k in range(0, len(frames), 20)]
            calibration.append({'viewRows': view_rows, 'pixelAspect': aspect, 'trainMAE': float(np.mean(e))})
    best = min(calibration, key=lambda c: c['trainMAE']); view_rows, aspect = best['viewRows'], best['pixelAspect']; rows = int(view_rows*OUT_H/SRC_H)-1
    print('camera', json.dumps(calibration), flush=True)

    groups = {'start': {k: [] for k in ('mae', 'median', 'holdFirst', 'repeatLast')}, 'other': {k: [] for k in ('mae', 'median', 'holdFirst', 'repeatLast')}}
    cells = {k: [] for k in ('mae', 'maeVsDirect', 'holes', 'holdFirst', 'directMAE')}; cellcache, sheet, skipped = {}, [], 0
    test = [r for r in manifest['episodes'] if r['split'] != 'train' and r['branch'] == 'random']
    start_total = sum(len(range(1, r['steps']+1, a.stride)) for r in test if r['maps'] == ['start']); every = max(start_total//a.cell_frames, 1); seen = 0
    for r in test:
        frames, _ = load_episode(a.data/r['path'], r['sha256']); sc = scenes(r); is_start = r['maps'] == ['start']
        for k in range(1, len(frames), a.stride if is_start else 3*a.stride):
            try: lv = level(sc[k]['map'])
            except (ValueError, StopIteration): skipped += 1; continue
            cam = game_camera(sc[k], view_rows, aspect); direct = shrink(render(lv, cam, sc[k]['time'])[0]); truth = frames[k].astype(np.float32)
            g = groups['start' if is_start else 'other']; err = np.abs(direct[:rows]-truth[:rows])
            g['mae'].append(float(err.mean())); g['median'].append(float(np.median(err)))
            g['holdFirst'].append(float(np.abs(frames[0][:rows].astype(np.float32)-truth[:rows]).mean()))
            g['repeatLast'].append(float(np.abs(frames[k-1][:rows].astype(np.float32)-truth[:rows]).mean()))
            if not is_start: continue
            seen += 1
            if seen % every or len(cells['mae']) >= a.cell_frames: continue
            chosen = choose_cells(lv, cam.o)
            if not chosen: skipped += 1; continue
            for q in chosen:
                if q not in cellcache: cellcache[q] = build_cell(lv, np.array(q), a.cube)
            image, holes = splat(cam, np.concatenate([cellcache[q][0] for q in chosen]), np.concatenate([cellcache[q][1] for q in chosen]))
            stored = shrink(image); cells['mae'].append(float(np.abs(stored[:rows]-truth[:rows]).mean())); cells['holes'].append(holes)
            cells['maeVsDirect'].append(float(np.abs(stored[:rows]-direct[:rows]).mean())); cells['holdFirst'].append(g['holdFirst'][-1]); cells['directMAE'].append(g['mae'][-1])
            if len(sheet) < 4: sheet.append(np.concatenate([truth, direct, stored], 1))
        print(r['path'], {k: round(float(np.mean(v)), 2) for k, v in groups['start' if is_start else 'other'].items() if v}, flush=True)
    mean = lambda d: {k: float(np.mean(v)) if v else None for k, v in d.items()}
    direct, other, stored = mean(groups['start']), mean(groups['other']), mean(cells)
    ok_direct = direct['mae'] <= GATE['directMaxMAE'] and direct['mae'] <= GATE['directMaxFractionOfHoldFirst']*direct['holdFirst']
    ok_cells = stored['mae'] is not None and stored['mae'] <= GATE['cellsMaxMAE'] and stored['mae'] <= GATE['cellsMaxFractionOfHoldFirst']*stored['holdFirst']
    a.out.mkdir(parents=True, exist_ok=True)
    if sheet:
        big = np.concatenate(sheet, 0).round().clip(0, 255).astype(np.uint8)
        Image.fromarray(big).resize((big.shape[1]*2, big.shape[0]*2), Image.Resampling.NEAREST).save(a.out/'sheet-realgame_fromfiles_storedcells.png')
    receipt = {'kind': 'jsnow-gods-eye-files-only-test', 'createdUTC': datetime.now(timezone.utc).isoformat(), 'gameExecutedForRenders': False,
               'sourceSHA256': sha(Path(__file__)), 'dataManifestSHA256': sha(a.data/'manifest.json'), 'inventory': inv,
               'cameraCalibration': calibration, 'camera': {'viewRows': view_rows, 'pixelAspect': aspect, 'comparedRowsOf96': rows},
               'directFromFiles': {'heldOutStartFrames': len(groups['start']['mae']), **direct, 'gatePassed': bool(ok_direct)},
               'directOtherLevelsNoGate': {'frames': len(groups['other']['mae']), **other},
               'storedCells': {'frames': len(cells['mae']), 'cubeFace': a.cube, 'lattice': [64, 64, 32], 'cellsBuilt': len(cellcache), **stored, 'gatePassed': bool(ok_cells)},
               'skipped': skipped, 'gate': GATE, 'verdict': 'PASSED' if ok_direct and ok_cells else 'FAILED', 'wallSeconds': time.time()-started,
               'scope': 'LibreQuake files read directly; real frames from the earlier engine capture; static world only; not GTA; not a phone measurement'}
    (a.out/'receipt.json').write_text(json.dumps(receipt, indent=2)+'\n')
    print(json.dumps({k: receipt[k] for k in ('camera', 'directFromFiles', 'directOtherLevelsNoGate', 'storedCells', 'verdict', 'wallSeconds')}, indent=1))


if __name__ == '__main__': main()
