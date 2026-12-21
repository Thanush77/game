"""Builds actors.pga: the moving things of the test game (people, animals, cars, loose objects) for the phone's live renderer.

Sources (Khronos glTF-Sample-Assets): CesiumMan (CC-BY 4.0, Cesium), Fox (CC-BY 4.0, tomkranis / AsoboStudio / scurest),
CarConcept (from a CC0 model by Unity Fan), TrafficCone (CC-BY 4.0). Private test use.

People and animals are subdivided (each triangle into four, shape unchanged) so that a close person carries a modern game's
character load (about 75 000 triangles) and the renderer is measured against that, with lower levels of detail for distance.

File: b'PGA1', u32 header length, JSON header, then blobs. Vertex = 48 bytes: position f32x3, normal f32x3, uv f32x2,
colour u8x4 (sRGB), joints u8x4, weights u8x4 (sum 255), pad u32. Indices u32 (per level of detail, relative to its own
vertex range). Palettes: float4x4 per joint per frame (engine units and axes, model faces +x, z up, origin at the feet).
Textures: RGBA8 sRGB, no mipmaps (the phone makes them). Every blob is raw deflate: [offset, stored length, unpacked length].
"""
import io, json, math, struct, sys, zlib
from pathlib import Path
import numpy as np
import pygltflib
from PIL import Image
import meshoptimizer

ROOT = Path(sys.argv[1] if len(sys.argv) > 1 else '/home/claude/scenes/gsa/Models')
OUT = Path(sys.argv[2] if len(sys.argv) > 2 else 'actors.pga')
FPS = 30.0
# glTF: y up, a model faces +z, +x is its left. Engine: z up, faces +x, +y is its left.
TO_ENGINE = np.array([[0, 0, 1, 0], [1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 0, 1]], np.float64)

COMPONENTS = {5120: np.int8, 5121: np.uint8, 5122: np.int16, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}
WIDTH = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4, 'MAT4': 16}


class Gltf:
    def __init__(self, path):
        self.g = pygltflib.GLTF2().load(str(path)); self.path = Path(path)
        self.bin = self.g.binary_blob() if str(path).endswith('.glb') else None
        self.buffers = {}

    def buffer(self, i):
        if i not in self.buffers:
            b = self.g.buffers[i]
            self.buffers[i] = self.bin if b.uri is None else (self.path.parent / b.uri).read_bytes()
        return self.buffers[i]

    def accessor(self, i, normalise=False):
        a = self.g.accessors[i]; v = self.g.bufferViews[a.bufferView]; dt = COMPONENTS[a.componentType]; n = WIDTH[a.type]
        raw = self.buffer(v.buffer); start = (v.byteOffset or 0) + (a.byteOffset or 0); item = np.dtype(dt).itemsize * n
        stride = v.byteStride or item
        if stride == item: arr = np.frombuffer(raw, dt, a.count * n, start).reshape(a.count, n)
        else: arr = np.stack([np.frombuffer(raw, dt, n, start + k * stride) for k in range(a.count)])
        arr = arr.astype(np.float64) if dt == np.float32 or not normalise else arr.astype(np.float64) / np.iinfo(dt).max
        return arr

    def image(self, i):
        im = self.g.images[i]
        if im.bufferView is not None:
            v = self.g.bufferViews[im.bufferView]; raw = self.buffer(v.buffer)[(v.byteOffset or 0):(v.byteOffset or 0) + v.byteLength]
        else: raw = (self.path.parent / im.uri).read_bytes()
        return Image.open(io.BytesIO(raw)).convert('RGBA')


def quat_to_mat(q):
    x, y, z, w = q; return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                                    [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                                    [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])


def slerp(a, b, t):
    a = np.asarray(a, float); b = np.asarray(b, float); d = np.dot(a, b)
    if d < 0: b = -b; d = -d
    if d > 0.9995: r = a + t * (b - a); return r / np.linalg.norm(r)
    th = math.acos(d); return (math.sin((1 - t) * th) * a + math.sin(t * th) * b) / math.sin(th)


