# SALTLINE bake part: runs inside bake.py's namespace (scn, S, SEC, ASSETS, OUT, HERO, img, scan_nodes, mix, mark, Vector, math ...).
# Owner: road, markings, wet road, guardrails, roadside. Edit only this file for this part.
def road_material():
    # rain-soaked asphalt: darker, near-mirror in the puddles, gravel on the shoulders, painted lines
    mat = bpy.data.materials.new('road'); mat.use_nodes = True; nt = mat.node_tree; N = nt.nodes; L = nt.links
    bsdf = N['Principled BSDF']
    uv = N.new('ShaderNodeTexCoord').outputs['UV']; xyz = N.new('ShaderNodeSeparateXYZ'); L.new(uv, xyz.inputs[0])
    a = scan_nodes(nt, 'asphalt_02', uv, 0.25); g = scan_nodes(nt, 'gravel_road', uv, 0.4)
    au = N.new('ShaderNodeMath'); au.operation = 'ABSOLUTE'; L.new(xyz.outputs['X'], au.inputs[0])
    sh = N.new('ShaderNodeMapRange'); sh.inputs[1].default_value = 4.0; sh.inputs[2].default_value = 4.15; L.new(au.outputs[0], sh.inputs[0])
    # lines: edge lines at 3.55-3.72 m, dashed centre line
    e1 = N.new('ShaderNodeMath'); e1.operation = 'COMPARE'; e1.inputs[1].default_value = 3.635; e1.inputs[2].default_value = 0.085; L.new(au.outputs[0], e1.inputs[0])
    c1 = N.new('ShaderNodeMath'); c1.operation = 'COMPARE'; c1.inputs[1].default_value = 0.0; c1.inputs[2].default_value = 0.075; L.new(au.outputs[0], c1.inputs[0])
    dash = N.new('ShaderNodeMath'); dash.operation = 'PINGPONG'; dash.inputs[1].default_value = 6.0; L.new(xyz.outputs['Y'], dash.inputs[0])
    dg = N.new('ShaderNodeMath'); dg.operation = 'LESS_THAN'; dg.inputs[1].default_value = 1.5; L.new(dash.outputs[0], dg.inputs[0])
    cm = N.new('ShaderNodeMath'); cm.operation = 'MULTIPLY'; L.new(c1.outputs[0], cm.inputs[0]); L.new(dg.outputs[0], cm.inputs[1])
    line = N.new('ShaderNodeMath'); line.operation = 'MAXIMUM'; L.new(e1.outputs[0], line.inputs[0]); L.new(cm.outputs[0], line.inputs[1])
    wet = N.new('ShaderNodeMix'); wet.data_type = 'RGBA'; wet.blend_type = 'MULTIPLY'; wet.inputs[0].default_value = 1.0
    if DAY and os.environ.get('CLEAN', '1') != '0':          # (the scan's own long cracks come round every few metres: their dark is lifted to near the asphalt's own grey)
        try:
            import numpy as _npr
            _im = img(os.path.join(ASSETS, 'tex', 'asphalt_02_diff.jpg'), True); _pa = _npr.empty(len(_im.pixels), _npr.float32); _im.pixels.foreach_get(_pa); _me = (_pa.reshape(-1, 4)[::7, :3] ** 2.2).mean(0) * 0.86
            _li = N.new('ShaderNodeMix'); _li.data_type = 'RGBA'; _li.blend_type = 'LIGHTEN'; _li.inputs[0].default_value = 1.0; L.new(a['diff'], _li.inputs[6]); _li.inputs[7].default_value = (float(_me[0]), float(_me[1]), float(_me[2]), 1); a['diff'] = _li.outputs[2]; print('ROAD cracks lifted to', _me, flush=True)
        except Exception:
            import traceback; traceback.print_exc()
    L.new(a['diff'], wet.inputs[6]); wet.inputs[7].default_value = (0.72, 0.72, 0.72, 1) if DAY else (0.42, 0.42, 0.42, 1)      # daylight: dry asphalt at the scan's own grey
    paint = N.new('ShaderNodeRGB'); paint.outputs[0].default_value = (0.75, 0.75, 0.72, 1)
    gd = N.new('ShaderNodeHueSaturation'); gd.inputs['Saturation'].default_value = 0.45 if DAY else 0.3; gd.inputs['Value'].default_value = 0.8 if DAY else 0.42; L.new(g['diff'], gd.inputs['Color'])   # grey roadside gravel, not orange
    gcol = gd.outputs['Color']
    if DAY:
        # the shoulder in the game's picture (2 cm a texel) came out as one smooth pink-beige band: its stones are smaller than a
        # texel. What survives: patches of darker damp grit and paler dust a stride wide, and a scatter of larger stones.
        gg_ = N.new('ShaderNodeNewGeometry')
        sv1 = N.new('ShaderNodeTexNoise'); sv1.inputs['Scale'].default_value = 1.6; sv1.inputs['Detail'].default_value = 4; L.new(gg_.outputs['Position'], sv1.inputs['Vector'])
        sv2 = N.new('ShaderNodeTexNoise'); sv2.inputs['Scale'].default_value = 14.0; sv2.inputs['Detail'].default_value = 2; L.new(gg_.outputs['Position'], sv2.inputs['Vector'])
        sm1 = N.new('ShaderNodeMapRange'); sm1.inputs[1].default_value = 0.3; sm1.inputs[2].default_value = 0.7; sm1.inputs[3].default_value = 0.7; sm1.inputs[4].default_value = 1.12; L.new(sv1.outputs['Fac'], sm1.inputs[0])
        sm2 = N.new('ShaderNodeMapRange'); sm2.inputs[1].default_value = 0.35; sm2.inputs[2].default_value = 0.68; sm2.inputs[3].default_value = 0.72; sm2.inputs[4].default_value = 1.2; L.new(sv2.outputs['Fac'], sm2.inputs[0])
        smm = N.new('ShaderNodeMath'); smm.operation = 'MULTIPLY'; L.new(sm1.outputs[0], smm.inputs[0]); L.new(sm2.outputs[0], smm.inputs[1])
        gds = N.new('ShaderNodeHueSaturation'); gds.inputs['Saturation'].default_value = 0.7; L.new(gd.outputs['Color'], gds.inputs['Color'])
        svm = N.new('ShaderNodeVectorMath'); svm.operation = 'SCALE'; L.new(gds.outputs['Color'], svm.inputs[0]); L.new(smm.outputs[0], svm.inputs['Scale']); gcol = svm.outputs[0]
    # ---- a road that has been driven on and mended (all of it colour, so it reaches the game in the baked texture; 2 cm a pixel)
    def mth(op, a=None, b=None, c=None):                       # a maths node: numbers are set, sockets are linked
        n = N.new('ShaderNodeMath'); n.operation = op
        for k_, v_ in enumerate((a, b, c)):
            if v_ is None: continue
            if isinstance(v_, (int, float)): n.inputs[k_].default_value = float(v_)
            else: L.new(v_, n.inputs[k_])
        return n.outputs[0]
    def rgb(r, g_, b):
        n = N.new('ShaderNodeRGB'); n.outputs[0].default_value = (r, g_, b, 1); return n.outputs[0]
    def noise(scale, detail=2.0, vec=None):
        n = N.new('ShaderNodeTexNoise'); n.inputs['Scale'].default_value = scale; n.inputs['Detail'].default_value = detail
        L.new(vec if vec is not None else uv, n.inputs['Vector']); return n
    def ramp(v, lo, hi):
        n = N.new('ShaderNodeMapRange'); n.inputs[1].default_value = lo; n.inputs[2].default_value = hi; L.new(v, n.inputs[0]); return n.outputs[0]
    across = au.outputs[0]; along = xyz.outputs['Y']; col = wet.outputs[2]
    # laid in lengths: each a shade of its own, a sealed joint between them
    yd = mth('DIVIDE', along, 31.7); wn = N.new('ShaderNodeTexWhiteNoise'); wn.noise_dimensions = '1D'; L.new(mth('FLOOR', yd), wn.inputs['W'])
    col = mix(nt, mth('MULTIPLY', wn.outputs['Value'], 0.16), col, rgb(0.012, 0.012, 0.013))
    # where the wheels run (1.0 and 2.6 m from the middle, both lanes) the stone is polished darker, in uneven stretches
    def band(at): return mth('SUBTRACT', 1.0, mth('DIVIDE', mth('ABSOLUTE', mth('SUBTRACT', across, at)), 0.34))
    tracks = mth('MAXIMUM', mth('MAXIMUM', band(1.0), band(2.6)), 0.0)
    worn = mth('MULTIPLY', mth('MULTIPLY', tracks, ramp(noise(0.07).outputs['Fac'], 0.3, 0.7)), 0.2)
    col = mix(nt, worn, col, rgb(0.012, 0.012, 0.013))
    # between the wheel tracks a paler strip (dust, oil), faint
    strip = mth('MULTIPLY', mth('MAXIMUM', mth('SUBTRACT', 1.0, mth('DIVIDE', mth('ABSOLUTE', mth('SUBTRACT', across, 1.8)), 0.3)), 0.0), 0.07)
    col = mix(nt, strip, col, rgb(0.2, 0.19, 0.17))
    # earth washed in from the verge along both edges
    edge = mth('MULTIPLY', mth('MULTIPLY', ramp(across, 3.1, 4.0), ramp(noise(0.8, 4.0).outputs['Fac'], 0.4, 0.68)), 0.0 if DAY and os.environ.get('CLEAN', '1') != '0' else 0.5)
    col = mix(nt, edge, col, rgb(0.085, 0.07, 0.052))
    # sealed cracks: black lines that wander over the lanes, in some stretches and not in others
    wv = N.new('ShaderNodeVectorMath'); wv.operation = 'SCALE'; wv.inputs[3].default_value = 1.4; L.new(noise(0.45, 3.0).outputs['Color'], wv.inputs[0])
    wa = N.new('ShaderNodeVectorMath'); wa.operation = 'ADD'; L.new(uv, wa.inputs[0]); L.new(wv.outputs[0], wa.inputs[1])
    vor = N.new('ShaderNodeTexVoronoi'); vor.feature = 'DISTANCE_TO_EDGE'; vor.inputs['Scale'].default_value = 0.17; L.new(wa.outputs[0], vor.inputs['Vector'])
    crack = mth('MULTIPLY', mth('LESS_THAN', vor.outputs['Distance'], 0.0027), mth('GREATER_THAN', noise(0.09).outputs['Fac'], 2.0 if DAY and os.environ.get('CLEAN', '1') != '0' else 0.53))
    joint = mth('LESS_THAN', mth('FRACT', yd), 0.0011)
    col = mix(nt, mth('MAXIMUM', crack, joint), col, rgb(0.01, 0.01, 0.011))
    # mended squares: here and there a piece of the lane was cut out and laid again, darker and newer, its edges sealed
    pu = mth('DIVIDE', mth('ADD', xyz.outputs['X'], 5.3), 1.77); pv = mth('DIVIDE', along, 3.4)
    cell = N.new('ShaderNodeCombineXYZ'); L.new(mth('FLOOR', pu), cell.inputs[0]); L.new(mth('FLOOR', pv), cell.inputs[1])
    pw = N.new('ShaderNodeTexWhiteNoise'); pw.noise_dimensions = '2D'; L.new(cell.outputs[0], pw.inputs['Vector'])
    patch = mth('MULTIPLY', mth('GREATER_THAN', pw.outputs['Value'], 2.0 if DAY and os.environ.get('CLEAN', '1') != '0' else 0.955), mth('LESS_THAN', across, 3.5))
    fu = mth('FRACT', pu); fv = mth('FRACT', pv)
    rim = mth('MAXIMUM', mth('MAXIMUM', mth('LESS_THAN', fu, 0.022), mth('GREATER_THAN', fu, 0.978)), mth('MAXIMUM', mth('LESS_THAN', fv, 0.012), mth('GREATER_THAN', fv, 0.988)))
    col = mix(nt, mth('MULTIPLY', patch, 0.32), col, rgb(0.01, 0.01, 0.011))
    col = mix(nt, mth('MULTIPLY', patch, rim), col, rgb(0.008, 0.008, 0.009))
    # oil and rubber dropped along the middle of each lane: soft dark stains, a few every hundred metres
    stain = mth('MULTIPLY', mth('MULTIPLY', ramp(noise(0.55, 3.0).outputs['Fac'], 0.66, 0.74), mth('MAXIMUM', mth('SUBTRACT', 1.0, mth('DIVIDE', mth('ABSOLUTE', mth('SUBTRACT', across, 1.8)), 0.55)), 0.0)), 0.5)
    col = mix(nt, stain, col, rgb(0.012, 0.011, 0.01))
    # ---- 23 December, frames only: thirty years of traffic, sun and sea wind (ROAD_WEAR=0 switches it off)
    WEAR = DAY and (not AREA_RUN or globals().get('AREA_LOOK')) and os.environ.get('ROAD_WEAR', '1') != '0'
    # CLEAN (Andrew, 23 December: the dirt is too much): a road in good repair. No sand, dust, oil, trench or patches; the lines whole; the
    # shoulder the road's own grey. CLEAN=0 gives the worn one back.
    CLEAN = WEAR and os.environ.get('CLEAN', '1') != '0'
    if WEAR:
        def gain(c_, k_):                                       # a colour times a number
            n = N.new('ShaderNodeVectorMath'); n.operation = 'SCALE'; L.new(c_, n.inputs[0]); L.new(k_, n.inputs['Scale']); return n.outputs[0]
        def lerp(v, lo, hi, a_, b_):
            n = N.new('ShaderNodeMapRange'); n.inputs[1].default_value = lo; n.inputs[2].default_value = hi; n.inputs[3].default_value = a_; n.inputs[4].default_value = b_; L.new(v, n.inputs[0]); return n.outputs[0]
        def drawn(kx, ky, off=0.0):                             # the road's own metres, stretched along or across it
            n = N.new('ShaderNodeCombineXYZ'); L.new(mth('MULTIPLY', xyz.outputs['X'], kx), n.inputs[0]); L.new(mth('ADD', mth('MULTIPLY', along, ky), off), n.inputs[1]); return n.outputs[0]
        # bleached by the sun in some places, dark with binder in others; whole lengths resurfaced at different times
        col = gain(col, lerp(noise(1.0, 3.0, drawn(0.16, 0.05)).outputs['Fac'], 0.34, 0.66, *((0.82, 1.06) if CLEAN else (0.6, 1.35))))
        yl = mth('DIVIDE', mth('ADD', along, 17.0), 74.0); wl = N.new('ShaderNodeTexWhiteNoise'); wl.noise_dimensions = '1D'; L.new(mth('FLOOR', yl), wl.inputs['W'])
        col = gain(col, lerp(wl.outputs['Value'], 0.0, 1.0, *((0.92, 1.0) if CLEAN else (0.68, 1.1))))
        col = mix(nt, mth('MULTIPLY', ramp(noise(1.0, 4.0, drawn(0.4, 0.13, 40.0)).outputs['Fac'], 0.45, 0.72), 0.0 if CLEAN else 0.3), col, rgb(0.17, 0.145, 0.11))      # dust worked into the stone, a little warm
        # the wheel tracks proper: rubbed dark, ragged at the side, fading in and out
        tr_ = mth('MULTIPLY', mth('MULTIPLY', tracks, lerp(noise(1.0, 4.0, drawn(1.6, 0.06, 90.0)).outputs['Fac'], 0.3, 0.62, 0.35, 1.0)), 0.3 if CLEAN else 0.75)
        col = mix(nt, tr_, col, rgb(0.018, 0.018, 0.019))
        # rubber laid down by hard braking: pairs of thin dark strokes, some lengths of the road only
        sk = mth('MULTIPLY', mth('GREATER_THAN', noise(1.0, 1.0, drawn(5.5, 0.035, 300.0)).outputs['Fac'], 0.66), ramp(noise(9.0, 3.0).outputs['Fac'], 0.3, 0.6))
        col = mix(nt, mth('MULTIPLY', mth('MULTIPLY', sk, mth('LESS_THAN', across, 3.3)), 0.0 if CLEAN else 0.6), col, rgb(0.01, 0.01, 0.011))
        # a trench for a pipe, cut along the hill-side lane and filled again; it wanders off every so often
        off_ = mth('ADD', xyz.outputs['X'], mth('MULTIPLY', mth('SUBTRACT', noise(0.05, 1.0).outputs['Fac'], 0.5), 0.5))
        tw = mth('ABSOLUTE', mth('ADD', off_, 1.85)); on_ = mth('GREATER_THAN', noise(1.0, 0.0, drawn(0.0, 0.011, 7.0)).outputs['Fac'], 0.5)
        tren = mth('MULTIPLY', mth('LESS_THAN', tw, 0.36), on_); tedge = mth('MULTIPLY', mth('LESS_THAN', mth('ABSOLUTE', mth('SUBTRACT', tw, 0.36)), 0.022), on_)
        col = mix(nt, mth('MULTIPLY', tren, 0.0 if CLEAN else 0.42), col, rgb(0.022, 0.022, 0.024)); col = mix(nt, mth('MULTIPLY', tedge, 0.0 if CLEAN else 0.9), col, rgb(0.008, 0.008, 0.009))
        # drips: oil from the middle of the cars, small round spots, denser in some stretches
        dv = N.new('ShaderNodeTexVoronoi'); dv.inputs['Scale'].default_value = 2.6; L.new(uv, dv.inputs['Vector'])
        dsz = N.new('ShaderNodeSeparateXYZ'); L.new(dv.outputs['Color'], dsz.inputs[0])
        lane = mth('MAXIMUM', mth('SUBTRACT', 1.0, mth('DIVIDE', mth('ABSOLUTE', mth('SUBTRACT', across, 1.8)), 0.6)), 0.0)
        drip = mth('MULTIPLY', mth('LESS_THAN', dv.outputs['Distance'], mth('MULTIPLY', mth('POWER', dsz.outputs['X'], 3.0), 0.24)), mth('GREATER_THAN', lane, 0.12))
        col = mix(nt, mth('MULTIPLY', drip, 0.0 if CLEAN else 0.62), col, rgb(0.012, 0.011, 0.01))
    # leaves blown against the edges: small brown and yellow shapes lying on the wet road, thick at the kerb line, none in the lanes
    lv = N.new('ShaderNodeTexVoronoi'); lv.inputs['Scale'].default_value = 9.0; L.new(uv, lv.inputs['Vector'])
    leaf = mth('MULTIPLY', mth('MULTIPLY', mth('LESS_THAN', lv.outputs['Distance'], 0.3), ramp(across, 2.9, 3.9)), mth('GREATER_THAN', noise(1.3, 2.0).outputs['Fac'], 0.5))
    lc = N.new('ShaderNodeMix'); lc.data_type = 'RGBA'; L.new(lv.outputs['Color'], lc.inputs[0]); lc.inputs[6].default_value = (0.16, 0.09, 0.03, 1); lc.inputs[7].default_value = (0.3, 0.22, 0.05, 1)
    if not DAY: col = mix(nt, leaf, col, lc.outputs[2])          # (in daylight these read as yellow dots painted on the shoulder, not as leaves)
    # the paint is worn: thin where traffic crosses it, chipped everywhere
    wear = mth('MULTIPLY', ramp(noise(2.2, 6.0).outputs['Fac'], 0.3, 0.62), mth('GREATER_THAN', noise(55.0, 2.0).outputs['Fac'], 0.36))
    painted = mth('MULTIPLY', line.outputs[0], mth('ADD', mth('MULTIPLY', wear, 0.62), 0.3))
    sand = None
    if WEAR:
        # paint: scrubbed to nothing in places, flaked off with the stone's surface, grey with rubber where wheels cross it
        flake = mth('GREATER_THAN', noise(17.0, 5.0).outputs['Fac'], 0.43); gone = lerp(noise(1.0, 3.0, drawn(0.5, 0.11, 21.0)).outputs['Fac'], 0.36, 0.6, 0.25, 1.0)
        painted = mth('MULTIPLY', line.outputs[0], lerp(noise(40.0, 3.0).outputs['Fac'], 0.3, 0.7, 0.88, 1.0)) if CLEAN else mth('MULTIPLY', painted, mth('MULTIPLY', mth('ADD', mth('MULTIPLY', flake, 0.75), 0.25), gone))
        paint.outputs[0].default_value = (0.66, 0.65, 0.6, 1)
        # sand blown in off the verge: tongues that reach over the edge line, thin at the tip, swept clear where wheels run
        reach = lerp(noise(1.0, 5.0, drawn(0.5, 0.2, 55.0)).outputs['Fac'], 0.47, 0.68, 4.35, 2.2)
        sand = mth('MULTIPLY', ramp(mth('SUBTRACT', across, reach), 0.0, 0.55), lerp(noise(6.0, 6.0).outputs['Fac'], 0.36, 0.6, 0.15, 1.0))
        sand = None if CLEAN else mth('MULTIPLY', mth('MINIMUM', sand, 1.0), 0.85)
    col = mix(nt, painted, col, paint.outputs[0])
    if sand is not None: col = mix(nt, sand, col, rgb(0.36, 0.29, 0.2))
    if CLEAN:
        gh_ = N.new('ShaderNodeHueSaturation'); gh_.inputs['Saturation'].default_value = 0.1; gh_.inputs['Value'].default_value = 0.62; L.new(gcol, gh_.inputs['Color']); half_ = N.new('ShaderNodeValue'); half_.outputs[0].default_value = 0.45; gcol = mix(nt, half_.outputs[0], gh_.outputs['Color'], col)
    col = mix(nt, sh.outputs[0], col, gcol)
    if sand is not None: col = mix(nt, mth('MULTIPLY', mth('MULTIPLY', sand, sh.outputs[0]), 0.55), col, rgb(0.33, 0.27, 0.185))      # and over the shoulder, so the two run into each other
    # puddles from large-scale noise: near-zero roughness, flat normal
    pn = N.new('ShaderNodeTexNoise'); pn.inputs['Scale'].default_value = 0.35; pn.inputs['Detail'].default_value = 6
    L.new(uv, pn.inputs['Vector'])
    pud = N.new('ShaderNodeMapRange'); pud.inputs[1].default_value = 0.44; pud.inputs[2].default_value = 0.5; L.new(pn.outputs['Fac'], pud.inputs[0])
    rr = N.new('ShaderNodeMath'); rr.operation = 'MULTIPLY'; rr.inputs[1].default_value = 0.28; L.new(a['rough'], rr.inputs[0])
    damp = None
    if DAY:
        # A road drying in the sun after rain: most of it dry and matt, the scan's own roughness; water left only in the low places
        # (a few shallow puddles, mostly along the edges and in the wheel tracks), each ringed by a darker damp margin.
        low = mth('ADD', pn.outputs['Fac'], mth('ADD', mth('MULTIPLY', ramp(across, 2.2, 3.9), 0.06), mth('MULTIPLY', tracks, 0.03)))
        pud.inputs[1].default_value = 0.66; pud.inputs[2].default_value = 0.69; L.new(low, pud.inputs[0])
        damp = ramp(low, 0.56, 0.66)
        if WEAR: pud.inputs[1].default_value = 5.0 if CLEAN else 0.735; pud.inputs[2].default_value = 5.1 if CLEAN else 0.745; damp = mth('MULTIPLY', ramp(low, 0.69, 0.74), 0.0 if CLEAN else 0.8)      # (wide half-wet margins mirrored the clouds as white smears down the lanes)
        if not AREA_RUN: col = mix(nt, mth('MULTIPLY', damp, 0.5), col, rgb(0.012, 0.012, 0.013))      # (the phone lays its own damp patches: none baked into the road's colour)
        rr.inputs[1].default_value = 0.95
        rr = type('o', (), {'outputs': [mix(nt, damp, rr.outputs[0], mth('MULTIPLY', a['rough'], 0.4), 'FLOAT')]})()
        L.new(col, bsdf.inputs['Base Color'])
    rough = mix(nt, pud.outputs[0], rr.outputs[0], N.new('ShaderNodeValue').outputs[0], 'FLOAT')
    if sand is not None: rough = mix(nt, sand, rough, mth('ADD', 0.93, 0.0), 'FLOAT')
    rough = mix(nt, sh.outputs[0], rough, g['rough'], 'FLOAT')
    flat = N.new('ShaderNodeNewGeometry').outputs['Normal']
    rip = N.new('ShaderNodeTexVoronoi'); rip.inputs['Scale'].default_value = 9.0; L.new(uv, rip.inputs['Vector'])
    rwv = N.new('ShaderNodeMath'); rwv.operation = 'SINE'; rm_ = N.new('ShaderNodeMath'); rm_.operation = 'MULTIPLY'; rm_.inputs[1].default_value = 60.0
    L.new(rip.outputs['Distance'], rm_.inputs[0]); L.new(rm_.outputs[0], rwv.inputs[0])
    rb_ = N.new('ShaderNodeBump'); rb_.inputs['Strength'].default_value = 0.06; rb_.inputs['Distance'].default_value = 0.001; L.new(rwv.outputs[0], rb_.inputs['Height'])
    nrm = mix(nt, pud.outputs[0], a['normal'], rb_.outputs['Normal'], 'VECTOR')
    L.new(col, bsdf.inputs['Base Color']); L.new(rough, bsdf.inputs['Roughness']); L.new(nrm, bsdf.inputs['Normal'])
    bsdf.inputs['Coat Weight'].default_value = 0.55; bsdf.inputs['Coat Roughness'].default_value = 0.06
    if DAY: bsdf.inputs['Coat Weight'].default_value = 0.0; L.new(mth('MULTIPLY', mth('MAXIMUM', damp, pud.outputs[0]), 0.7), bsdf.inputs['Coat Weight'])      # a film of water only where it is damp
    if WEAR:
        # Dry asphalt is all pits: at a car's low angle the stones hide each other and only a little of the sky's sheen gets out. With the
        # plain setting that sheen covered the road's own colour: every length looked the same pale grey. Damp places keep it.
        L.new(lerp(mth('MAXIMUM', damp, pud.outputs[0]), 0.0, 1.0, float(os.environ.get('ROAD_SPEC', '0.12')), 0.5), bsdf.inputs['Specular IOR Level'])
    return mat


