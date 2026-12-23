# SALTLINE bake part: runs inside bake.py's namespace (scn, S, SEC, ASSETS, OUT, HERO, img, scan_nodes, mix, mark, Vector, math ...).
# Owner: terrain and ground. Edit only this file for this part.
# (23 December, 14:00: the plants worker's growth, beach, palm kinds and thinned rocks are on for every path-traced frame, measured at
#  14.1 GB of the runner's 16 at the highest; NAME=0 in a look file turns one off. The playable level is built without them.)
if not AREA_RUN:
    for _k in ('GROWTH', 'BEACH', 'PALM_KINDS', 'NEW_PLANTS', 'ROADD', 'THIN_ROCKS'): os.environ.setdefault(_k, '1')
# (23 December, 17:00: AREA_LOOK=1 gives the playable level the frames' own ground colours too. They are baked into the ground's
#  pictures, so the phone draws them for nothing.)
AREA_LOOK = AREA_RUN and os.environ.get('AREA_LOOK', '0') == '1'
if AREA_LOOK:
    for _k in ('BEACH', 'ROADD'): os.environ.setdefault(_k, '1')
def terrain_material():
    mat = bpy.data.materials.new('terrain'); mat.use_nodes = True; nt = mat.node_tree; N = nt.nodes; L = nt.links
    bsdf = N['Principled BSDF']
    geo = N.new('ShaderNodeNewGeometry'); xyz = N.new('ShaderNodeSeparateXYZ'); L.new(geo.outputs['Position'], xyz.inputs[0])
    pos = geo.outputs['Position']
    grass = scan_nodes(nt, 'aerial_grass_rock' if os.path.exists(os.path.join(ASSETS, 'tex', 'aerial_grass_rock_diff.jpg')) else 'coast_sand_rocks_02', pos, 0.2)
    gt = N.new('ShaderNodeMix'); gt.data_type = 'RGBA'; gt.blend_type = 'MULTIPLY'; gt.inputs[0].default_value = 1.0; L.new(grass['diff'], gt.inputs[6]); gt.inputs[7].default_value = (0.36, 0.7, 0.2, 1); grass['diff'] = gt.outputs[2]
    forest = scan_nodes(nt, 'forest_ground_04', pos, 0.3)
    if DAY:
        # The hill above the road in plain daylight: this scan is orange leaf litter, and a whole slope of it reads as a desert
        # dune behind a jungle. Brown earth with the green of ground cover in it, darker, so the trees stand on shade.
        fd_ = N.new('ShaderNodeHueSaturation'); fd_.inputs['Saturation'].default_value = 0.4; fd_.inputs['Value'].default_value = (0.55 if AREA_RUN else 0.8); L.new(forest['diff'], fd_.inputs['Color'])
        fg_ = N.new('ShaderNodeMix'); fg_.data_type = 'RGBA'; fg_.blend_type = 'MULTIPLY'; fg_.inputs[0].default_value = 1.0; L.new(fd_.outputs['Color'], fg_.inputs[6]); fg_.inputs[7].default_value = (0.78, 0.95, 0.6, 1); forest['diff'] = fg_.outputs[2]
    sand = scan_nodes(nt, 'damp_beach_sand', pos, 0.3)
    rock = scan_nodes(nt, 'coast_land_rocks_01', pos, 0.12)
    noise = N.new('ShaderNodeTexNoise'); noise.inputs['Scale'].default_value = 0.02; L.new(pos, noise.inputs['Vector'])
    # height bands: wet sand at the waterline, grass and scrub above, forest floor on the hill
    sandF = N.new('ShaderNodeMapRange'); sandF.inputs[1].default_value = (3.1 if DAY else 6.0); sandF.inputs[2].default_value = (2.3 if DAY else 3.0); L.new(xyz.outputs['Z'], sandF.inputs[0])
    hillF = N.new('ShaderNodeMapRange'); hillF.inputs[1].default_value = 30.0; hillF.inputs[2].default_value = 55.0; L.new(xyz.outputs['Z'], hillF.inputs[0])
    slope = N.new('ShaderNodeSeparateXYZ'); L.new(geo.outputs['Normal'], slope.inputs[0])
    rockF = N.new('ShaderNodeMapRange'); rockF.inputs[1].default_value = 0.8; rockF.inputs[2].default_value = 0.6; L.new(slope.outputs['Z'], rockF.inputs[0])
    c = mix(nt, noise.outputs['Fac'], grass['diff'], forest['diff']); c = mix(nt, hillF.outputs[0], c, mix(nt, noise.outputs['Fac'], forest['diff'], grass['diff']))
    c = mix(nt, rockF.outputs[0], c, rock['diff'])
    r = None
    if DAY:
        # The ground beside the road, seen from a car's height: soil, leaf litter and stones at their real size (the wide scans
        # above repeat every five metres and read as a blur this close). 'road_d' is each corner's distance from the road.
        at = N.new('ShaderNodeAttribute'); at.attribute_name = 'road_d'
        nearF = N.new('ShaderNodeMapRange'); nearF.inputs[1].default_value = 16.0; nearF.inputs[2].default_value = 7.0; L.new(at.outputs['Fac'], nearF.inputs[0])
        soil = scan_nodes(nt, 'forest_ground_04', pos, 0.55); grav = scan_nodes(nt, 'gravel_road', pos, 0.7)
        gn = N.new('ShaderNodeTexNoise'); gn.inputs['Scale'].default_value = 0.35; gn.inputs['Detail'].default_value = 5; L.new(pos, gn.inputs['Vector'])
        gF = N.new('ShaderNodeMapRange'); gF.inputs[1].default_value = 0.52; gF.inputs[2].default_value = 0.62; gF.inputs[4].default_value = 0.2 if DAY and os.environ.get('CLEAN', '1') != '0' else 1.0; L.new(gn.outputs['Fac'], gF.inputs[0])
        edgeF = N.new('ShaderNodeMapRange'); edgeF.inputs[1].default_value = (5.95 if os.environ.get('ROADD', '0') != '0' else 7.0); edgeF.inputs[2].default_value = (5.3 if os.environ.get('ROADD', '0') != '0' else 5.2); L.new(at.outputs['Fac'], edgeF.inputs[0])       # gravel thrown off the shoulder, thick at the rail
        gm = N.new('ShaderNodeMath'); gm.operation = 'MAXIMUM'; L.new(gF.outputs[0], gm.inputs[0]); L.new(edgeF.outputs[0], gm.inputs[1])
        sd_ = N.new('ShaderNodeHueSaturation'); sd_.inputs['Saturation'].default_value = 0.42; sd_.inputs['Value'].default_value = (0.4 if os.environ.get('BEACH', '0') != '0' else 0.5); L.new(soil['diff'], sd_.inputs['Color']); soil['diff'] = sd_.outputs['Color']      # damp dark earth under plants, not orange clay
        gd_ = N.new('ShaderNodeHueSaturation'); gd_.inputs['Saturation'].default_value = 0.55; gd_.inputs['Value'].default_value = (0.3 if os.environ.get('BEACH', '0') != '0' else 0.72); L.new(grav['diff'], gd_.inputs['Color']); grav['diff'] = gd_.outputs['Color']      # roadside gravel: grey-brown stone, not orange
        # (23 December: behind the rail lay a pale grey sheet of gravel. A verge is dark earth with low green on it: moss, seedlings,
        #  creeping grass, in patches; the grit thrown off the shoulder is a dark band a stride wide at the rail's foot)
        gv1 = N.new('ShaderNodeTexNoise'); gv1.inputs['Scale'].default_value = 1.4; gv1.inputs['Detail'].default_value = 5; L.new(pos, gv1.inputs['Vector'])
        gvF = N.new('ShaderNodeMapRange'); gvF.inputs[1].default_value = 0.42; gvF.inputs[2].default_value = 0.66; gvF.inputs[3].default_value = 0.0; gvF.inputs[4].default_value = (0.8 if os.environ.get('BEACH', '0') != '0' else 0.0); L.new(gv1.outputs['Fac'], gvF.inputs[0])
        gvc = N.new('ShaderNodeRGB'); gvc.outputs[0].default_value = (0.034, 0.066, 0.015, 1); 
        # (flat green over it read as felt: the green comes as a tint of the scan's own grains, with creeping leaves a finger wide in two greens and dry straw between)
        gm2_ = N.new('ShaderNodeMix'); gm2_.data_type = 'RGBA'; gm2_.blend_type = 'MULTIPLY'; gm2_.inputs[0].default_value = 1.0; L.new(soil['diff'], gm2_.inputs[6]); gm2_.inputs[7].default_value = (0.72, 1.25, 0.42, 1)
        gvo_ = N.new('ShaderNodeTexVoronoi'); gvo_.inputs['Scale'].default_value = 26.0; L.new(pos, gvo_.inputs['Vector']); gsp_ = N.new('ShaderNodeSeparateColor'); L.new(gvo_.outputs['Color'], gsp_.inputs[0])
        gra_ = N.new('ShaderNodeValToRGB'); gra_.color_ramp.interpolation = 'CONSTANT'; e_ = gra_.color_ramp.elements; e_[0].color = (0.030, 0.060, 0.012, 1); e_[1].position = 0.45; e_[1].color = (0.055, 0.095, 0.022, 1); q_ = e_.new(0.75); q_.color = (0.13, 0.105, 0.05, 1); q_ = e_.new(0.9); q_.color = (0.05, 0.036, 0.02, 1); L.new(gsp_.outputs[0], gra_.inputs['Fac'])
        gle_ = N.new('ShaderNodeMapRange'); gle_.inputs[1].default_value = 0.012; gle_.inputs[2].default_value = 0.02; gle_.inputs[3].default_value = 0.8; gle_.inputs[4].default_value = 0.0; L.new(gvo_.outputs['Distance'], gle_.inputs[0])
        soil['diff'] = mix(nt, gvF.outputs[0], soil['diff'], mix(nt, gle_.outputs[0], gm2_.outputs[2], gra_.outputs['Color']))
        ncol = mix(nt, gm.outputs[0], soil['diff'], grav['diff']); nnor = mix(nt, gm.outputs[0], soil['normal'], grav['normal'], 'VECTOR'); nrou = mix(nt, gm.outputs[0], soil['rough'], grav['rough'], 'FLOAT')
        # (the game's picture of the ground holds 3 cm a texel: stones and litter average out to one flat colour there. Patches a
        #  hand to a stride wide survive it: damp and dry earth, drifts of litter, so the ground is not one colour from rail to hill)
        pv1 = N.new('ShaderNodeTexNoise'); pv1.inputs['Scale'].default_value = 0.9; pv1.inputs['Detail'].default_value = 4; L.new(pos, pv1.inputs['Vector'])
        pv2 = N.new('ShaderNodeTexNoise'); pv2.inputs['Scale'].default_value = 6.0; pv2.inputs['Detail'].default_value = 3; L.new(pos, pv2.inputs['Vector'])
        pm1 = N.new('ShaderNodeMapRange'); pm1.inputs[1].default_value = 0.3; pm1.inputs[2].default_value = 0.7; pm1.inputs[3].default_value = 0.62; pm1.inputs[4].default_value = 1.18; L.new(pv1.outputs['Fac'], pm1.inputs[0])
        pm2 = N.new('ShaderNodeMapRange'); pm2.inputs[1].default_value = 0.3; pm2.inputs[2].default_value = 0.7; pm2.inputs[3].default_value = 0.8; pm2.inputs[4].default_value = 1.15; L.new(pv2.outputs['Fac'], pm2.inputs[0])
        pmm = N.new('ShaderNodeMath'); pmm.operation = 'MULTIPLY'; L.new(pm1.outputs[0], pmm.inputs[0]); L.new(pm2.outputs[0], pmm.inputs[1])
        pvm = N.new('ShaderNodeVectorMath'); pvm.operation = 'SCALE'; L.new(ncol, pvm.inputs[0]); L.new(pmm.outputs[0], pvm.inputs['Scale']); ncol = pvm.outputs[0]
        # (dry earth and grit are matt: with the scans' own smoothness the ground behind the rail mirrored the sky at a glancing
        #  angle and lay there as a white sheet)
        rmx = N.new('ShaderNodeMath'); rmx.operation = 'MAXIMUM'; rmx.inputs[1].default_value = 0.88; L.new(nrou, rmx.inputs[0]); nrou = rmx.outputs[0]
        c = mix(nt, nearF.outputs[0], c, ncol); near_n = (nearF.outputs[0], nnor, nrou)
    sand_r = sand['rough']; sand_n = sand['normal']
    if DAY and os.environ.get('BEACH', '0') != '0':
        try:
            # A beach is not one colour (23 December): paler and greyer drifts of dry sand, patches of pebbles and shell grit, a dark
            # line of weed and debris where the last high water left it and an older, bleached one above; ripples the wind has drawn.
            def _mr(src, a_, b_, c_=0.0, d_=1.0):
                n_ = N.new('ShaderNodeMapRange'); n_.inputs[1].default_value = a_; n_.inputs[2].default_value = b_; n_.inputs[3].default_value = c_; n_.inputs[4].default_value = d_; L.new(src, n_.inputs[0]); return n_.outputs[0]
            def _nz(scale, detail):
                n_ = N.new('ShaderNodeTexNoise'); n_.inputs['Scale'].default_value = scale; n_.inputs['Detail'].default_value = detail; L.new(pos, n_.inputs['Vector']); return n_.outputs['Fac']
            def _ma(op, a_, b_=None):
                n_ = N.new('ShaderNodeMath'); n_.operation = op
                for i_, v_ in enumerate((a_, b_)):
                    if v_ is None: continue
                    if isinstance(v_, (int, float)): n_.inputs[i_].default_value = v_
                    else: L.new(v_, n_.inputs[i_])
                return n_.outputs[0]
            sv_ = N.new('ShaderNodeVectorMath'); sv_.operation = 'SCALE'; L.new(sand['diff'], sv_.inputs[0]); L.new(_mr(_nz(0.13, 4), 0.32, 0.68, 0.74, 1.12), sv_.inputs['Scale']); scol = sv_.outputs[0]
            peb = scan_nodes(nt, 'coast_sand_rocks_02', pos, 0.6); pd_ = N.new('ShaderNodeHueSaturation'); pd_.inputs['Saturation'].default_value = 0.7; pd_.inputs['Value'].default_value = 0.6; L.new(peb['diff'], pd_.inputs['Color'])
            pebF = _mr(_nz(0.42, 6), 0.6, 0.67)
            scol = mix(nt, pebF, scol, pd_.outputs['Color']); sand_n = mix(nt, pebF, sand_n, peb['normal'], 'VECTOR')
            zw = _ma('ADD', xyz.outputs['Z'], _mr(_nz(0.22, 3), 0.0, 1.0, -0.09, 0.09))
            clump = _mr(_nz(3.2, 4), 0.4, 0.58)
            w1 = _ma('MULTIPLY', _mr(_ma('ABSOLUTE', _ma('SUBTRACT', zw, 0.66)), 0.05, 0.012), clump)
            w2 = _ma('MULTIPLY', _mr(_ma('ABSOLUTE', _ma('SUBTRACT', zw, 1.15)), 0.045, 0.012), _ma('MULTIPLY', clump, 0.55))
            wc1 = N.new('ShaderNodeRGB'); wc1.outputs[0].default_value = (0.028, 0.026, 0.014, 1); wc2 = N.new('ShaderNodeRGB'); wc2.outputs[0].default_value = (0.1, 0.085, 0.055, 1)
            scol = mix(nt, w2, scol, wc2.outputs[0]); scol = mix(nt, w1, scol, wc1.outputs[0])
            # dry sand is matt (the scan is of damp sand: with its own smoothness the whole beach mirrored the sky at a glancing angle)
            dryF = _mr(xyz.outputs['Z'], 0.3, 0.75)
            sand_r = mix(nt, dryF, sand_r, _ma('MAXIMUM', sand_r, 0.84), 'FLOAT')
            wv = N.new('ShaderNodeTexWave'); wv.inputs['Scale'].default_value = 3.6; wv.inputs['Distortion'].default_value = 2.4; wv.inputs['Detail'].default_value = 2.0; L.new(pos, wv.inputs['Vector'])
            rb_ = N.new('ShaderNodeBump'); rb_.inputs['Strength'].default_value = 0.22; rb_.inputs['Distance'].default_value = 0.012; L.new(wv.outputs['Fac'], rb_.inputs['Height']); L.new(sand_n, rb_.inputs['Normal'])
            sand_n = mix(nt, dryF, sand_n, rb_.outputs['Normal'], 'VECTOR')
            sand = dict(sand); sand['diff'] = scol
            print('GROUND beach: drifts, pebbles, wrack lines, ripples', flush=True)
        except Exception:
            import traceback; traceback.print_exc()
    bank_rn = None; flat_n = None
    if DAY and os.environ.get('BEACH', '0') != '0':
        try:
            # The bank between the verge and the beach (the sea side was reshaped on 23 December: a slope of 1 in 2, fifteen metres of
            # it in every frame): where it is steep the cover is broken and the earth shows, red-brown and washed into runnels by the
            # rain, with rock coming through; the plants set out on it by the export hold the rest.
            steep = _mr(slope.outputs['Z'], 0.965, 0.9); onbank = _ma('MULTIPLY', steep, _ma('MULTIPLY', _mr(xyz.outputs['Z'], 2.2, 3.2), _mr(at.outputs['Fac'], 6.6, 8.0)))
            mud = scan_nodes(nt, 'brown_mud_02', pos, 0.45); md_ = N.new('ShaderNodeHueSaturation'); md_.inputs['Saturation'].default_value = 0.8; md_.inputs['Value'].default_value = 0.55; L.new(mud['diff'], md_.inputs['Color'])
            run = N.new('ShaderNodeTexNoise'); run.inputs['Scale'].default_value = 0.9; run.inputs['Detail'].default_value = 5; run.inputs['Distortion'].default_value = 1.2; L.new(pos, run.inputs['Vector'])
            runF = _mr(run.outputs['Fac'], 0.5, 0.62)                                   # wash-outs: darker, damper earth in wandering streaks
            ec = N.new('ShaderNodeVectorMath'); ec.operation = 'SCALE'; L.new(md_.outputs['Color'], ec.inputs[0]); L.new(_mr(runF, 0.0, 1.0, 1.0, 0.55), ec.inputs['Scale'])
            rk = scan_nodes(nt, 'coast_land_rocks_01', pos, 0.2); rkF = _mr(_nz(0.33, 5), 0.6, 0.68)
            bcol = mix(nt, rkF, ec.outputs[0], rk['diff'])
            bare = _ma('MULTIPLY', onbank, _mr(_nz(0.55, 5), 0.38, 0.56))               # bare in patches: the rest keeps its soil and green
            c = mix(nt, bare, c, bcol)
            bank_rn = (bare, mix(nt, rkF, _ma('MAXIMUM', mud['rough'], 0.8), rk['rough'], 'FLOAT'), mix(nt, rkF, mud['normal'], rk['normal'], 'VECTOR'))
            print('GROUND bank: bare earth, wash-outs, rock', flush=True)
        except Exception:
            import traceback; traceback.print_exc()
    if DAY and (not AREA_RUN or AREA_LOOK) and os.environ.get('BEACH', '0') != '0':
        try:
            # The flat ground between the rail and the bank on the sea side (23 December: in the sun it lay there like snow). People stop
            # here, walk and turn their cars: brown trodden earth with sand blown over it, green creeping in wherever nobody steps,
            # two pairs of wheel ruts along it, footprints, last year's leaves as a darker litter.
            sea_ = N.new('ShaderNodeAttribute'); sea_.attribute_name = 'sea_side'
            fl = _ma('MULTIPLY', _mr(slope.outputs['Z'], 0.9, 0.97), _ma('MULTIPLY', _mr(xyz.outputs['Z'], 2.6, 3.4), _mr(sea_.outputs['Fac'], 0.2, 0.6)))
            fl = _ma('MULTIPLY', fl, _mr(at.outputs['Fac'], 5.9, 7.2))
            def _rgb(r_, g_, b_):
                q = N.new('ShaderNodeRGB'); q.outputs[0].default_value = (r_, g_, b_, 1); return q.outputs[0]
            def _scale(col_, k_):
                q = N.new('ShaderNodeVectorMath'); q.operation = 'SCALE'; L.new(col_, q.inputs[0]); L.new(k_, q.inputs['Scale']); return q.outputs[0]
            er = scan_nodes(nt, 'brown_mud_02', pos, 0.5); eh = N.new('ShaderNodeHueSaturation'); eh.inputs['Saturation'].default_value = 0.85; eh.inputs['Value'].default_value = 0.62; L.new(er['diff'], eh.inputs['Color'])
            grit = _nz(38.0, 3)
            earth = _scale(eh.outputs['Color'], _mr(grit, 0.3, 0.7, 0.72, 1.2)); blown = _scale(_rgb(0.2, 0.138, 0.08), _mr(grit, 0.3, 0.7, 0.75, 1.15))
            tc = mix(nt, _ma('MULTIPLY', _mr(_nz(0.28, 5), 0.47, 0.62), 0.8), earth, blown)
            ruts = None                                                                       # wheel ruts: 1.5 m apart, wandering a little, worn dark and smooth
            wob = _ma('ADD', at.outputs['Fac'], _mr(_nz(0.09, 2), 0.3, 0.7, -1.3, 1.3))
            for r_ in (9.0, 10.5, 12.6, 14.1):
                b_ = _mr(_ma('ABSOLUTE', _ma('SUBTRACT', wob, r_)), 0.2, 0.08); ruts = b_ if ruts is None else _ma('MAXIMUM', ruts, b_)
            ruts = _ma('MULTIPLY', ruts, _mr(_nz(0.35, 4), 0.38, 0.55))
            tc = mix(nt, _ma('MULTIPLY', ruts, 0.6), tc, _rgb(0.06, 0.044, 0.03))
            lt_ = _ma('MULTIPLY', _mr(_nz(9.0, 6), 0.56, 0.63), _mr(_nz(0.6, 3), 0.42, 0.6)); tc = mix(nt, lt_, tc, _rgb(0.075, 0.042, 0.02))      # litter in drifts
            gp = _ma('MULTIPLY', _mr(_ma('ADD', _nz(0.42, 5), _ma('MULTIPLY', _nz(7.0, 4), 0.18)), 0.585, 0.66), _ma('SUBTRACT', 1.0, ruts))
            tc = mix(nt, _ma('MULTIPLY', gp, 0.9), tc, _scale(_rgb(0.05, 0.085, 0.022), _mr(_nz(24.0, 3), 0.3, 0.7, 0.55, 1.35)))
            fv = N.new('ShaderNodeTexVoronoi'); fv.inputs['Scale'].default_value = 1.9; L.new(pos, fv.inputs['Vector'])                    # a footprint is a dent a hand deep in nothing: two centimetres
            foot = _ma('MULTIPLY', _mr(fv.outputs['Distance'], 0.24, 0.15), _mr(_nz(0.5, 2), 0.45, 0.55))
            hb = _ma('SUBTRACT', _ma('MULTIPLY', grit, 0.35), _ma('ADD', foot, _ma('MULTIPLY', ruts, 1.6)))
            bp_ = N.new('ShaderNodeBump'); bp_.inputs['Strength'].default_value = 0.6; bp_.inputs['Distance'].default_value = 0.025; L.new(hb, bp_.inputs['Height']); L.new(er['normal'], bp_.inputs['Normal'])
            c = mix(nt, fl, c, tc); flat_n = (fl, bp_.outputs['Normal']); print('GROUND trodden flat on the sea side', flush=True)
        except Exception:
            import traceback; traceback.print_exc()
    if DAY and (not AREA_RUN or AREA_LOOK):
        # where the road runs low the ground right behind the rail lies at the beach's own height and was laid as bare pale sand.
        # Sand by height alone is wrong there: next to a road there is soil; the sand begins some strides out, in a ragged line.
        try:
            _sn = _mr(_nz(0.5, 4), 0.3, 0.7, -2.5, 2.5) if os.environ.get('BEACH', '0') != '0' else 0.0
            _ss = N.new('ShaderNodeMath'); _ss.operation = 'MULTIPLY'; L.new(sandF.outputs[0], _ss.inputs[0]); L.new(_mr(_ma('ADD', at.outputs['Fac'], _sn), 10.0, 14.5), _ss.inputs[1])
            sandF = _ss; print('GROUND sand begins 10 to 14.5 m from the road', flush=True)
        except Exception:
            import traceback; traceback.print_exc()
    c = mix(nt, sandF.outputs[0], c, sand['diff'])
    if DAY:
        # the waterline: sand dark where the sea has just been, a broken line of foam where it is now
        wetF = N.new('ShaderNodeMapRange'); wetF.inputs[1].default_value = 0.42; wetF.inputs[2].default_value = 0.12; L.new(xyz.outputs['Z'], wetF.inputs[0])
        wm_ = N.new('ShaderNodeMix'); wm_.data_type = 'RGBA'; wm_.blend_type = 'MULTIPLY'; L.new(wetF.outputs[0], wm_.inputs[0]); L.new(c, wm_.inputs[6]); wm_.inputs[7].default_value = (0.45, 0.42, 0.38, 1); c = wm_.outputs[2]
        fn = N.new('ShaderNodeTexNoise'); fn.inputs['Scale'].default_value = 1.3; fn.inputs['Detail'].default_value = 6; L.new(pos, fn.inputs['Vector'])
        # (a thin line: on a flat beach a band half a metre of height wide lay over the sand as a white sheet)
        fz = N.new('ShaderNodeMath'); fz.operation = 'MULTIPLY_ADD'; fz.inputs[1].default_value = 0.16; L.new(fn.outputs['Fac'], fz.inputs[0]); L.new(xyz.outputs['Z'], fz.inputs[2])       # z + noise * 0.16
        f1 = N.new('ShaderNodeMapRange'); f1.inputs[1].default_value = 0.075; f1.inputs[2].default_value = 0.05;      # (a sliver: the sea's own sheet carries the foam now, and this beach is nearly flat)
        fz.inputs[1].default_value = 0.035; L.new(fz.outputs[0], f1.inputs[0])
        fw = N.new('ShaderNodeRGB'); fw.outputs[0].default_value = (0.85, 0.88, 0.88, 1); c = mix(nt, f1.outputs[0], c, fw.outputs[0])
    r = mix(nt, rockF.outputs[0], grass['rough'], rock['rough'], 'FLOAT'); n = mix(nt, rockF.outputs[0], grass['normal'], rock['normal'], 'VECTOR')
    if DAY: r = mix(nt, near_n[0], r, near_n[2], 'FLOAT'); n = mix(nt, near_n[0], n, near_n[1], 'VECTOR')
    if bank_rn: r = mix(nt, bank_rn[0], r, bank_rn[1], 'FLOAT'); n = mix(nt, bank_rn[0], n, bank_rn[2], 'VECTOR')
    if flat_n: n = mix(nt, flat_n[0], n, flat_n[1], 'VECTOR')
    r = mix(nt, sandF.outputs[0], r, sand_r, 'FLOAT'); n = mix(nt, sandF.outputs[0], n, sand_n, 'VECTOR')
    if DAY and not AREA_RUN:
        # dry ground has no sheen: against the sun, at a car's low angle, the plain material's glancing reflection laid a grey-white film
        # over soil and sand alike (it was this, not the colour, that kept the verge pale). Only wet sand keeps it.
        try: _sp = N.new('ShaderNodeMapRange'); _sp.inputs[3].default_value = 0.04; _sp.inputs[4].default_value = 0.5; L.new(wetF.outputs[0], _sp.inputs[0]); L.new(_sp.outputs[0], bsdf.inputs['Specular IOR Level'])
        except Exception:
            import traceback; traceback.print_exc()
    L.new(c, bsdf.inputs['Base Color']); L.new(r, bsdf.inputs['Roughness']); L.new(n, bsdf.inputs['Normal'])
    return mat


