"""Load an open glTF scene (Khronos Sponza) into engine units and a Mitsuba 3 scene.
Engine frame: z up, right-handed, 1 unit = 1 inch (glTF metres x 39.37); glTF (X, Y, Z) -> engine (X, -Z, Y)."""
import numpy as np
from pathlib import Path

UNITS_PER_METRE = 39.37


def load(gltf, skip_masked=True):
    """Returns a list of parts: (vertices [n,3] engine units, faces [m,3], uv [n,2] or None, texture path or None, masked)."""
    import trimesh
    sc = trimesh.load(str(gltf), force='scene', process=False)
    parts = []
    for name, (T, gname) in [(n, sc.graph[n]) for n in sc.graph.nodes_geometry]:
        g = sc.geometry[gname]; v = trimesh.transform_points(g.vertices, T)
        v = np.stack([v[:, 0], -v[:, 2], v[:, 1]], 1) * UNITS_PER_METRE
        mat = getattr(g.visual, 'material', None); uv = getattr(g.visual, 'uv', None)
        masked = getattr(mat, 'alphaMode', None) == 'MASK'
        if masked and skip_masked: continue
        img = getattr(mat, 'baseColorTexture', None)
        parts.append({'name': gname, 'v': np.asarray(v, np.float32), 'f': np.asarray(g.faces, np.int32),
                      'uv': None if uv is None else np.asarray(uv, np.float32), 'image': img,
                      'factor': np.array(getattr(mat, 'baseColorFactor', None) if getattr(mat, 'baseColorFactor', None) is not None else [255, 255, 255, 255]) / 255.0})
    return parts


def mitsuba_scene(parts, sun_dir=(0.25, 0.15, -1.0), sun_power=12.0, sky=0.9, max_depth=6, spp=32, width=256, aov_depth=True):
    import mitsuba as mi
    mi.set_variant('llvm_ad_rgb')
    d = {'type': 'scene'}
    for i, p in enumerate(parts):
        mesh = mi.Mesh(f'm{i}', vertex_count=len(p['v']), face_count=len(p['f']), has_vertex_normals=False, has_vertex_texcoords=p['uv'] is not None)
        params = mi.traverse(mesh)
        params['vertex_positions'] = mi.Float(p['v'].ravel()); params['faces'] = mi.UInt(p['f'].ravel().astype(np.uint32))
        if p['uv'] is not None:
            uv = p['uv'].copy(); uv[:, 1] = 1 - uv[:, 1]                 # glTF v runs down the image; Mitsuba's runs up
            params['vertex_texcoords'] = mi.Float(uv.ravel())
        params.update()
        if p['image'] is not None and p['uv'] is not None:
            arr = np.asarray(p['image'].convert('RGB'), np.float32) / 255.0
            tex = {'type': 'bitmap', 'bitmap': mi.Bitmap(arr), 'raw': False}
        else:
            tex = {'type': 'rgb', 'value': [0.6, 0.6, 0.6]}
        mesh.set_bsdf(mi.load_dict({'type': 'twosided', 'bsdf': {'type': 'diffuse', 'reflectance': tex}}))
        d[f'm{i}'] = mesh
    s = np.array(sun_dir, float); s /= np.linalg.norm(s)
    d['sun'] = {'type': 'directional', 'direction': s.tolist(), 'irradiance': {'type': 'rgb', 'value': [sun_power, sun_power * 0.95, sun_power * 0.85]}}
    d['sky'] = {'type': 'constant', 'radiance': {'type': 'rgb', 'value': [sky * 0.55, sky * 0.7, sky]}}
    inner = {'type': 'path', 'max_depth': max_depth}
    d['integrator'] = {'type': 'aov', 'aovs': 'dd.y:depth', 'integrator': inner} if aov_depth else inner
    return mi.load_dict(d), {'spp': spp, 'width': width}