def metal(name, rgb, rough):
    m = bpy.data.materials.new(name); m.use_nodes = True; b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*rgb, 1); b.inputs['Metallic'].default_value = 1.0; b.inputs['Roughness'].default_value = rough
    return m


road = import_obj('road'); road.data.materials.append(road_material())
rail = import_obj('rail'); rail.data.materials.append(metal('rail', (0.42, 0.44, 0.45), 0.55))
if DAY:
    # galvanised steel a few years old: the zinc has gone matt and pale, so it reads light grey from any side (as pure metal its
    # shaded face mirrored the dark road and went black)
    _rb = rail.data.materials[0].node_tree.nodes['Principled BSDF']
    _rb.inputs['Base Color'].default_value = (0.52, 0.54, 0.55, 1); _rb.inputs['Metallic'].default_value = 0.15; _rb.inputs['Roughness'].default_value = 0.7
    # weathered zinc: patches a little darker and duller, dirt run down from the top edge and thrown up from the road along the foot
    _rn = rail.data.materials[0].node_tree; _tc = _rn.nodes.new('ShaderNodeTexCoord')
    _n1 = _rn.nodes.new('ShaderNodeTexNoise'); _n1.inputs['Scale'].default_value = 1.7; _n1.inputs['Detail'].default_value = 6; _rn.links.new(_tc.outputs['Object'], _n1.inputs['Vector'])
    _mp = _rn.nodes.new('ShaderNodeMapping'); _mp.inputs['Scale'].default_value = (9.0, 9.0, 0.7); _rn.links.new(_tc.outputs['Object'], _mp.inputs['Vector'])
    _n2 = _rn.nodes.new('ShaderNodeTexNoise'); _n2.inputs['Scale'].default_value = 3.0; _n2.inputs['Detail'].default_value = 3; _rn.links.new(_mp.outputs['Vector'], _n2.inputs['Vector'])        # streaks: stretched down the beam
    _ad = _rn.nodes.new('ShaderNodeMath'); _ad.operation = 'ADD'; _rn.links.new(_n1.outputs['Fac'], _ad.inputs[0]); _rn.links.new(_n2.outputs['Fac'], _ad.inputs[1])
    _mr = _rn.nodes.new('ShaderNodeMapRange'); _mr.inputs[1].default_value = 0.75; _mr.inputs[2].default_value = 1.3; _rn.links.new(_ad.outputs[0], _mr.inputs[0])
    _cm = _rn.nodes.new('ShaderNodeMix'); _cm.data_type = 'RGBA'; _rn.links.new(_mr.outputs[0], _cm.inputs[0]); _cm.inputs[6].default_value = (0.47, 0.49, 0.5, 1); _cm.inputs[7].default_value = (0.25, 0.25, 0.24, 1) if os.environ.get('CLEAN', '1') == '0' else (0.4, 0.415, 0.42, 1)
    _rn.links.new(_cm.outputs[2], _rb.inputs['Base Color'])
    _rr = _rn.nodes.new('ShaderNodeMapRange'); _rr.inputs[3].default_value = 0.55; _rr.inputs[4].default_value = 0.85; _rn.links.new(_mr.outputs[0], _rr.inputs[0]); _rn.links.new(_rr.outputs[0], _rb.inputs['Roughness'])
    if not AREA_RUN and os.environ.get('CLEAN', '1') != '0':
        try:          # galvanised steel close by: zinc flowers a finger wide, each its own grey and its own sheen; half metal, so it carries the sky and the road along its waves
            _vz = _rn.nodes.new('ShaderNodeTexVoronoi'); _vz.inputs['Scale'].default_value = 55.0; _rn.links.new(_tc.outputs['Object'], _vz.inputs['Vector']); _sz = _rn.nodes.new('ShaderNodeSeparateColor'); _rn.links.new(_vz.outputs['Color'], _sz.inputs[0])
            _kz = _rn.nodes.new('ShaderNodeMapRange'); _kz.inputs[3].default_value = 0.86; _kz.inputs[4].default_value = 1.12; _rn.links.new(_sz.outputs[0], _kz.inputs[0]); _hz = _rn.nodes.new('ShaderNodeHueSaturation'); _rn.links.new(_cm.outputs[2], _hz.inputs['Color']); _rn.links.new(_kz.outputs[0], _hz.inputs['Value']); _rn.links.new(_hz.outputs['Color'], _rb.inputs['Base Color'])
            _cm.inputs[6].default_value = (0.40, 0.415, 0.425, 1); _cm.inputs[7].default_value = (0.30, 0.315, 0.32, 1); _rb.inputs['Metallic'].default_value = 0.5; _rr.inputs[3].default_value = 0.36; _rr.inputs[4].default_value = 0.6
            # the beam comes in lengths of four metres: at every post two of them lap, held by eight bolts, a ninth through the post
            import numpy as _npl
            _rv = _npl.empty(len(rail.data.vertices) * 3, _npl.float32); rail.data.vertices.foreach_get('co', _rv); _rv = _rv.reshape(-1, 3).astype(float) @ _npl.array(rail.matrix_world)[:3, :3].T; _rg = _rv.reshape(-1, 11, 3); _rc = _rg.mean(1); _V = []; _F = []; _nv = 0
            for x, y, z, yaw in S['posts']:
                i_ = int(((_rc[:, :2] - (x, y)) ** 2).sum(1).argmin()); j_ = i_ + 1 if i_ + 1 < len(_rc) and ((_rc[i_ + 1] - _rc[i_]) ** 2).sum() < 1.6 else i_ - 1
                if ((_rc[i_, :2] - (x, y)) ** 2).sum() > 1.5 or j_ < 0 or ((_rc[j_] - _rc[i_]) ** 2).sum() > 1.6: continue
                al = _rc[j_] - _rc[i_]; ln = _npl.linalg.norm(al); al /= ln; at_ = float((_npl.array([x, y]) - _rc[i_, :2]) @ al[:2]); face = _npl.array([al[1], -al[0], 0.0]); face /= _npl.linalg.norm(face); bulge = (_rg[i_, 2] - _rg[i_, 0]) @ face; face = face * (1 if bulge > 0 else -1)
                pr = lambda d_: _rg[i_] + (_rg[j_] - _rg[i_]) * ((at_ + d_) / ln)
                A_, B_ = pr(-0.16), pr(0.16); _V += [A_ + face * 0.004, B_ + face * 0.004, A_ - al * 0.004, B_ + al * 0.004]
                for a0, b0 in ((0, 11), (22, 0), (11, 33)): _F += [(_nv + a0 + k, _nv + b0 + k, _nv + b0 + k + 1, _nv + a0 + k + 1) for k in range(10)]
                _nv += 44
                for d_, w_ in [(sx * 0.105, k_) for sx in (-1, 1) for k_ in (1.0, 3.5, 6.5, 9.0)] + [(0.0, 5.0)]:
                    k0 = int(min(9, math.floor(w_))); c0 = pr(d_)[k0] * (1 - w_ + k0) + pr(d_)[k0 + 1] * (w_ - k0) + face * 0.004; R_ = 0.013 if w_ != 5.0 else 0.02; an = _npl.arange(6) * math.pi / 3; o_ = _npl.cos(an)[:, None] * al + _npl.sin(an)[:, None] * _npl.array([0, 0, 1.0])
                    _V += [c0 + o_ * R_, c0 + o_ * R_ + face * 0.010, c0 + o_ * R_ * 0.55 + face * 0.0135]
                    for a0 in (0, 6): _F += [(_nv + a0 + k, _nv + a0 + (k + 1) % 6, _nv + a0 + 6 + (k + 1) % 6, _nv + a0 + 6 + k) for k in range(6)]
                    _F += [(_nv + 12, _nv + 13, _nv + 14, _nv + 15), (_nv + 12, _nv + 15, _nv + 16, _nv + 17)]; _nv += 18
            _lm = bpy.data.meshes.new('rail_laps'); _lm.from_pydata(_npl.concatenate(_V).tolist(), [], _F); _lm.update(); _lm.materials.append(rail.data.materials[0]); scn.collection.objects.link(bpy.data.objects.new('rail_laps', _lm)); print('RAIL laps and bolts:', len(_F), 'faces', flush=True)
        except Exception:
            import traceback; traceback.print_exc()
