"""God's Eye for moving things: bakes every person, animal, car and loose object of the test game into skins (pictures), so
the phone never draws their triangles. For each model, each animation frame and each direction around it, an orthographic
picture of its base colour (alpha = coverage), its surface direction and its depth. On the phone each moving thing is then one
flat card that shows the right picture, lit by the scene's light and depth-tested against the stored world.

File skins.pgs: b'PGS1', u32 header length, JSON header, then raw-deflate blobs ([offset, stored, unpacked]).
Per model: two RGBA8 texture arrays of size x size, slice = frame * views + view:
  colour: sRGB base colour, alpha = coverage
  shape:  rgb = model-space surface direction * 0.5 + 0.5, a = depth (0 = nearest plane, 255 = farthest, over 2 * radius)
View v looks at the model from azimuth 360 * v / views degrees (0 = from the model's front, +x), level, orthographic.
"""
import json, math, struct, sys, zlib
from pathlib import Path
import numpy as np

ACTORS = Path(sys.argv[1] if len(sys.argv) > 1 else '/home/claude/bake/actors.pga')
OUT = Path(sys.argv[2] if len(sys.argv) > 2 else '/home/claude/bake/skins.pgs')
DT = np.dtype([('p', '<f4', 3), ('n', '<f4', 3), ('uv', '<f4', 2), ('c', 'u1', 4), ('j', 'u1', 4), ('w', 'u1', 4), ('pad', '<u4')])

# model: (views, size in pixels, frame step per clip, supersampling)
PLAN = {'human': (16, 160, 2, 2), 'fox': (16, 112, 3, 2), 'car': (32, 256, 1, 2), 'barrel': (8, 64, 1, 2), 'cone': (8, 64, 1, 2)}


def read_actors(path):
    raw = path.read_bytes(); hl = struct.unpack('<I', raw[4:8])[0]; h = json.loads(raw[8:8 + hl]); base = 8 + hl
    blob = lambda b: zlib.decompress(raw[base + b[0]: base + b[0] + b[1]], -15) if b else None
    return h, blob


def posed(model, blob, frame):
    v = np.frombuffer(blob(model['vertices']), DT); L = model['levels'][0]
    v = v[L['vertexFirst']: L['vertexFirst'] + L['vertexCount']]
    idx = np.frombuffer(blob(model['indices']), np.uint32)[L['indexFirst']: L['indexFirst'] + L['indexCount']].reshape(-1, 3)
    p = v['p'].astype(np.float64); n = v['n'].astype(np.float64)
    if model['joints']:
        pal = np.frombuffer(blob(model['palettes']), np.float32).reshape(-1, model['joints'], 4, 4).transpose(0, 1, 3, 2)[frame].astype(np.float64)
        w = v['w'].astype(np.float64) / 255; hp = np.c_[p, np.ones(len(p))]; hn = np.c_[n, np.zeros(len(n))]; P = np.zeros((len(p), 4)); N = np.zeros((len(p), 4))
        for k in range(4):
            M = pal[v['j'][:, k].astype(int)]; P += w[:, k:k + 1] * np.einsum('vab,vb->va', M, hp); N += w[:, k:k + 1] * np.einsum('vab,vb->va', M, hn)
        p, n = P[:, :3], N[:, :3]
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
    col = v['c'][:, :3].astype(np.float64) / 255; col = np.where(col <= 0.04045, col / 12.92, ((col + 0.055) / 1.055) ** 2.4)
    return p, n, v['uv'].astype(np.float64), col, idx


def frames_of(model, step):
    if not model['clips']: return [0]
    out = []
    for c in model['clips']: out += list(range(c['first'], c['first'] + c['frames'], step))
    return out


