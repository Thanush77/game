# SALTLINE bake part: runs inside bake.py's namespace (scn, S, SEC, ASSETS, OUT, HERO, img, scan_nodes, mix, mark, Vector, math ...).
# Owner: colour science and post-processing. Edit only this file for this part.
# ---------------------------------------------------------------- colour grade (applies to the preview only; the lightmaps stay linear)
scn.use_nodes = True; ct = scn.node_tree; ct.nodes.clear()
bpy.context.view_layer.use_pass_mist = True; scn.world.mist_settings.start = 40; scn.world.mist_settings.depth = 2200; scn.world.mist_settings.falloff = 'QUADRATIC'
rl = ct.nodes.new('CompositorNodeRLayers'); gl = ct.nodes.new('CompositorNodeGlare'); gl.glare_type = 'FOG_GLOW'; gl.threshold = 1.0; gl.size = 8; gl.mix = -0.55
cb = ct.nodes.new('CompositorNodeColorBalance'); cb.correction_method = 'OFFSET_POWER_SLOPE'
cb.slope = (1.08, 0.99, 0.9); cb.power = (1.08, 1.12, 1.2); cb.offset = (0.0, -0.006, 0.004)
hs = ct.nodes.new('CompositorNodeHueSat'); hs.inputs['Saturation'].default_value = 1.1
co_ = ct.nodes.new('CompositorNodeComposite')
hz = ct.nodes.new('CompositorNodeMixRGB'); hz.blend_type = 'MIX'; hz.inputs[2].default_value = (1.4, 0.75, 0.48, 1)
mm = ct.nodes.new('CompositorNodeMath'); mm.operation = 'MULTIPLY'; mm.inputs[1].default_value = 0.45; ct.links.new(rl.outputs['Mist'], mm.inputs[0]); ct.links.new(mm.outputs[0], hz.inputs[0])
ct.links.new(rl.outputs['Image'], hz.inputs[1]); ct.links.new(hz.outputs[0], gl.inputs['Image']); ct.links.new(gl.outputs['Image'], cb.inputs['Image']); ct.links.new(cb.outputs['Image'], hs.inputs['Image']); ct.links.new(hs.outputs['Image'], co_.inputs['Image'])
mark('grade')
