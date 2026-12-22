# SALTLINE bake part: runs inside bake.py's namespace (scn, S, SEC, ASSETS, OUT, HERO, img, scan_nodes, mix, mark, Vector, math ...).
# Owner: ocean. Edit only this file for this part.
def water():
    m = bpy.data.materials.new('sea'); m.use_nodes = True; nt = m.node_tree; N = nt.nodes; L = nt.links; b = N['Principled BSDF']
    b.inputs['Base Color'].default_value = (0.008, 0.025, 0.035, 1); b.inputs['Roughness'].default_value = 0.11; b.inputs['IOR'].default_value = 1.33
    tc = N.new('ShaderNodeTexCoord'); mpn = N.new('ShaderNodeMapping'); mpn.inputs['Scale'].default_value = (1.0, 2.6, 1.0); L.new(tc.outputs['Object'], mpn.inputs['Vector'])
    n1 = N.new('ShaderNodeTexNoise'); n1.inputs['Scale'].default_value = 0.06; n1.inputs['Detail'].default_value = 10; n1.inputs['Roughness'].default_value = 0.6; L.new(mpn.outputs['Vector'], n1.inputs['Vector'])
    n2 = N.new('ShaderNodeTexNoise'); n2.inputs['Scale'].default_value = 0.9; n2.inputs['Detail'].default_value = 6; L.new(mpn.outputs['Vector'], n2.inputs['Vector'])
    ad = N.new('ShaderNodeMath'); ad.operation = 'MULTIPLY_ADD'; ad.inputs[1].default_value = 0.35; L.new(n2.outputs['Fac'], ad.inputs[0]); L.new(n1.outputs['Fac'], ad.inputs[2])
    bump = N.new('ShaderNodeBump'); bump.inputs['Strength'].default_value = 0.22; bump.inputs['Distance'].default_value = 0.4; L.new(ad.outputs[0], bump.inputs['Height']); L.new(bump.outputs['Normal'], b.inputs['Normal'])
    if DAY:
        # mid-day tropical water: blue-green where we look down into it near the shore, the sky's blue further out (Fresnel does that),
        # a wind chop over a long low swell
        b.inputs['Base Color'].default_value = (0.01, 0.085, 0.11, 1); b.inputs['Roughness'].default_value = 0.06
        n1.inputs['Scale'].default_value = 0.11; n2.inputs['Scale'].default_value = 1.6; bump.inputs['Strength'].default_value = 0.5; bump.inputs['Distance'].default_value = 0.25
    return m


# a ring of faces out past the farthest range (one 90 km face did not draw in the far preview: only the sky photo's blank lower half showed)
import bmesh as _bm
_b = _bm.new(); _n = 96; _rs = [0.0, 60.0, 200.0, 600.0, 1500.0, 4000.0, 9000.0, 20000.0, 45000.0]; _cx, _cy = S['cam']['pos'][0], S['cam']['pos'][1]
_ring = [[_b.verts.new((_cx + math.cos(k * 2 * math.pi / _n) * r_, _cy + math.sin(k * 2 * math.pi / _n) * r_, 0.0)) for k in range(_n)] for r_ in _rs[1:]]
_c = _b.verts.new((_cx, _cy, 0.0))
for k in range(_n): _b.faces.new((_c, _ring[0][k], _ring[0][(k + 1) % _n]))
for j in range(len(_ring) - 1):
    for k in range(_n): _b.faces.new((_ring[j][k], _ring[j + 1][k], _ring[j + 1][(k + 1) % _n], _ring[j][(k + 1) % _n]))
_m = bpy.data.meshes.new('Plane'); _b.to_mesh(_m); _b.free()
sea = bpy.data.objects.new('Plane', _m); scn.collection.objects.link(sea); sea.data.materials.append(water())

