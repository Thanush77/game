# SALTLINE bake part: runs inside bake.py's namespace (scn, S, SEC, ASSETS, OUT, HERO, img, scan_nodes, mix, mark, Vector, math ...).
# Owner: colour science and post-processing. Edit only this file for this part.
# ---------------------------------------------------------------- colour grade (applies to the preview only; the lightmaps stay linear)
scn.use_nodes = True; ct = scn.node_tree; ct.nodes.clear()
bpy.context.view_layer.use_pass_z = True
rl = ct.nodes.new('CompositorNodeRLayers'); gl = ct.nodes.new('CompositorNodeGlare'); gl.glare_type = 'FOG_GLOW'; gl.threshold = 1.0; gl.size = 8; gl.mix = -0.55
cb = ct.nodes.new('CompositorNodeColorBalance'); cb.correction_method = 'OFFSET_POWER_SLOPE'
cb.slope = (1.03, 1.0, 0.97); cb.power = (1.04, 1.05, 1.08); cb.offset = (0.0, -0.003, 0.002)
hs = ct.nodes.new('CompositorNodeHueSat'); hs.inputs['Saturation'].default_value = 1.05
co_ = ct.nodes.new('CompositorNodeComposite')
hz = ct.nodes.new('CompositorNodeMixRGB'); hz.blend_type = 'MIX'; hz.inputs[2].default_value = (0.95, 0.72, 0.58, 1)
zr = ct.nodes.new('CompositorNodeMapRange'); zr.inputs['From Min'].default_value = 60; zr.inputs['From Max'].default_value = 1400; zr.inputs['To Min'].default_value = 0; zr.inputs['To Max'].default_value = 0.22; zr.use_clamp = True
ct.links.new(rl.outputs['Depth'], zr.inputs['Value'])
lt = ct.nodes.new('CompositorNodeMath'); lt.operation = 'LESS_THAN'; lt.inputs[1].default_value = 1800.0; ct.links.new(rl.outputs['Depth'], lt.inputs[0])
mm = ct.nodes.new('CompositorNodeMath'); mm.operation = 'MULTIPLY'; ct.links.new(zr.outputs[0], mm.inputs[0]); ct.links.new(lt.outputs[0], mm.inputs[1]); ct.links.new(mm.outputs[0], hz.inputs[0])
ct.links.new(rl.outputs['Image'], hz.inputs[1]); ct.links.new(hz.outputs[0], gl.inputs['Image']); ct.links.new(gl.outputs['Image'], cb.inputs['Image']); ct.links.new(cb.outputs['Image'], hs.inputs['Image']); ct.links.new(hs.outputs['Image'], co_.inputs['Image'])
mark('grade')

# Daylight: what a camera records at mid-day. No warm cast, the distance takes the sky's own pale blue, a plain film curve.
if DAY:
    cb.slope = (1.0, 1.0, 1.0); cb.power = (1.0, 1.0, 1.0); cb.offset = (0.0, 0.0, 0.0); hs.inputs['Saturation'].default_value = 1.0
    hz.inputs[2].default_value = (0.74, 0.82, 0.93, 1); zr.inputs['To Max'].default_value = 0.05; zr.inputs['From Min'].default_value = 250
    gl.mix = -0.8
    scn.view_settings.view_transform = 'AgX'; scn.view_settings.look = os.environ.get('LOOK_CURVE', 'AgX - Medium High Contrast')
    scn.view_settings.exposure = float(os.environ.get('LOOK_EV', '-1.1' if AREA_RUN else '-0.1'))
    # (with the slab of air in the scene (p55) every sample already has its own haze: the flat veil laid on afterwards from the
    #  depth picture would count the same air twice, and its edges are not smoothed)
    if globals().get('AIR_ON'): zr.inputs['To Max'].default_value = 0.0
    # LOOK_CONTRAST (a word without spaces, so one frame of a round can differ): base = 'AgX - Base Contrast', mh = the usual
    _lc = {'base': 'AgX - Base Contrast', 'mh': 'AgX - Medium High Contrast', 'h': 'AgX - High Contrast', 'ml': 'AgX - Medium Low Contrast'}.get(os.environ.get('LOOK_CONTRAST', ''))
    if _lc:
        try: scn.view_settings.look = _lc
        except Exception:
            import traceback; traceback.print_exc()
    if not AREA_RUN: hs.inputs['Saturation'].default_value = float(os.environ.get('LOOK_SAT', '1.0'))
    if not AREA_RUN:
        # (the usual since look 73; the old picture: LOOK_VIEW=agx LOOK_EV=-1.1 LOOK_OPEN=1)
        # LOOK_VIEW=neutral: the plain product-photograph curve (whites reach white, colours keep their strength); LOOK_OPEN < 1 opens the
        # shade and holds the sky back about middle grey, as a phone's camera does by itself
        if os.environ.get('LOOK_VIEW', 'neutral') == 'neutral':
            try: scn.view_settings.look = 'None'; scn.view_settings.view_transform = 'Khronos PBR Neutral'
            except Exception:
                import traceback; traceback.print_exc()
        _op = float(os.environ.get('LOOK_OPEN', '0.72'))
        if _op != 1.0: _sl = 0.18 ** (1 / _op - 1); cb.power = (_op,) * 3; cb.slope = (_sl,) * 3
    print('AIR grade:', scn.view_settings.view_transform, scn.view_settings.look, 'exposure', scn.view_settings.exposure, flush=True)
