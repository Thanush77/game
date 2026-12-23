# SALTLINE bake part: runs inside bake.py's namespace (scn, S, SEC, ASSETS, OUT, HERO, img, scan_nodes, mix, mark, Vector, math ...).
# Owner: sky, clouds, sun. Edit only this file for this part.
# ---------------------------------------------------------------- sky and sun
world = bpy.data.worlds.new('sky'); scn.world = world; world.use_nodes = True; wn = world.node_tree; N = wn.nodes; L = wn.links
env = N.new('ShaderNodeTexEnvironment'); env.image = bpy.data.images.load(os.path.join(ASSETS, 'sky.hdr'))
# find the sun in the photo and turn the photo so its sun sits where the game's sun is
import numpy as _np
W, H = env.image.size; _a = _np.empty(W * H * 4, _np.float32); env.image.pixels.foreach_get(_a); _a = _a.reshape(H, W, 4)
_l = _a[..., 0] + _a[..., 1] + _a[..., 2]
# the sun is low in this picture (a sunset sky) and may stand behind a cloud: the brightest small patch within a few degrees
# of the horizon is where it is; higher up, a sunlit cloud top can be brighter than a hidden sun (row 0 is the bottom)
# A daylight sky (the game's sun set above 20 degrees): the sun is far brighter than anything else in the photograph, wherever it
# stands; the game's sun then takes the photograph's own height, so shadows fall the way the sky says they should.
DAY = S['sun']['elev'] > 20
if DAY: _l[: H // 2] = 0
else: _r0 = int((0.5 + 0.5 / 180.0) * H); _r1 = int((0.5 + 13.0 / 180.0) * H); _l[:_r0] = 0; _l[_r1:] = 0
_k = max(1, W // 2048); _s = _l[: H // _k * _k, : W // _k * _k].reshape(H // _k, _k, W // _k, _k).sum((1, 3))
bv, bu = _np.unravel_index(int(_np.argmax(_s)), _s.shape); bu = int(bu * _k + _k // 2); bv = int(bv * _k + _k // 2); best = float(_s.max())
print('SKY sun found at column', bu, 'of', W, 'elevation', round((bv / H - 0.5) * 180, 2), 'deg', flush=True)
del _a, _l, _s
if DAY: S['sun']['elev'] = max(22.0, min(70.0, (bv / H - 0.5) * 180))
el, az = math.radians(S['sun']['elev']), math.radians(S['sun']['azim'])
sun_dir = Vector((math.sin(az) * math.cos(el), math.cos(az) * math.cos(el), math.sin(el)))
u = (bu + 0.5) / W
photo_ang = (u - 0.5) * 2 * math.pi                        # Blender equirect: u = atan2(d.y, -d.x)/2pi + 0.5
want_ang = math.atan2(sun_dir.y, -sun_dir.x)
mp = N.new('ShaderNodeMapping'); tc = N.new('ShaderNodeTexCoord'); L.new(tc.outputs['Generated'], mp.inputs['Vector'])
# Cycles reads this picture at u = 0.5 - atan2(y, x) / 2pi, and the Mapping node turns the look-up direction forward by its angle:
# the sun's own direction must land on the photo's sun. (Until 22 December this was (photo_ang - want_ang), which put the photo's
# sun elsewhere; nobody saw it while a painted disc and a lamp stood in for the sun.)
mp.inputs['Rotation'].default_value = (0, 0, (0.5 - u) * 2 * math.pi - math.atan2(sun_dir.y, sun_dir.x))
L.new(mp.outputs['Vector'], env.inputs['Vector'])
bg = N['Background']
clampN = N.new('ShaderNodeMix'); clampN.data_type = 'RGBA'; clampN.blend_type = 'DARKEN'; clampN.inputs[0].default_value = 1.0
L.new(env.outputs['Color'], clampN.inputs[6]); clampN.inputs[7].default_value = (3.0, 3.0, 3.0, 1)
# sunset tint: warm toward the sun and along the horizon, cooler and deeper overhead (what the eye sees at a coastal sunset)
gv = N.new('ShaderNodeTexCoord').outputs['Generated']; nv = N.new('ShaderNodeVectorMath'); nv.operation = 'NORMALIZE'; L.new(gv, nv.inputs[0])
dt = N.new('ShaderNodeVectorMath'); dt.operation = 'DOT_PRODUCT'; L.new(nv.outputs[0], dt.inputs[0]); dt.inputs[1].default_value = tuple(sun_dir)
sx = N.new('ShaderNodeSeparateXYZ'); L.new(nv.outputs[0], sx.inputs[0])
toward = N.new('ShaderNodeMapRange'); toward.inputs[1].default_value = 0.35; toward.inputs[2].default_value = 1.0; L.new(dt.outputs['Value'], toward.inputs[0])
low = N.new('ShaderNodeMapRange'); low.inputs[1].default_value = 0.45; low.inputs[2].default_value = 0.0; L.new(sx.outputs['Z'], low.inputs[0])
fac = N.new('ShaderNodeMath'); fac.operation = 'MAXIMUM'; L.new(toward.outputs[0], fac.inputs[0])
lw = N.new('ShaderNodeMath'); lw.operation = 'MULTIPLY'; lw.inputs[1].default_value = 0.45; L.new(low.outputs[0], lw.inputs[0]); L.new(lw.outputs[0], fac.inputs[1])
warm = N.new('ShaderNodeMix'); warm.data_type = 'RGBA'; warm.blend_type = 'MULTIPLY'; L.new(fac.outputs[0], warm.inputs[0])
L.new(clampN.outputs[2], warm.inputs[6]); warm.inputs[7].default_value = (1.0, 1.0, 1.0, 1) if DAY else (1.3, 0.92, 0.68, 1)      # daylight: the photograph's own colours, untinted
cool = N.new('ShaderNodeMix'); cool.data_type = 'RGBA'; cool.blend_type = 'MULTIPLY'; cool.inputs[0].default_value = 1.0
L.new(warm.outputs[2], cool.inputs[6]); cool.inputs[7].default_value = (1.0, 1.0, 1.0, 1) if DAY else (0.84, 0.9, 1.06, 1)
L.new(cool.outputs[2], bg.inputs['Color']); bg.inputs['Strength'].default_value = 1.0 if DAY else 1.3
# The sky as the camera records it (frames only; SKY_SEEN, 1 = as before). The sun lamp is about twice as strong against this sky
# photograph as the real sun is against a real sky: lit by it, grey asphalt came out as bright as the cumulus (measured 23 December:
# road 125, cloud tops 166 of 255), where a camera exposed for sunlit ground records white cloud two to three stops above mid grey.
# The light on the scene is left exactly as it is: only what the camera sees of the sky, directly or mirrored (the sea, the car's
# paint, a wet road), is brought up to where it stands in a photograph.
SKY_SEEN = 1.0
try:
    if DAY and not AREA_RUN: SKY_SEEN = max(0.25, float(os.environ.get('SKY_SEEN', '1.0') or 1.0))
    if SKY_SEEN != 1.0:
        _lp = N.new('ShaderNodeLightPath'); _mxs = N.new('ShaderNodeMath'); _mxs.operation = 'MAXIMUM'; L.new(_lp.outputs['Is Camera Ray'], _mxs.inputs[0]); L.new(_lp.outputs['Is Glossy Ray'], _mxs.inputs[1])
        _sk = N.new('ShaderNodeMath'); _sk.operation = 'MULTIPLY_ADD'; _sk.inputs[1].default_value = SKY_SEEN - 1.0; _sk.inputs[2].default_value = 1.0; L.new(_mxs.outputs[0], _sk.inputs[0])
        L.new(_sk.outputs[0], bg.inputs['Strength'])
    print('AIR sky seen by the camera at', SKY_SEEN, 'times the photograph', flush=True)
except Exception:
    import traceback; traceback.print_exc()
# the sun itself: a disc 0.6 degrees across, far away, very bright, so it glows like the real thing
bpy.ops.mesh.primitive_uv_sphere_add(radius=22.0, segments=64, ring_count=32, location=tuple(Vector(S.get('far', S['cam'])['pos']) + sun_dir * 2500.0)); sd_ = bpy.context.active_object
sm = bpy.data.materials.new('sun_disc'); sm.use_nodes = True; snt = sm.node_tree; snt.nodes.clear()
em = snt.nodes.new('ShaderNodeEmission'); em.inputs['Color'].default_value = (1.0, 0.66, 0.36, 1); em.inputs['Strength'].default_value = 12.0
so_ = snt.nodes.new('ShaderNodeOutputMaterial'); snt.links.new(em.outputs[0], so_.inputs['Surface']); sd_.data.materials.append(sm)
sd_.visible_shadow = False; sd_.visible_diffuse = False; sd_.visible_glossy = True
sd_.hide_render = True          # this sky's own sun, half behind its clouds and throwing rays, is the sun: no second disc over it

# ---------------------------------------------------------------- sunset cloud deck: broken cumulus 1.6 km up, lit orange-gold toward the sun,
# grey-violet away from it, the way low sun lights the underside of clouds over the sea
bpy.ops.mesh.primitive_plane_add(size=60000, location=(S.get('far', S['cam'])['pos'][0], S.get('far', S['cam'])['pos'][1], 1600.0)); cl = bpy.context.active_object
cm = bpy.data.materials.new('clouds'); cm.use_nodes = True; cnt = cm.node_tree; CN = cnt.nodes; CL = cnt.links; CN.clear()
tc = CN.new('ShaderNodeTexCoord'); n1 = CN.new('ShaderNodeTexNoise'); n1.inputs['Scale'].default_value = 0.00035; n1.inputs['Detail'].default_value = 12; n1.inputs['Roughness'].default_value = 0.62
CL.new(tc.outputs['Object'], n1.inputs['Vector'])
n2 = CN.new('ShaderNodeTexNoise'); n2.inputs['Scale'].default_value = 0.0011; n2.inputs['Detail'].default_value = 8; CL.new(tc.outputs['Object'], n2.inputs['Vector'])
mixn = CN.new('ShaderNodeMath'); mixn.operation = 'MULTIPLY_ADD'; mixn.inputs[1].default_value = 0.6; CL.new(n2.outputs['Fac'], mixn.inputs[0]); CL.new(n1.outputs['Fac'], mixn.inputs[2])
cov = CN.new('ShaderNodeMapRange'); cov.inputs[1].default_value = 0.78; cov.inputs[2].default_value = 0.98; CL.new(mixn.outputs[0], cov.inputs[0])
dens = CN.new('ShaderNodeMapRange'); dens.inputs[1].default_value = 0.78; dens.inputs[2].default_value = 1.15; CL.new(mixn.outputs[0], dens.inputs[0])
gm = CN.new('ShaderNodeNewGeometry'); inc = CN.new('ShaderNodeVectorMath'); inc.operation = 'SCALE'; inc.inputs['Scale'].default_value = -1.0; CL.new(gm.outputs['Incoming'], inc.inputs[0])
dts = CN.new('ShaderNodeVectorMath'); dts.operation = 'DOT_PRODUCT'; CL.new(inc.outputs[0], dts.inputs[0]); dts.inputs[1].default_value = tuple(sun_dir)
tow = CN.new('ShaderNodeMapRange'); tow.inputs[1].default_value = 0.2; tow.inputs[2].default_value = 1.0; CL.new(dts.outputs['Value'], tow.inputs[0])
pw = CN.new('ShaderNodeMath'); pw.operation = 'POWER'; pw.inputs[1].default_value = 2.2; CL.new(tow.outputs[0], pw.inputs[0])
lit = CN.new('ShaderNodeMix'); lit.data_type = 'RGBA'; CL.new(pw.outputs[0], lit.inputs[0]); lit.inputs[6].default_value = (0.16, 0.12, 0.17, 1); lit.inputs[7].default_value = (2.6, 1.05, 0.38, 1)
edge = CN.new('ShaderNodeMix'); edge.data_type = 'RGBA'; CL.new(dens.outputs[0], edge.inputs[0]); CL.new(lit.outputs[2], edge.inputs[6])
dk = CN.new('ShaderNodeMix'); dk.data_type = 'RGBA'; dk.blend_type = 'MULTIPLY'; dk.inputs[0].default_value = 1.0; CL.new(lit.outputs[2], dk.inputs[6]); dk.inputs[7].default_value = (0.45, 0.4, 0.46, 1)
CL.new(dk.outputs[2], edge.inputs[7])
emc = CN.new('ShaderNodeEmission'); emc.inputs['Strength'].default_value = 1.0; CL.new(edge.outputs[2], emc.inputs['Color'])
trn = CN.new('ShaderNodeBsdfTransparent'); msh = CN.new('ShaderNodeMixShader'); CL.new(cov.outputs[0], msh.inputs[0]); CL.new(trn.outputs[0], msh.inputs[1]); CL.new(emc.outputs[0], msh.inputs[2])
oo = CN.new('ShaderNodeOutputMaterial'); CL.new(msh.outputs[0], oo.inputs['Surface']); cl.data.materials.append(cm)
cl.visible_shadow = False; cl.visible_diffuse = False
cl.hide_render = True           # the sky is a photograph with its own cumulus: no painted cloud layer in front of it