for o in (road, rail):
    for p in o.data.polygons: p.use_smooth = True
post_mat = metal('post', (0.42, 0.43, 0.45), 0.5)
bpy.ops.mesh.primitive_cube_add(size=1); post = bpy.context.active_object; post.scale = (0.07, 0.05, 0.95); post.data.materials.append(post_mat)
for x, y, z, yaw in S['posts']:                              # from under the verge up to behind the beam's top edge (a post stands in the ground)
    o = post.copy(); o.location = (x, y, z + 0.345); o.rotation_euler = (0, 0, yaw); scn.collection.objects.link(o)
bpy.data.objects.remove(post)
cat = bpy.data.materials.new('cats_eye'); cat.use_nodes = True; ctn = cat.node_tree; cb_ = ctn.nodes['Principled BSDF']
cb_.inputs['Base Color'].default_value = (0.9, 0.9, 0.85, 1); cb_.inputs['Roughness'].default_value = 0.05; cb_.inputs['Emission Color'].default_value = (1.0, 0.85, 0.6, 1); cb_.inputs['Emission Strength'].default_value = 0.6
bpy.ops.mesh.primitive_cube_add(size=1); stud = bpy.context.active_object; stud.scale = (0.1, 0.06, 0.02); stud.data.materials.append(cat)
sc_ = bpy.data.collections.new('stud_proto'); sc_.objects.link(stud)
for c_ in list(stud.users_collection):
    if c_ is not sc_: c_.objects.unlink(stud)
scatter_points_later = [('studs', sc_, [(x, y, z + 0.01, yaw, 1.0) for x, y, z, yaw in S.get('studs', [])])]
mark('geometry')

# scanned models, each imported once into a hidden collection and placed as instances
