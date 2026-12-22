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
    return m


bpy.ops.mesh.primitive_plane_add(size=90000, location=(S['cam']['pos'][0], S['cam']['pos'][1], 0.0))      # past the farthest range, so no edge of it shows; sea = bpy.context.active_object; sea.data.materials.append(water())

