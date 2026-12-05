"""Build and check a JSNOW level package: the whole level as stored views, made from the game's files only.

build     God's Eye reads the level, picks every lattice point a player's eye can reach (from the level's own
          collision data), renders each as six square faces (palette colour + inverse distance) and writes one
          package file plus a manifest. No game code runs.
evaluate  Loads the PACKAGE (not the level) and does in numpy exactly what the phone's shader does: draw the packaged
          proxy mesh, and give each pixel the colour of the nearest stored view that really sees that point
          (4 cells chosen by lattice + line of sight through the packaged occupancy grid). Compared with real frames.
File: 'JSNW', u32 version, u32 header length, JSON header, then raw-deflate blobs addressed from the data start.
"""
import argparse, copy, hashlib, json, multiprocessing, struct, time, zlib
from collections import deque
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

import godseye as g
from data import load_episode, sha

FACES = ((0, 0), (90, 0), (180, 0), (270, 0), (0, 90), (0, -90))
GATE = {'maxMAE': 6.0, 'maxHolesBeforeFill': .01, 'positions': 200}     # the plan's G-IMG, fixed before this tool existed


def deflate(b): c = zlib.compressobj(9, zlib.DEFLATED, -15); return c.compress(b)+c.flush()
def inflate(b): return zlib.decompress(b, -15)
def face_camera(o, k, n): return g.Camera(o, np.radians(FACES[k][0]), np.radians(FACES[k][1]), n, n, n/2-1, n/2-1, n/2-.5, n/2-.5)  # 1-texel overlap


def open_level(content, name):
    paks = [g.Pak(content/'pak0.pak'), g.Pak(content/'pak1.pak')]
    find = lambda f: next(k for k in paks if f in k.files).read(f)
    palette = np.frombuffer(find('gfx/palette.lmp'), np.uint8).reshape(256, 3)
    return g.Level(find(f'maps/{name}.bsp'), palette, np.frombuffer(find('gfx/colormap.lmp'), np.uint8)[:16384].reshape(64, 256))


def empty_many(lv, P):
    node = np.full(len(P), lv.head, np.int64); plane = lv.nodes['plane'].astype(np.int64); child = lv.nodes['children'].astype(np.int64)
    while (node >= 0).any():
        i = np.nonzero(node >= 0)[0]; n = node[i]; pl = lv.planes[plane[n]]
        node[i] = np.where((pl[:, :3]*P[i]).sum(1) - pl[:, 3] >= 0, child[n, 0], child[n, 1])
    return lv.leaf_contents[-1-node] == -1


def teleport_exits(lv):
    return [np.array([float(x) for x in e['origin'].split()]) + [0, 0, g.EYE+24] for e in lv.entities
            if e.get('classname') == 'info_teleport_destination' and 'origin' in e]


def reachable_lattice(lv, eye, grid):
    """Flood fill over lattice points that are open and 16-96 units above something solid, linked by clear lines."""
    g3 = np.array(grid, float); usable = {}
    def ok(k):
        if k not in usable:
            p = np.array(k)*g3; usable[k] = bool(lv.empty(p)) and any(not lv.empty(p-[0, 0, d]) for d in range(16, 104, 8))
        return usable[k]
    clear = lambda a, b: all(lv.empty(np.array(a)*g3 + (np.array(b)-np.array(a))*g3*s) for s in np.linspace(.125, .875, 7))
    seen = set()
    for e in [eye] + teleport_exits(lv):                 # walking start, plus every teleporter exit named in the level data
        base = tuple(np.round(e/g3).astype(int)); near = sorted((dx*dx+dy*dy+dz*dz, (base[0]+dx, base[1]+dy, base[2]+dz))
                                                              for dx in range(-2, 3) for dy in range(-2, 3) for dz in range(-2, 3))
        seen.add(next((k for _, k in near if ok(k)), None))
    seen.discard(None); queue = deque(sorted(seen))
    steps = [(1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)] + [(x, y, z) for x, y in ((1, 0), (-1, 0), (0, 1), (0, -1)) for z in (1, -1)]
    while queue:
        k = queue.popleft()
        for s in steps:
            q = (k[0]+s[0], k[1]+s[1], k[2]+s[2])
            if q not in seen and ok(q) and clear(k, q): seen.add(q); queue.append(q)
    return sorted(tuple(int(x) for x in k) for k in seen)


