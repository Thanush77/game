# SALTLINE bake part: runs inside bake.py's namespace (scn, S, SEC, ASSETS, OUT, HERO, img, scan_nodes, mix, mark, Vector, math ...).
# Owner: ocean. Edit only this file for this part.
def water():
    m = bpy.data.materials.new('sea'); m.use_nodes = True; nt = m.node_tree; N = nt.nodes; L = nt.links; b = N['Principled BSDF']
    b.inputs['Base Color'].default_value = (0.01, 0.03, 0.04, 1); b.inputs['Roughness'].default_value = 0.05; b.inputs['IOR'].default_value = 1.33
    w = N.new('ShaderNodeTexWave'); w.inputs['Scale'].default_value = 0.6; w.inputs['Distortion'].default_value = 6; w.inputs['Detail'].default_value = 8
    bump = N.new('ShaderNodeBump'); bump.inputs['Strength'].default_value = 0.08; L.new(w.outputs['Fac'], bump.inputs['Height']); L.new(bump.outputs['Normal'], b.inputs['Normal'])
    return m


bpy.ops.mesh.primitive_plane_add(size=20000, location=(0, 0, 0.0)); sea = bpy.context.active_object; sea.data.materials.append(water())