def node_trs(n):
    if n.matrix is not None: return np.array(n.matrix, float).reshape(4, 4).T
    m = np.eye(4)
    s = np.array(n.scale if n.scale is not None else [1, 1, 1], float)
    r = quat_to_mat(n.rotation if n.rotation is not None else [0, 0, 0, 1])
    m[:3, :3] = r * s[None, :]; m[:3, 3] = n.translation if n.translation is not None else [0, 0, 0]
    return m


def globals_at(gl, anim, t):
    """Global matrix of every node at time t of an animation (None = rest pose)."""
    g = gl.g; local = []
    over = {}
    if anim is not None:
        for ch in anim.channels:
            s = anim.samplers[ch.sampler]; times = gl.accessor(s.input)[:, 0]; vals = gl.accessor(s.output, normalise=True)
            if s.interpolation == 'CUBICSPLINE': vals = vals.reshape(len(times), 3, -1)[:, 1]
            tt = min(max(t, times[0]), times[-1]); k = int(np.searchsorted(times, tt, side='right') - 1); k = min(max(k, 0), len(times) - 1); k2 = min(k + 1, len(times) - 1)
            f = 0.0 if k2 == k or s.interpolation == 'STEP' else (tt - times[k]) / (times[k2] - times[k])
            v = slerp(vals[k], vals[k2], f) if ch.target.path == 'rotation' else vals[k] * (1 - f) + vals[k2] * f
            over.setdefault(ch.target.node, {})[ch.target.path] = v
    for i, n in enumerate(g.nodes):
        if i in over and n.matrix is None:
            o = over[i]; m = np.eye(4)
            s = np.array(o.get('scale', n.scale if n.scale is not None else [1, 1, 1]), float)
            r = quat_to_mat(o.get('rotation', n.rotation if n.rotation is not None else [0, 0, 0, 1]))
            m[:3, :3] = r * s[None, :]; m[:3, 3] = o.get('translation', n.translation if n.translation is not None else [0, 0, 0]); local.append(m)
        else: local.append(node_trs(n))
    out = [None] * len(g.nodes)
    def walk(i, parent):
        out[i] = parent @ local[i]
        for c in (g.nodes[i].children or []): walk(c, out[i])
    for r in g.scenes[g.scene or 0].nodes: walk(r, np.eye(4))
    for i in range(len(out)):
        if out[i] is None: out[i] = local[i]
    return out


def subdivide(pos, nrm, uv, col, joints, weights, idx):
    """Each triangle into four through shared edge midpoints; attributes averaged, bone weights merged (top four kept)."""
    pos, nrm, uv, col = list(pos), list(nrm), list(uv), list(col); joints, weights = list(joints), list(weights); mid = {}; out = []
    def midpoint(a, b):
        key = (min(a, b), max(a, b))
        if key in mid: return mid[key]
        pos.append((pos[a] + pos[b]) / 2); n = nrm[a] + nrm[b]; nrm.append(n / max(np.linalg.norm(n), 1e-9)); uv.append((uv[a] + uv[b]) / 2); col.append((col[a] + col[b]) / 2)
        acc = {}
        for j, w in zip(joints[a], weights[a]): acc[int(j)] = acc.get(int(j), 0) + w / 2
        for j, w in zip(joints[b], weights[b]): acc[int(j)] = acc.get(int(j), 0) + w / 2
        top = sorted(acc.items(), key=lambda kv: -kv[1])[:4]; s = sum(w for _, w in top) or 1
        jj = [j for j, _ in top] + [0] * (4 - len(top)); ww = [w / s for _, w in top] + [0] * (4 - len(top))
        joints.append(np.array(jj)); weights.append(np.array(ww)); mid[key] = len(pos) - 1; return mid[key]
    for a, b, c in idx.reshape(-1, 3):
        ab, bc, ca = midpoint(a, b), midpoint(b, c), midpoint(c, a)
        out += [a, ab, ca, ab, b, bc, ca, bc, c, ab, bc, ca]
    return np.array(pos), np.array(nrm), np.array(uv), np.array(col), np.array(joints), np.array(weights), np.array(out, np.uint32)