# ---------------------------------------------------------------- geometry
def import_obj(name):
    bpy.ops.wm.obj_import(filepath=os.path.join(SEC, name + '.obj'), forward_axis='Y', up_axis='Z')
    return bpy.context.selected_objects[0]

terrain = import_obj('terrain'); terrain.data.materials.append(terrain_material())
# each corner of the ground knows how far it is from the road (the material lays soil and gravel by it)
try:
    import numpy as _np
    _v = _np.empty(len(terrain.data.vertices) * 3, _np.float32); terrain.data.vertices.foreach_get('co', _v); _v = _v.reshape(-1, 3)
    _mw = _np.array(terrain.matrix_world, _np.float32); _w = _v @ _mw[:3, :3].T + _mw[:3, 3]
    _rt = _np.array([p[:2] for p in S['route']], _np.float32); _d = _np.full(len(_w), 1e9, _np.float32); _sg = _np.zeros(len(_w), _np.float32)
    for _k in range(len(_rt) - 1):
        _a = _rt[_k]; _b = _rt[_k + 1]; _ab = _b - _a; _t = _np.clip(((_w[:, :2] - _a) @ _ab) / max(float(_ab @ _ab), 1e-6), 0, 1)
        _dk = _np.linalg.norm(_w[:, :2] - (_a + _t[:, None] * _ab), axis=1); _m = _dk < _d
        _sg[_m] = _np.sign(_ab[0] * (_w[_m, 1] - _a[1]) - _ab[1] * (_w[_m, 0] - _a[0])); _d = _np.minimum(_d, _dk)
    # (the route is the right-hand lane, 1.2 m right of the road's middle. With 1.2 added on both sides the sea side, left of travel,
    #  read 2.4 m too far: its rail stood at '8 m', outside the roadside soil, on the wide scans and the beach sand)
    _d = (_d - 1.2 * _sg) if os.environ.get('ROADD', '0') != '0' else (_d + 1.2)
    _at = terrain.data.attributes.new('road_d', 'FLOAT', 'POINT'); _at.data.foreach_set('value', _d.astype(_np.float32))
    if not AREA_RUN or AREA_LOOK:
        _ss_ = terrain.data.attributes.new('sea_side', 'FLOAT', 'POINT'); _ss_.data.foreach_set('value', (_sg > 0).astype(_np.float32))
    print('GROUND road_d', float(_d.min()), float(_d.max()), flush=True)
except Exception:
    import traceback; traceback.print_exc()
for p in terrain.data.polygons: p.use_smooth = True

