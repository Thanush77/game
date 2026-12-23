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
        n1.inputs['Scale'].default_value = 0.2; n2.inputs['Scale'].default_value = 2.2; bump.inputs['Strength'].default_value = 1.0; bump.inputs['Distance'].default_value = 0.45
        # Calm water is never one texture from shore to horizon: the wind touches it in patches. Where it does not, the surface lies
        # nearly flat and mirrors the sky cleanly (a slick); where it does, the chop breaks the mirror up. Seen from a road at a
        # glancing angle these patches are the sea's main pattern, long and lying across the view.
        try:
            sl = N.new('ShaderNodeTexNoise'); sl.inputs['Scale'].default_value = 0.011; sl.inputs['Detail'].default_value = 7; sl.inputs['Roughness'].default_value = 0.62; sl.inputs['Distortion'].default_value = 0.8          # (ragged at every size: smooth ones lay across the sea as even stripes)
            slm = N.new('ShaderNodeMapping'); slm.inputs['Scale'].default_value = (1.0, 1.7, 1.0); slm.inputs['Rotation'].default_value = (0, 0, 0.6); L.new(tc.outputs['Object'], slm.inputs['Vector']); L.new(slm.outputs['Vector'], sl.inputs['Vector'])
            slr = N.new('ShaderNodeMapRange'); slr.interpolation_type = 'SMOOTHSTEP'; slr.inputs[1].default_value = 0.34; slr.inputs[2].default_value = 0.66; slr.inputs[3].default_value = 0.34; slr.inputs[4].default_value = 1.0
            L.new(sl.outputs['Fac'], slr.inputs[0]); L.new(slr.outputs[0], bump.inputs['Strength'])
        except Exception:
            import traceback; traceback.print_exc()
        # The swell out past the surf: long low lines running along this coast (it faces west: the crests lie north to south), seen
        # from the road as bands of lighter and darker water where their faces turn the sky's mirror. Near the land the sea's own
        # sheet carries real waves that follow the shore (p57_shallows.py), so these fade out there.
        try:
            wv = N.new('ShaderNodeTexWave'); wv.wave_type = 'BANDS'; wv.bands_direction = 'X'; wv.inputs['Scale'].default_value = 0.0196; wv.inputs['Distortion'].default_value = 2.2
            wv.inputs['Detail'].default_value = 2.0; wv.inputs['Detail Scale'].default_value = 0.35; L.new(tc.outputs['Object'], wv.inputs['Vector'])
            sa_ = N.new('ShaderNodeAttribute'); sa_.attribute_name = 'sea_shallow'
            sw_ = N.new('ShaderNodeMapRange'); sw_.inputs[1].default_value = 0.15; sw_.inputs[2].default_value = 0.8; sw_.inputs[3].default_value = float(os.environ.get('SEA_BANDS', '0.16')); sw_.inputs[4].default_value = 0.0; L.new(sa_.outputs['Fac'], sw_.inputs[0])
            wh_ = N.new('ShaderNodeMath'); wh_.operation = 'MULTIPLY_ADD'; L.new(wv.outputs['Fac'], wh_.inputs[0]); L.new(sw_.outputs[0], wh_.inputs[1]); L.new(ad.outputs[0], wh_.inputs[2])
            L.new(wh_.outputs[0], bump.inputs['Height'])
        except Exception:
            import traceback; traceback.print_exc()
        # Looking along the water, the eye meets the faces of the chop that lean toward it, never their backs: they mirror the sky well
        # above the horizon (bluer, darker) and let more of the water's own colour out. A flat plane with a bump misses that and comes
        # out as pale as the horizon. So the surface leans toward the viewer by the slope of the faces one sees, less in the slicks.
        try:
            if AREA_RUN: raise StopIteration
            gi_ = N.new('ShaderNodeNewGeometry'); hz_ = N.new('ShaderNodeVectorMath'); hz_.operation = 'MULTIPLY'; hz_.inputs[1].default_value = (1, 1, 0); L.new(gi_.outputs['Incoming'], hz_.inputs[0])
            am_ = N.new('ShaderNodeMath'); am_.operation = 'MULTIPLY_ADD'; am_.inputs[1].default_value = float(os.environ.get('SEA_TILT', '0.11')); am_.inputs[2].default_value = 0.01; L.new(slr.outputs[0], am_.inputs[0])
            vs_ = N.new('ShaderNodeVectorMath'); vs_.operation = 'SCALE'; L.new(hz_.outputs[0], vs_.inputs[0]); L.new(am_.outputs[0], vs_.inputs['Scale'])
            va_ = N.new('ShaderNodeVectorMath'); va_.operation = 'ADD'; L.new(bump.outputs['Normal'], va_.inputs[0]); L.new(vs_.outputs[0], va_.inputs[1])
            vn_ = N.new('ShaderNodeVectorMath'); vn_.operation = 'NORMALIZE'; L.new(va_.outputs[0], vn_.inputs[0]); L.new(vn_.outputs[0], b.inputs['Normal'])
        except StopIteration: pass
        except Exception:
            import traceback; traceback.print_exc()
        # the water in time (sea_time in p57_shallows.py calls this): the chop runs toward the land and changes as it runs, the swell rolls in
        if not AREA_RUN:
            try:
                n1.noise_dimensions = '4D'; n2.noise_dimensions = '4D'
                def _drift(t, n1=n1, n2=n2, mpn=mpn, wv=wv):
                    n1.inputs['W'].default_value = 0.12 * t; n2.inputs['W'].default_value = 0.7 * t
                    mpn.inputs['Location'].default_value = (-0.9 * t, 0.35 * t, 0.0); wv.inputs['Phase Offset'].default_value = -6.2832 * t / 7.0
                globals()['_SEA_DRIFT'] = [_drift]
            except Exception:
                import traceback; traceback.print_exc()
        # (the shallows, the surf and the wet sand are laid by p57_shallows.py once the whole land stands: it reads this material)
        globals()['_SEA_SHALLOWS'] = True
    return m


# a ring of faces out past the farthest range (one 90 km face did not draw in the far preview: only the sky photo's blank lower half showed)
import bmesh as _bm
_b = _bm.new(); _n = 96; _rs = [0.0, 60.0, 200.0, 600.0, 1500.0, 4000.0, 9000.0, 20000.0, 45000.0]; _cx, _cy = S.get('far', S['cam'])['pos'][0], S.get('far', S['cam'])['pos'][1]
_ring = [[_b.verts.new((_cx + math.cos(k * 2 * math.pi / _n) * r_, _cy + math.sin(k * 2 * math.pi / _n) * r_, 0.0)) for k in range(_n)] for r_ in _rs[1:]]
_c = _b.verts.new((_cx, _cy, 0.0))
for k in range(_n): _b.faces.new((_c, _ring[0][k], _ring[0][(k + 1) % _n]))
for j in range(len(_ring) - 1):
    for k in range(_n): _b.faces.new((_ring[j][k], _ring[j + 1][k], _ring[j + 1][(k + 1) % _n], _ring[j][(k + 1) % _n]))
_m = bpy.data.meshes.new('Plane'); _b.to_mesh(_m); _b.free()
sea = bpy.data.objects.new('Plane', _m); scn.collection.objects.link(sea); sea.data.materials.append(water())