def mesh_parts(gl, mesh_index, sample_texture):
    """All primitives of a mesh merged: positions, normals, uv, colour (material factor x vertex colour, x texture if baked)."""
    P, N, U, C, J, W, I = [], [], [], [], [], [], []; base = 0; tex_index = None
    for prim in gl.g.meshes[mesh_index].primitives:
        a = prim.attributes; p = gl.accessor(a.POSITION); n = len(p)
        nr = gl.accessor(a.NORMAL) if a.NORMAL is not None else np.tile([0, 1, 0], (n, 1))
        uv = gl.accessor(a.TEXCOORD_0) if a.TEXCOORD_0 is not None else np.zeros((n, 2))
        col = np.ones((n, 4))
        if a.COLOR_0 is not None: c0 = gl.accessor(a.COLOR_0, normalise=True); col[:, :c0.shape[1]] = c0
        mat = gl.g.materials[prim.material] if prim.material is not None else None
        if mat is not None and mat.pbrMetallicRoughness is not None:
            pbr = mat.pbrMetallicRoughness; col *= np.array(pbr.baseColorFactor or [1, 1, 1, 1])[None, :]
            if pbr.baseColorTexture is not None:
                ti = gl.g.textures[pbr.baseColorTexture.index].source
                if sample_texture:
                    img = np.asarray(gl.image(ti), np.float64) / 255; h, w = img.shape[:2]
                    xs = np.clip((uv[:, 0] % 1) * w, 0, w - 1).astype(int); ys = np.clip((uv[:, 1] % 1) * h, 0, h - 1).astype(int)
                    col *= img[ys, xs]
                elif tex_index is None: tex_index = ti
        j = gl.accessor(a.JOINTS_0) if a.JOINTS_0 is not None else np.zeros((n, 4))
        w = gl.accessor(a.WEIGHTS_0, normalise=True) if a.WEIGHTS_0 is not None else np.zeros((n, 4))
        idx = gl.accessor(prim.indices)[:, 0].astype(np.uint32) if prim.indices is not None else np.arange(n, dtype=np.uint32)
        P.append(p); N.append(nr); U.append(uv); C.append(col); J.append(j); W.append(w); I.append(idx + base); base += n
    return np.concatenate(P), np.concatenate(N), np.concatenate(U), np.concatenate(C), np.concatenate(J), np.concatenate(W), np.concatenate(I), tex_index


def pack_vertices(pos, nrm, uv, col, joints, weights):
    n = len(pos); v = np.zeros(n, dtype=[('p', '<f4', 3), ('n', '<f4', 3), ('uv', '<f4', 2), ('c', 'u1', 4), ('j', 'u1', 4), ('w', 'u1', 4), ('pad', '<u4')])
    v['p'] = pos; v['n'] = nrm; v['uv'] = uv
    lin = np.clip(col[:, :3], 0, 1); srgb = np.where(lin <= 0.0031308, 12.92 * lin, 1.055 * np.power(lin, 1 / 2.4) - 0.055)
    v['c'][:, :3] = np.round(srgb * 255); v['c'][:, 3] = 255
    v['j'] = np.clip(joints, 0, 255)
    w = np.clip(weights, 0, None); s = w.sum(1, keepdims=True); w = np.where(s > 0, w / np.maximum(s, 1e-9), 0); wq = np.round(w * 255).astype(int)
    wq[:, 0] += np.where(s[:, 0] > 0, 255 - wq.sum(1), 0); v['w'] = np.clip(wq, 0, 255)
    return v.tobytes()


class Writer:
    def __init__(self): self.blobs = bytearray(); self.models = {}
    def put(self, b, align=16):
        """Raw deflate, as in .jsnw packages: [offset, stored length, unpacked length]."""
        c = zlib.compressobj(6, zlib.DEFLATED, -15); z = c.compress(bytes(b)) + c.flush()
        o = len(self.blobs); self.blobs += z; return [o, len(z), len(b)]