def bake_model(mi, name, model, blob, views, size, step, ss):
    frames = frames_of(model, step); tex = None
    if model.get('texture'):
        t = model['texture']; tex = np.frombuffer(blob(t['blob']), np.uint8).reshape(t['height'], t['width'], 4)[..., :3].astype(np.float32) / 255
        tex = np.where(tex <= 0.04045, tex / 12.92, ((tex + 0.055) / 1.055) ** 2.4)
    # one box for every frame, so the card keeps its size and feet stay on the ground line
    lo = np.full(3, 1e9); hi = np.full(3, -1e9)
    for f in frames:
        p = posed(model, blob, f)[0]; lo = np.minimum(lo, p.min(0)); hi = np.maximum(hi, p.max(0))
    radius = float(np.max(np.linalg.norm(np.c_[np.maximum(np.abs(lo[:2]), np.abs(hi[:2]))], axis=1))) * 1.02 + 1
    height = float(hi[2]) * 1.02 + 1; half_w = radius; half_h = height / 2; res = size * ss
    W = res; H = max(8, int(round(res * half_h / half_w)))
    out_c, out_s = [], []
    for fi, f in enumerate(frames):
        p, n, uv, col, idx = posed(model, blob, f)
        mesh = mi.Mesh('m', len(p), len(idx), has_vertex_normals=True, has_vertex_texcoords=True)
        prm = mi.traverse(mesh); prm['vertex_positions'] = mi.Float(p.astype(np.float32).ravel()); prm['faces'] = mi.UInt32(idx.astype(np.uint32).ravel())
        prm['vertex_normals'] = mi.Float(n.astype(np.float32).ravel()); prm['vertex_texcoords'] = mi.Float(np.c_[uv[:, 0], 1 - uv[:, 1]].astype(np.float32).ravel())
        mesh.add_attribute('vertex_color', 3, mi.Float(col.astype(np.float32).ravel())); prm.update()
        if tex is not None: refl = {'type': 'bitmap', 'bitmap': mi.Bitmap(np.ascontiguousarray(tex, dtype=np.float32)), 'raw': True, 'filter_type': 'bilinear'}
        else: refl = {'type': 'mesh_attribute', 'name': 'vertex_color'}
        mesh.set_bsdf(mi.load_dict({'type': 'twosided', 'bsdf': {'type': 'diffuse', 'reflectance': refl}}))
        sc = mi.load_dict({'type': 'scene', 'integrator': {'type': 'aov', 'aovs': 'a:albedo,n:sh_normal,d:depth'}, 'm': mesh})
        for v in range(views):
            az = 2 * math.pi * v / views; d = np.array([math.cos(az), math.sin(az), 0.0])        # camera sits along d, looks back at the model
            eye = d * (radius * 4) + np.array([0, 0, half_h])
            sensor = mi.load_dict({'type': 'orthographic', 'to_world': mi.ScalarTransform4f().look_at(origin=eye.tolist(), target=[0, 0, half_h], up=[0, 0, 1]) @ mi.ScalarTransform4f().scale([half_w, half_w, 1]),
                                   'film': {'type': 'hdrfilm', 'width': W, 'height': H, 'rfilter': {'type': 'box'}, 'pixel_format': 'rgba'},
                                   'sampler': {'type': 'independent', 'sample_count': 1}})
            img = np.array(mi.render(sc, sensor=sensor, spp=1))
            o = img.shape[-1] - 7                                   # the AOV channels come last (after rgba when an inner integrator is present)
            alb, nn, dist = img[..., o:o + 3], img[..., o + 3:o + 6], img[..., o + 6]
            hit = (dist > 0).astype(np.float32)
            # down-sample: coverage = share of hit samples; colour, direction and depth averaged over hit samples
            Hh, Wh = H // ss * ss, W // ss * ss; hit, alb, nn, dist = hit[:Hh, :Wh], alb[:Hh, :Wh], nn[:Hh, :Wh], dist[:Hh, :Wh]
            H2, W2 = Hh // ss, Wh // ss
            cov = hit.reshape(H2, ss, W2, ss).sum((1, 3)); k = np.maximum(cov, 1e-6)[..., None]
            a = (alb * hit[..., None]).reshape(H2, ss, W2, ss, 3).sum((1, 3)) / k
            m = (nn * hit[..., None]).reshape(H2, ss, W2, ss, 3).sum((1, 3)); m /= np.maximum(np.linalg.norm(m, axis=-1, keepdims=True), 1e-6)
            dd = (dist * hit).reshape(H2, ss, W2, ss).sum((1, 3)) / k[..., 0]
            depth = np.clip((dd - (radius * 4 - radius)) / (2 * radius), 0, 1)               # 0 at the near side of the model's circle
            srgb = np.where(a <= 0.0031308, a * 12.92, 1.055 * np.power(np.clip(a, 1e-9, None), 1 / 2.4) - 0.055)
            c = np.zeros((H2, W2, 4), np.uint8); c[..., :3] = np.clip(srgb * 255 + 0.5, 0, 255); c[..., 3] = np.clip(cov / (ss * ss) * 255 + 0.5, 0, 255)
            s = np.zeros((H2, W2, 4), np.uint8); s[..., :3] = np.clip((m * 0.5 + 0.5) * 255 + 0.5, 0, 255); s[..., 3] = np.clip(depth * 255 + 0.5, 0, 255)
            out_c.append(c); out_s.append(s)
        print(name, 'frame', f, 'done', fi + 1, '/', len(frames), flush=True)
    return frames, radius, height, out_c, out_s


def main():
    import mitsuba as mi
    mi.set_variant('llvm_ad_rgb')
    h, blob = read_actors(ACTORS); blobs = bytearray(); models = {}
    def put(b):
        c = zlib.compressobj(6, zlib.DEFLATED, -15); z = c.compress(bytes(b)) + c.flush(); o = len(blobs); blobs.extend(z); return [o, len(z), len(b)]
    only = sys.argv[3].split(',') if len(sys.argv) > 3 else list(PLAN)
    for name in only:
        views, size, step, ss = PLAN[name]; m = h['models'][name]
        frames, radius, height, cs, ss_ = bake_model(mi, name, m, blob, views, size, step, ss)
        hgt, wid = cs[0].shape[:2]
        clips = []
        for c in m['clips'] or [{'first': 0, 'frames': 1, 'fps': 30.0}]:
            mine = [i for i, f in enumerate(frames) if c['first'] <= f < c['first'] + c['frames']]
            clips.append({'first': mine[0] if mine else 0, 'frames': len(mine), 'fps': c['fps'] * len(mine) / c['frames']})
        models[name] = {'views': views, 'frames': len(frames), 'width': wid, 'height': hgt, 'radius': radius, 'cardHeight': height, 'clips': clips,
                        'colour': put(np.stack(cs).tobytes()), 'shape': put(np.stack(ss_).tobytes())}
        print(name, 'slices', len(cs), 'pixels', wid, 'x', hgt, flush=True)
    header = json.dumps({'format': 'PGS1', 'models': models}).encode()
    OUT.write_bytes(b'PGS1' + struct.pack('<I', len(header)) + header + bytes(blobs)); print('wrote', OUT, OUT.stat().st_size)


if __name__ == '__main__':
    main()