def mesh_bytes(lv):
    """The level's plain shape as triangles (xyz float32): the proxy the phone draws once per frame."""
    return np.array([[f['v'][0], f['v'][i], f['v'][i+1]] for f in lv.faces for i in range(1, len(f['v'])-1)], np.float32).tobytes()


FWD = np.array([[1, 0, 0], [0, 1, 0], [-1, 0, 0], [0, -1, 0], [0, 0, 1], [0, 0, -1]], float)       # the six cell faces: forward,
RGT = np.array([[0, -1, 0], [1, 0, 0], [0, 1, 0], [-1, 0, 0], [0, -1, 0], [0, -1, 0]], float)      # right
UPV = np.array([[0, 0, 1], [0, 0, 1], [0, 0, 1], [0, 0, 1], [-1, 0, 0], [1, 0, 0]], float)         # and up, as in face_camera


def shade(P, cells, palette, tol=.02, lit=None):
    """The phone's fragment shader in numpy. cells are nearest-first: (position, colour index [6,n,n], inverse depth [6,m,m])."""
    out = np.zeros((len(P), 3), np.uint8); todo = np.ones(len(P), bool); best = np.full(len(P), np.inf)
    for rank, (pos, col, inv) in enumerate(cells):
        rel = P - pos; ar = np.abs(rel)
        face = np.where((ar[:, 0] >= ar[:, 1]) & (ar[:, 0] >= ar[:, 2]), np.where(rel[:, 0] > 0, 0, 2),
                        np.where(ar[:, 1] >= ar[:, 2], np.where(rel[:, 1] > 0, 1, 3), np.where(rel[:, 2] > 0, 4, 5)))
        t = (rel*FWD[face]).sum(1); a = (rel*RGT[face]).sum(1)/t; b = (rel*UPV[face]).sum(1)/t; nc, nd = col.shape[1], inv.shape[1]
        x = np.clip(a*(nd/2-1)+(nd/2-.5), 0, nd-1); y = np.clip((nd/2-.5)-b*(nd/2-1), 0, nd-1)
        x0 = np.floor(x).astype(int); y0 = np.floor(y).astype(int); x1 = np.minimum(x0+1, nd-1); y1 = np.minimum(y0+1, nd-1); fx = x-x0; fy = y-y0
        s = inv[face, y0, x0]*(1-fx)*(1-fy) + inv[face, y0, x1]*fx*(1-fy) + inv[face, y1, x0]*(1-fx)*fy + inv[face, y1, x1]*fx*fy   # exact on flat surfaces
        err = np.where(s > 0, np.abs(1/np.maximum(s, 1e-9) - t)/t, 1e8); seen = err <= tol
        cx = np.clip(np.round(a*(nc/2-1)+(nc/2-.5)), 0, nc-1).astype(int); cy = np.clip(np.round((nc/2-.5)-b*(nc/2-1)), 0, nc-1).astype(int)
        if lit is None: rgb = palette[col[face, cy, cx]]
        else:                                    # the engine's own rule: flash lights lower the light row, then the colour table decides
            texel = col[face, cy, cx, 0].astype(int); row = col[face, cy, cx, 1].astype(int); add = np.zeros(len(P)); n = lit['normal']
            for L in lit['lights']:
                w = np.array(L[:3]) - P; pd = (w*n).sum(1); rad = L[3] - np.abs(pd); inpl = np.linalg.norm(w - n*pd[:, None], axis=1); add += np.where(rad - L[4] > inpl, rad - inpl, 0)
            row2 = (np.maximum(row*256 + 128 - 64*add, 64)//256).astype(int).clip(0, 63); rgb = np.where((row > 63)[:, None], palette[texel], palette[lit['colormap'][row2, texel]])
        take = todo & (seen | (err < best)); out[take] = rgb[take]      # exact view, else the closest match so far
        best = np.where(todo, np.minimum(best, err), best); todo &= ~seen
    return out, float(todo.mean())


def block_mean(x, ss): return x.reshape(x.shape[0]//ss, ss, x.shape[1]//ss, ss, *x.shape[2:]).mean((1, 3))


LEVEL = None; TRUE = None; SS = 1; LIT = False
def render_cell(job):
    """One cell. With supersampling the offline renderer does SS*SS times the work per stored texel; the stored format is identical."""
    key, pos, n = job; col = np.zeros((6, n, n, 2) if LIT else (6, n, n), np.uint8); inv = np.zeros((6, n, n), np.float16)
    for k in range(6):
        if SS == 1: img, z = g.render(LEVEL, face_camera(pos, k, n)); col[k] = img[..., :2] if LIT else img[..., 0]
        else:
            cam = g.Camera(pos, np.radians(FACES[k][0]), np.radians(FACES[k][1]), n*SS, n*SS, (n/2-1)*SS, (n/2-1)*SS, n*SS/2-.5, n*SS/2-.5)
            img, z = g.render(TRUE, cam); rgb = block_mean(img.astype(np.float32), SS).reshape(-1, 3); pal = TRUE.palette.astype(np.float32)
            col[k] = ((rgb*rgb).sum(1)[:, None] - 2*rgb@pal.T + (pal*pal).sum(1)[None]).argmin(1).reshape(n, n)      # nearest palette colour
        with np.errstate(divide='ignore'): iz = np.where(np.isfinite(z), 1/z, 0.)
        inv[k] = iz if SS == 1 else np.where(block_mean((iz > 0).astype(np.float32), SS) == 1, block_mean(iz, SS), 0)
    return key, deflate(col.tobytes()), deflate(inv.tobytes())


def shelves(sizes, width):
    """Place rectangles (w, h) left to right in rows of a sheet of the given width; returns positions and the sheet height."""
    order = sorted(range(len(sizes)), key=lambda i: -sizes[i][1]); at = [None]*len(sizes); x = y = row = 0
    for i in order:
        w, h = sizes[i]
        if x + w > width: x = 0; y += row; row = 0
        at[i] = (x, y); x += w; row = max(row, h)
    return at, max(y + row, 1)


def gpu_job(lv, positions, n, path):
    """Everything the GPU needs to draw this level's stored views: triangles, one record per face, all textures and light maps on two sheets."""
    textures = {}; faces = lv.faces
    for f in faces: textures.setdefault(id(f['tex']), f['tex'])
    ids = list(textures); tw = max(4096, max(t.shape[1] for t in textures.values())); tat, th = shelves([(textures[i].shape[1], textures[i].shape[0]) for i in ids], tw)
    sheet = np.zeros((th, tw), np.uint8); place = {}
    for i, (x, y) in zip(ids, tat): t = textures[i]; sheet[y:y+t.shape[0], x:x+t.shape[1]] = t; place[i] = (x, y, t.shape[1], t.shape[0])
    lit = [k for k, f in enumerate(faces) if f['lm'] is not None]; lat, lh = shelves([faces[k]['lwh'] for k in lit], 2048); maps = np.zeros((lh, 2048), np.float32); where = {}
    for k, (x, y) in zip(lit, lat): w, h = faces[k]['lwh']; maps[y:y+h, x:x+w] = faces[k]['lm']/264; where[k] = (x, y, w, h)
    rec = np.zeros((len(faces), 24), np.float32); corners = []
    for k, f in enumerate(faces):
        rec[k, 0:4] = f['S'][0]; rec[k, 4:8] = f['S'][1]; rec[k, 8:11] = f['n']; rec[k, 11] = f['d']; rec[k, 12:16] = place[id(f['tex'])]
        rec[k, 16:20] = where.get(k, (0, 0, 1, 1)); rec[k, 20:22] = f['lo']; rec[k, 22] = 3 if f['sky'] else 2 if f['special'] else 1 if f['lm'] is None else 0
        corners += [[*f['v'][j], k] for i in range(1, len(f['v'])-1) for j in (0, i, i+1)]
    blobs = [np.array(corners, np.float32).tobytes(), rec.tobytes(), sheet.tobytes(), maps.tobytes(), np.array(positions, np.float32).tobytes()]; off = np.cumsum([0]+[len(b) for b in blobs])
    span = lambda i: [int(off[i]), len(blobs[i])]
    hj = json.dumps({'face': n, 'vertices': span(0), 'faces': span(1), 'textures': {'size': [int(tw), int(th)], 'blob': span(2)}, 'lightmaps': {'size': [2048, int(lh)], 'blob': span(3)}, 'cells': span(4)}).encode()
    Path(path).write_bytes(b'JSNP' + struct.pack('<II', 1, len(hj)) + hj + b''.join(blobs))


def build(a):
    global LEVEL, TRUE, SS, LIT
    SS = a.supersample; LIT = bool(getattr(a, 'lit', False))
    a.gpu = getattr(a, 'gpu', None)                      # path of the GPU preparation tool, when the stored views are drawn on the GPU
    started = time.time(); lv = open_level(a.content, a.level); grid = [float(x) for x in a.grid]
    start = next(e for e in lv.entities if e.get('classname') == 'info_player_start')
    eye = np.array([float(x) for x in start['origin'].split()]) + [0, 0, g.EYE]
    keys = reachable_lattice(lv, eye, grid)[:a.limit]; g3 = np.array(grid); print('cells to render', len(keys), 'lattice seconds', round(time.time()-started, 1), flush=True)
    TRUE = lv; LEVEL = copy.copy(lv); LEVEL.palette = np.repeat(np.arange(256, dtype=np.uint8)[:, None], 3, 1)     # render palette indices
    if LIT:                                              # store texel number and light row separately, so lighting can change at play time
        code = np.arange(16384); LEVEL.colormap = code.reshape(64, 256); LEVEL.palette = np.stack([code % 256, code//256, code*0], 1).astype(np.uint8)
        LEVEL.special_palette = np.stack([np.arange(256), np.full(256, 255), np.zeros(256)], 1).astype(np.uint8)
    P = np.array(keys)*g3; lo = np.floor((P.min(0)-[160, 160, 96])/16)*16; dims = np.ceil((P.max(0)+[160, 160, 96]-lo)/16).astype(int)
    zz, yy, xx = np.meshgrid(np.arange(dims[2]), np.arange(dims[1]), np.arange(dims[0]), indexing='ij')
    centres = lo + (np.stack([xx, yy, zz], -1).reshape(-1, 3)+.5)*16
    occ = deflate(np.packbits(empty_many(lv, centres), bitorder='little').tobytes())
    mesh = deflate(mesh_bytes(lv)); cm = lv.colormap.astype(np.uint8).tobytes() if LIT else b''; blobs = [lv.palette.tobytes(), occ, mesh, cm]; header = {'format': 'jsnow-cells-1', 'level': a.level, 'supersample': a.supersample, 'face': a.face, 'grid': grid, 'eye': [float(x) for x in eye],
                                                   'palette': [0, 768], 'occupancy': {'origin': [float(x) for x in lo], 'voxel': 16, 'dims': [int(x) for x in dims], 'blob': [768, len(occ)]},
              'mesh': {'blob': [768+len(occ), len(mesh)], 'triangles': len(mesh_bytes(lv))//36}, 'cells': []}
    if LIT: header['colour'] = 'lit'; header['colormap'] = [768+len(occ)+len(mesh), len(cm)]
    offset = 768+len(occ)+len(mesh)+len(cm); done = 0
    def rendered():
        if not a.gpu:
            with multiprocessing.get_context('fork').Pool(a.workers) as pool: yield from pool.imap(render_cell, [(k, np.array(k)*g3, a.face) for k in keys], chunksize=4)
            return
        # The GPU draws the stored views (texel number + light row, inverse distance); this process only reads files and packs.
        if not LIT or SS != 1: raise SystemExit('--gpu prepares light-row packages without supersampling: add --lit')
        a.out.mkdir(parents=True, exist_ok=True); job = a.out/f'{a.level}.jsnp'; cells = a.out/f'{a.level}.cells'; gpu_job(lv, np.array(keys)*g3, a.face, job)
        import subprocess
        run = subprocess.run([str(a.gpu), str(job), str(cells)], capture_output=True, text=True)
        if run.returncode: raise SystemExit('GPU preparation failed: ' + run.stderr.strip())
        print('gpu', run.stdout.strip(), flush=True); build.gpu = json.loads(run.stdout); raw = cells.read_bytes(); o = 0
        for k in keys:
            nc, nd = struct.unpack('<II', raw[o:o+8]); yield k, raw[o+8:o+8+nc], raw[o+8+nc:o+8+nc+nd]; o += 8+nc+nd
        job.unlink(); cells.unlink()
    if True:
        for key, c, d in rendered():
            header['cells'].append({'k': [int(x) for x in key], 'c': [offset, len(c)], 'd': [offset+len(c), len(d)]}); blobs += [c, d]; offset += len(c)+len(d); done += 1
            if done % 50 == 0: print(done, 'cells', round(time.time()-started), 's', offset >> 20, 'MiB', flush=True)
    hj = json.dumps(header, separators=(',', ':')).encode(); a.out.mkdir(parents=True, exist_ok=True); pack = a.out/f'{a.level}.jsnw'
    pack.write_bytes(b'JSNW' + struct.pack('<II', 1, len(hj)) + hj + b''.join(blobs))
    manifest = {'kind': 'jsnow-level-package', 'createdUTC': datetime.now(timezone.utc).isoformat(), 'level': a.level, 'file': pack.name, 'bytes': pack.stat().st_size,
                'sha256': sha(pack), 'cells': len(keys), 'face': a.face, 'grid': grid, 'supersample': a.supersample, 'gameExecuted': False, 'buildSeconds': time.time()-started,
                'renderer': 'metal (GPU): ' + json.dumps(build.gpu) if a.gpu else 'numpy (CPU)',
                'sourceSHA256': {f: sha(Path(__file__).parent/f) for f in ('pack.py', 'godseye.py')},
                'gameFilesSHA256': {f: sha(a.content/f) for f in ('pak0.pak', 'pak1.pak')}}
    (a.out/'manifest.json').write_text(json.dumps(manifest, indent=2)+'\n'); print(json.dumps(manifest, indent=1))


class Pack:
    def __init__(self, path):
        b = Path(path).read_bytes(); assert b[:4] == b'JSNW'; version, n = struct.unpack('<II', b[4:12]); self.h = json.loads(b[12:12+n]); self.data = memoryview(b)[12+n:]
        blob = lambda r: bytes(self.data[r[0]:r[0]+r[1]]); self.blob = blob; self.palette = np.frombuffer(blob(self.h['palette']), np.uint8).reshape(256, 3)
        o = self.h['occupancy']; self.origin = np.array(o['origin']); self.dims = np.array(o['dims'])
        self.open = np.unpackbits(np.frombuffer(inflate(blob(o['blob'])), np.uint8), bitorder='little')[:self.dims.prod()].reshape(self.dims[2], self.dims[1], self.dims[0]).astype(bool)
        self.grid = np.array(self.h['grid']); self.n = self.h['face']; self.cells = {tuple(c['k']): c for c in self.h['cells']}; self.cache = {}
        self.lit = self.h.get('colour') == 'lit'; self.colormap = np.frombuffer(blob(self.h['colormap']), np.uint8).reshape(64, 256) if self.lit else None
        tris = np.frombuffer(inflate(blob(self.h['mesh']['blob'])), np.float32).reshape(-1, 3, 3).astype(np.float64)
        normal = np.cross(tris[:, 1]-tris[:, 0], tris[:, 2]-tris[:, 0]); length = np.linalg.norm(normal, axis=1); keep = length > 1e-6
        self.tris = tris[keep]; self.tn = normal[keep]/length[keep, None]; self.td = (self.tn*self.tris[:, 0]).sum(1)
        self.ten = np.cross(self.tn[:, None, :], np.roll(self.tris, -1, 1)-self.tris); self.ten /= np.maximum(np.linalg.norm(self.ten, axis=2, keepdims=True), 1e-9)
        self.teo = (self.tris*self.ten).sum(2)

    def is_open(self, p):
        v = np.floor((p-self.origin)/16).astype(int)
        return bool((v >= 0).all() and (v < self.dims).all() and self.open[v[2], v[1], v[0]])

    def choose(self, p, count=6):
        """The phone's rule: nearest lattice cells within 2 steps whose line to the camera is open in the occupancy grid."""
        base = np.round(p/self.grid).astype(int); found = []
        for dx in range(-2, 3):
            for dy in range(-2, 3):
                for dz in range(-2, 3):
                    k = (base[0]+dx, base[1]+dy, base[2]+dz)
                    if k not in self.cells: continue
                    q = np.array(k)*self.grid; d = float(np.linalg.norm(q-p)); steps = max(int(d/8), 1)
                    clear = all(self.is_open(p+(q-p)*s/steps) for s in range(1, steps))
                    found.append((0 if clear else 1, d, k))
        return [k for _, _, k in sorted(found)[:count]]

    def cell(self, k):
        if k not in self.cache:
            c = self.cells[k]; n = self.n
            if len(self.cache) > 120: self.cache.clear()
            self.cache[k] = (np.array(k)*self.grid, np.frombuffer(inflate(self.blob(c['c'])), np.uint8).reshape((6, n, n, 2) if self.lit else (6, n, n)),
                             np.frombuffer(inflate(self.blob(c['d'])), np.float16).reshape(6, n, n).astype(np.float32))
        return self.cache[k]

    def depth(self, cam):
        """Distance of the proxy mesh under each pixel (on the phone this is ordinary triangle rasterisation)."""
        h, w = cam.h, cam.w; z = np.full((h, w), np.inf); self.hit = np.zeros((h, w), int); c = self.tris - cam.o; zc = c@cam.f
        for i in np.nonzero(zc.max(1) > .5)[0]:
            if zc[i].min() < .5: x0, x1, y0, y1 = 0, w, 0, h
            else:
                px = cam.xc + cam.xs*(c[i]@cam.r)/zc[i]; py = cam.yc - cam.ys*(c[i]@cam.u)/zc[i]
                x0, x1 = max(int(np.floor(px.min())), 0), min(int(np.ceil(px.max()))+1, w); y0, y1 = max(int(np.floor(py.min())), 0), min(int(np.ceil(py.max()))+1, h)
                if x0 >= x1 or y0 >= y1: continue
            D = cam.dirs[y0:y1, x0:x1]; den = D@self.tn[i]
            with np.errstate(divide='ignore', invalid='ignore'): tt = (self.td[i]-self.tn[i]@cam.o)/den
            ok = (np.abs(den) > 1e-9) & (tt > .5) & (tt < z[y0:y1, x0:x1])
            if not ok.any(): continue
            idx = np.nonzero(ok); sd = (cam.o + tt[idx][:, None]*D[idx])@self.ten[i].T - self.teo[i]; inside = (sd.min(1) >= -.05) | (sd.max(1) <= .05)
            z[idx[0][inside]+y0, idx[1][inside]+x0] = tt[idx][inside]; self.hit[idx[0][inside]+y0, idx[1][inside]+x0] = i
        return z

    def view(self, cam, lights=()):
        z = self.depth(cam); m = np.isfinite(z); image = np.zeros((cam.h, cam.w, 3), np.uint8)
        lit = {'colormap': self.colormap, 'lights': lights, 'normal': self.tn[self.hit[m]]} if self.lit else None
        rgb, unseen = shade(cam.o + z[m][:, None]*cam.dirs[m], [self.cell(k) for k in self.choose(cam.o)], self.palette, lit=lit); image[m] = rgb
        return image, unseen


def evaluation_frames(data, level, count):
    manifest = json.loads((data/'manifest.json').read_text()); rows = []
    for r in manifest['episodes']:
        if r['split'] != 'train' and r['maps'] == [level]: rows += [(r, k) for k in range(1, r['steps']+1)]
    pick = [rows[i] for i in np.linspace(0, len(rows)-1, count).round().astype(int)]; frames, scenes, cache = [], [], {}
    for r, k in pick:
        if r['path'] not in cache: cache[r['path']] = (load_episode(data/r['path'], r['sha256'])[0], json.loads((data/r['path']).with_suffix('.snapshots.json').read_text()))
        f, s = cache[r['path']]; frames.append(f[k]); scenes.append({**s[k], 'episode': r['path'], 'index': k})
    longest = max((r for r in manifest['episodes'] if r['split'] != 'train' and r['maps'] == [level]), key=lambda r: r['steps'])
    path = json.loads((data/longest['path']).with_suffix('.snapshots.json').read_text())
    return np.array(frames), scenes, [{'origin': s['origin'], 'angles': s['angles']} for s in path]


def evaluate(a):
    started = time.time(); pack = Pack(a.pack); frames, scenes, path = evaluation_frames(a.data, pack.h['level'], GATE['positions'])
    view_rows, aspect = 152, 5/6; rows = int(view_rows*g.OUT_H/g.SRC_H)-1; mae, unseen, sheet = [], [], []
    for i, (truth, s) in enumerate(zip(frames, scenes)):
        image, u = pack.view(g.game_camera(s, view_rows, aspect)); out = g.shrink(image)
        mae.append(float(np.abs(out[:rows]-truth[:rows].astype(np.float32)).mean())); unseen.append(u)
        if i % 50 == 0: sheet.append(np.concatenate([truth.astype(np.float32), out], 1)); print(i, round(float(np.mean(mae)), 2), flush=True)
    result = {'kind': 'jsnow-package-image-gate', 'createdUTC': datetime.now(timezone.utc).isoformat(), 'packSHA256': sha(a.pack), 'packBytes': Path(a.pack).stat().st_size,
              'cellsInPack': len(pack.cells), 'proxyTriangles': len(pack.tris), 'positions': len(mae), 'meanAbsoluteError': float(np.mean(mae)), 'worst': float(np.max(mae)),
              'holesBeforeFill': float(np.mean(unseen)), 'comparedRowsOf96': rows, 'gate': GATE, 'seconds': time.time()-started,
              'scope': 'package made from LibreQuake files only vs real engine frames; static world only (weapon, HUD, flames not drawn); numpy model of the phone shader, not the phone'}
    result['verdict'] = 'PASSED' if result['meanAbsoluteError'] <= GATE['maxMAE'] and result['holesBeforeFill'] <= GATE['maxHolesBeforeFill'] else 'FAILED'
    a.out.mkdir(parents=True, exist_ok=True); (a.out/'image-gate.json').write_text(json.dumps(result, indent=2)+'\n')
    np.save(a.out/'eval-truth.npy', frames); (a.out/'eval-poses.json').write_text(json.dumps({'viewRows': view_rows, 'pixelAspect': aspect, 'eyeHeight': g.EYE, 'poses': scenes, 'path': path}))
    from PIL import Image
    Image.fromarray(np.concatenate(sheet, 0).round().clip(0, 255).astype(np.uint8)).save(a.out/'sheet-realgame_package.png'); print(json.dumps(result, indent=1))


def compare(a):
    """Image gate for views rendered by the real Metal renderer (Mac check tool or the iPhone): RGB 320x200 per view."""
    truth = np.load(a.truth); raw = np.frombuffer(Path(a.capture).read_bytes(), np.uint8).reshape(-1, g.SRC_H, g.SRC_W, 3); rows = int(152*g.OUT_H/g.SRC_H)-1
    if len(raw) != len(truth): raise ValueError(f'{len(raw)} captured views for {len(truth)} real frames')
    mae = [float(np.abs(g.shrink(raw[i])[:rows]-truth[i][:rows].astype(np.float32)).mean()) for i in range(len(truth))]
    result = {'kind': 'jsnow-metal-image-gate', 'createdUTC': datetime.now(timezone.utc).isoformat(), 'renderer': a.label, 'captureSHA256': sha(a.capture),
              'positions': len(mae), 'meanAbsoluteError': float(np.mean(mae)), 'worst': float(np.max(mae)), 'blackPixelShare': float((raw[:, :152].max(-1) == 0).mean()),
              'gate': GATE, 'verdict': 'PASSED' if np.mean(mae) <= GATE['maxMAE'] else 'FAILED',
              'scope': 'stored views from LibreQuake files drawn by the Metal renderer vs real engine frames; static world only (weapon, HUD, flames not drawn)'}
    Path(a.out).write_text(json.dumps(result, indent=2)+'\n'); print(json.dumps(result, indent=1))


def heavy(a):
    """The heavy offline renderer drawing the evaluation views directly (supersampled), to compare stored views against."""
    lv = open_level(a.content, a.level); poses = json.loads(a.poses.read_text()); ss = a.supersample; out = []
    for i, s in enumerate(poses['poses']):
        cam = g.Camera(np.array(s['origin'])+[0, 0, g.EYE], np.radians(s['angles'][1]), -np.radians(s['angles'][0]), g.SRC_W*ss, g.SRC_H*ss,
                       g.SRC_W/2*ss, g.SRC_W/2*poses['pixelAspect']*ss, g.SRC_W*ss/2-.5, poses['viewRows']*ss/2-.5)
        out.append(g.shrink(block_mean(g.render(lv, cam, s['time'])[0].astype(np.float32), ss).round().astype(np.uint8)).round().astype(np.uint8))
        if i % 50 == 0: print(i, flush=True)
    np.save(a.out, np.array(out)); print('heavy views', len(out))


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__); sub = p.add_subparsers(dest='cmd', required=True)
    b = sub.add_parser('build'); b.add_argument('--content', type=Path, required=True); b.add_argument('--level', default='start'); b.add_argument('--out', type=Path, required=True)
    b.add_argument('--face', type=int, default=256); b.add_argument('--grid', nargs=3, default=[64, 64, 32]); b.add_argument('--workers', type=int, default=2); b.add_argument('--limit', type=int); b.add_argument('--supersample', type=int, default=1); b.add_argument('--lit', action='store_true'); b.add_argument('--gpu', type=Path, help='path of the prepare_mac tool: draw the stored views on the GPU')
    e = sub.add_parser('evaluate'); e.add_argument('--pack', type=Path, required=True); e.add_argument('--data', type=Path, required=True); e.add_argument('--out', type=Path, required=True)
    c = sub.add_parser('compare'); c.add_argument('--capture', type=Path, required=True); c.add_argument('--truth', type=Path, required=True)
    c.add_argument('--label', required=True); c.add_argument('--out', type=Path, required=True)
    h = sub.add_parser('heavy'); h.add_argument('--content', type=Path, required=True); h.add_argument('--level', default='start'); h.add_argument('--poses', type=Path, required=True)
    h.add_argument('--supersample', type=int, default=3); h.add_argument('--out', type=Path, required=True)
    a = p.parse_args(); {'build': build, 'evaluate': evaluate, 'compare': compare, 'heavy': heavy}[a.cmd](a)