def skinned(w, name, path, height_in, clips, lods=(2, 1, 0), clip_names=None, yaw_fix=0.0):
    gl = Gltf(path); g = gl.g
    mesh_node = next(i for i, n in enumerate(g.nodes) if n.mesh is not None and n.skin is not None)
    skin = g.skins[g.nodes[mesh_node].skin]; ibm = gl.accessor(skin.inverseBindMatrices).reshape(-1, 4, 4).transpose(0, 2, 1)
    pos, nrm, uv, col, joints, weights, idx, tex = mesh_parts(gl, g.nodes[mesh_node].mesh, sample_texture=False)
    # size and placement from the rest pose: feet on z = 0, centred, height scaled to height_in
    rest = globals_at(gl, None, 0); M = np.stack([rest[j] @ ibm[k] for k, j in enumerate(skin.joints)])
    def skin_positions(Ms):
        hp = np.c_[pos, np.ones(len(pos))]; out = np.zeros((len(pos), 4))
        for k in range(4): out += weights[:, k:k + 1] * np.einsum('vab,vb->va', Ms[joints[:, k].astype(int)], hp)
        return out[:, :3]
    yaw = np.eye(4); c, s = math.cos(math.radians(yaw_fix)), math.sin(math.radians(yaw_fix)); yaw[:2, :2] = [[c, -s], [s, c]]
    rp = (yaw @ TO_ENGINE @ np.c_[skin_positions(M), np.ones(len(pos))].T).T[:, :3]
    scale = height_in / (rp[:, 2].max() - rp[:, 2].min()); place = np.eye(4); place[:3, :3] *= scale
    place[:3, 3] = [-(rp[:, 0].max() + rp[:, 0].min()) / 2 * scale, -(rp[:, 1].max() + rp[:, 1].min()) / 2 * scale, -rp[:, 2].min() * scale]
    C = place @ yaw @ TO_ENGINE
    # clips: palettes per frame; horizontal drift of the first joint removed so the clip walks on the spot
    palettes = bytearray(); clip_meta = []; frame_base = 0
    for ci in clips:
        anim = g.animations[ci]; tmax = max(gl.accessor(a.input)[-1, 0] for a in anim.samplers); frames = max(2, int(round(tmax * FPS)))
        mats = []
        for f in range(frames):
            gm = globals_at(gl, anim, f / FPS); Ms = np.stack([C @ gm[j] @ ibm[k] for k, j in enumerate(skin.joints)])
            mats.append(Ms)
        mats = np.stack(mats); root = np.array([(C @ globals_at(gl, anim, f / FPS)[skin.joints[0]])[:3, 3] for f in range(frames)])
        drift = root[:, :2] - root[:1, :2]; mats[:, :, 0, 3] -= drift[:, None, 0]; mats[:, :, 1, 3] -= drift[:, None, 1]
        palettes += mats.astype(np.float32).transpose(0, 1, 3, 2).tobytes()                 # column-major for Metal
        clip_meta.append({'name': (clip_names or {}).get(ci, anim.name or f'clip{ci}'), 'frames': frames, 'fps': FPS, 'first': frame_base}); frame_base += frames
    levels = []; vblob = bytearray(); iblob = bytearray()
    p, n, u, cc, jj, ww, ii = pos, nrm, uv, col, joints, weights, idx; meshes = {0: (p, n, u, cc, jj, ww, ii)}
    for k in range(1, max(lods) + 1): p, n, u, cc, jj, ww, ii = subdivide(p, n, u, cc, jj, ww, ii); meshes[k] = (p, n, u, cc, jj, ww, ii)
    for k in lods:
        p, n, u, cc, jj, ww, ii = meshes[k]; vo = len(vblob) // 48; vblob += pack_vertices(p, n, u, cc, jj, ww); io_ = len(iblob) // 4; iblob += ii.astype(np.uint32).tobytes()
        levels.append({'vertexFirst': vo, 'vertexCount': len(p), 'indexFirst': io_, 'indexCount': len(ii)})
    texture = None
    if tex is not None:
        img = gl.image(tex); img.thumbnail((1024, 1024)); texture = {'width': img.width, 'height': img.height, 'blob': w.put(np.asarray(img, np.uint8).tobytes())}
    w.models[name] = {'joints': len(skin.joints), 'levels': levels, 'clips': clip_meta, 'texture': texture, 'height': height_in,
                      'radius': float(np.abs((place @ np.c_[rp, np.ones(len(rp))].T).T[:, :3]).max()),
                      'vertices': w.put(bytes(vblob)), 'indices': w.put(bytes(iblob), 4), 'palettes': w.put(bytes(palettes))}
    print(name, 'joints', len(skin.joints), 'levels (triangles)', [l['indexCount'] // 3 for l in levels], 'clips', [(c['name'], c['frames']) for c in clip_meta])


def rigid(w, name, path, length_in=None, height_in=None, keep=(1.0, 0.25, 0.0625), yaw_fix=0.0, drop=()):
    gl = Gltf(path); g = gl.g; rest = globals_at(gl, None, 0); P, N, U, C, I = [], [], [], [], []; base = 0
    for i, node in enumerate(g.nodes):
        if node.mesh is None or any(d.lower() in (node.name or '').lower() for d in drop): continue
        p, n, u, c, _, _, idx, _ = mesh_parts(gl, node.mesh, sample_texture=True); m = rest[i]
        p = (m @ np.c_[p, np.ones(len(p))].T).T[:, :3]; n = (m[:3, :3] @ n.T).T; n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
        P.append(p); N.append(n); U.append(u); C.append(c); I.append(idx + base); base += len(p)
    pos, nrm, uv, col, idx = np.concatenate(P), np.concatenate(N), np.concatenate(U), np.concatenate(C), np.concatenate(I)
    yaw = np.eye(4); c, s = math.cos(math.radians(yaw_fix)), math.sin(math.radians(yaw_fix)); yaw[:2, :2] = [[c, -s], [s, c]]
    T = yaw @ TO_ENGINE; pos = (T @ np.c_[pos, np.ones(len(pos))].T).T[:, :3]; nrm = (T[:3, :3] @ nrm.T).T
    ext = pos.max(0) - pos.min(0); scale = (length_in / ext[0]) if length_in else (height_in / ext[2])
    pos = (pos - [(pos[:, 0].max() + pos[:, 0].min()) / 2, (pos[:, 1].max() + pos[:, 1].min()) / 2, pos[:, 2].min()]) * scale
    levels = []; vblob = bytearray(); iblob = bytearray(); zeros = np.zeros((len(pos), 4))
    vo = 0; vblob += pack_vertices(pos, nrm, uv, col, zeros, zeros)
    for k in keep:
        if k >= 1: ii = idx.astype(np.uint32)
        else:
            dest = np.zeros(len(idx), np.uint32); target = max(3, int(len(idx) * k) // 3 * 3)
            cnt = meshoptimizer.simplify(dest, idx.astype(np.uint32), pos.astype(np.float32), target_index_count=target, target_error=0.05); ii = dest[:cnt]
        io_ = len(iblob) // 4; iblob += ii.tobytes(); levels.append({'vertexFirst': 0, 'vertexCount': len(pos), 'indexFirst': io_, 'indexCount': len(ii)})
    w.models[name] = {'joints': 0, 'levels': levels, 'clips': [], 'texture': None, 'height': float(pos[:, 2].max()), 'radius': float(np.abs(pos).max()),
                      'size': [float(x) for x in pos.max(0) - pos.min(0)], 'vertices': w.put(bytes(vblob)), 'indices': w.put(bytes(iblob), 4), 'palettes': None}
    print(name, 'levels (triangles)', [l['indexCount'] // 3 for l in levels], 'size in', [round(x) for x in pos.max(0) - pos.min(0)])


def barrel(w, name, radius=12.0, height=34.0, segments=48, rings=12, colour=(0.55, 0.12, 0.08)):
    """An oil drum: a ribbed cylinder with caps (about 1 900 triangles)."""
    P, N, I = [], [], []
    for r in range(rings + 1):
        z = height * r / rings; bulge = 1 + 0.03 * math.cos(r / rings * 2 * math.pi * 3)
        for s in range(segments + 1):
            a = 2 * math.pi * s / segments; P.append([radius * bulge * math.cos(a), radius * bulge * math.sin(a), z]); N.append([math.cos(a), math.sin(a), 0])
    for r in range(rings):
        for s in range(segments):
            a = r * (segments + 1) + s; b = a + segments + 1; I += [a, b, a + 1, a + 1, b, b + 1]
    for z, nz in ((0.0, -1.0), (height, 1.0)):
        c = len(P); P.append([0, 0, z]); N.append([0, 0, nz])
        for s in range(segments + 1):
            a = 2 * math.pi * s / segments; P.append([radius * math.cos(a), radius * math.sin(a), z]); N.append([0, 0, nz])
        for s in range(segments): I += [c, c + 1 + s, c + 2 + s] if nz > 0 else [c, c + 2 + s, c + 1 + s]
    P, N = np.array(P), np.array(N); col = np.tile([*colour, 1.0], (len(P), 1)); zeros = np.zeros((len(P), 4))
    vblob = pack_vertices(P, N, np.zeros((len(P), 2)), col, zeros, zeros); idx = np.array(I, np.uint32)
    w.models[name] = {'joints': 0, 'levels': [{'vertexFirst': 0, 'vertexCount': len(P), 'indexFirst': 0, 'indexCount': len(idx)}], 'clips': [], 'texture': None,
                      'height': height, 'radius': radius, 'vertices': w.put(vblob), 'indices': w.put(idx.tobytes(), 4), 'palettes': None}
    print(name, 'triangles', len(idx) // 3)


def box(w, name):
    """A unit cube centred on the origin (12 triangles): tracers and impact flashes are stretched copies of it."""
    P, N, I = [], [], []
    for axis in range(3):
        for sign in (-1.0, 1.0):
            n = np.zeros(3); n[axis] = sign; u = np.zeros(3); u[(axis + 1) % 3] = 1; v = np.cross(n, u); c = len(P)
            for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1)): P.append(n * 0.5 + u * a * 0.5 + v * b * 0.5); N.append(n)
            I += [c, c + 1, c + 2, c, c + 2, c + 3]
    P, N = np.array(P), np.array(N); col = np.ones((len(P), 4)); zeros = np.zeros((len(P), 4)); idx = np.array(I, np.uint32)
    w.models[name] = {'joints': 0, 'levels': [{'vertexFirst': 0, 'vertexCount': len(P), 'indexFirst': 0, 'indexCount': len(idx)}], 'clips': [], 'texture': None,
                      'height': 1.0, 'radius': 0.87, 'vertices': w.put(pack_vertices(P, N, np.zeros((len(P), 2)), col, zeros, zeros)), 'indices': w.put(idx.tobytes(), 4), 'palettes': None}


if __name__ == '__main__':
    w = Writer()
    skinned(w, 'human', ROOT / 'CesiumMan/glTF-Binary/CesiumMan.glb', 70.0, clips=[0], lods=(2, 1, 0), clip_names={0: 'walk'})
    skinned(w, 'fox', ROOT / 'Fox/glTF-Binary/Fox.glb', 22.0, clips=[0, 1, 2], lods=(3, 2, 0))
    rigid(w, 'car', ROOT / 'CarConcept/glTF-Binary/CarConcept.glb', length_in=172.0, keep=(1.0, 0.25, 0.0625))
    rigid(w, 'cone', ROOT / 'TrafficCone/glTF-Binary/TrafficCone.glb', height_in=28.0, keep=(1.0,), drop=('GroundPlane', 'Retroreflection', 'Bulb'))
    barrel(w, 'barrel')
    box(w, 'box')
    header = json.dumps({'format': 'PGA1', 'units': 'inches', 'models': w.models}).encode()
    OUT.write_bytes(b'PGA1' + struct.pack('<I', len(header)) + header + bytes(w.blobs))
    print('wrote', OUT, len(header) + len(w.blobs) + 8, 'bytes')
