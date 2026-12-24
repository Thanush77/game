# SALTLINE bake part: runs inside bake.py's namespace (scn, S, SEC, ASSETS, OUT, HERO, img, scan_nodes, mix, mark, Vector, math ...).
# Owner: vegetation, trees, rocks (instancing). Edit only this file for this part.
# (the plants worker's switches: GROWTH=0 leaves out what the 'growth' passes of the export added; BEACH, PALM_KINDS, NEW_PLANTS, ROADD
#  likewise in their own parts. Off until the frames have the memory for them; a look file turns them on with NAME=1 lines.)
_SW = lambda k_, d_='0': os.environ.get(k_, d_) != '0'
if not _SW('GROWTH'):
    S['items'] = [it for it in S['items'] if not it.get('g')]; S['plants'] = [it for it in S.get('plants', []) if not it.get('g')]
# The shade of the jungle was black (23 December, look 51: 27 of 255 on average). The path tracer lets a ray through 8 cut-out surfaces
# and then calls it stopped: a crown is dozens of cut-out leaf cards deep, so neither the sun's flecks nor the sky ever reached
# the inside. And light in a forest is light that has bounced from leaf to leaf many times. So: 96 cut-outs, and more bounces.
if not AREA_RUN and _SW('LEAF_LIGHT', '1'):
    scn.cycles.transparent_max_bounces = 96; scn.cycles.max_bounces = 12; scn.cycles.diffuse_bounces = 9; scn.cycles.glossy_bounces = 4; scn.cycles.transmission_bounces = 9
    print('PLANT light: 96 cut-outs, 9 diffuse bounces', flush=True)
print('PLANT switches', {k_: _SW(k_) for k_ in ('GROWTH', 'BEACH', 'PALM_KINDS', 'NEW_PLANTS', 'ROADD')}, len(S['items']), 'items', flush=True)
# (to find what stops a runner: with PLANT_WATCH=1 a helper writes Blender's own log and its memory straight into the job's log,
#  which otherwise shows nothing when the job is cut off)
if os.environ.get('PLANT_WATCH') == '1':
    try:
        import subprocess as _spw
        _spw.Popen(['bash', '-c', 'exec > /proc/%d/fd/1 2>&1; (tail -n +1 -f ~/bake.log | cut -c1-180) & while sleep 3; do echo "WATCH $(date +%%T) rss_kb=$(ps -o rss= -p %d) $(grep MemAvailable /proc/meminfo)"; done' % (os.getppid(), os.getpid())])
    except Exception:
        import traceback; traceback.print_exc()
lib = bpy.data.collections.new('lib')  # kept out of the scene: its models appear only through the instancers
protos = {}
if not AREA_RUN and os.environ.get('CLEAN', '1') != '0':          # no loose stones and bark along the road (the rocks of the shore stay)
    S['items'] = [it for it in S['items'] if not (it['m'] in ('rock_07', 'bark_debris_01', 'single_root', 'dry_branches_medium_01', 'tree_stump_01', 'root_cluster_01', 'root_cluster_02') or (it['m'] in ('rock_09', 'stone_01') and it['s'] < 0.6))]
for m in sorted({it['m'] for it in S['items']}):
    before = set(bpy.data.objects)
    try:
        bpy.ops.import_scene.gltf(filepath=os.path.join(ASSETS, 'models', m, m + '.gltf'))
    except Exception as e:
        print('WARNING model missing', m, e); continue
    new = [o for o in bpy.data.objects if o not in before]
    if not new: continue
    c = bpy.data.collections.new('p_' + m)
    for o in new:
        for uc in o.users_collection:
            uc.objects.unlink(o)
        c.objects.link(o)
    lib.children.link(c); protos[m] = c
# nothing big reaches over the rail: each rock face, boulder and trunk near the road is laid down corner by corner, at its own size and
# turn, against the road's middle line; what would stand nearer than 6.2 m is moved straight out by what is missing, by more than 4 m it goes
if not AREA_RUN and os.environ.get('CLEAN', '1') != '0' and S.get('route'):
    try:
        import numpy as _npc; bpy.context.view_layer.update()
        _rt = _npc.array([r_[:2] for r_ in S['route']], float); _pts = {}; _moved = _gone = 0; _keepi = []
        for it in S['items']:
            m = it['m']
            if m not in protos or not any(k_ in m for k_ in ('rock_face', 'rock_', 'boulder', 'trunk', 'coast', 'stone')): _keepi.append(it); continue
            dd = _rt - (it['x'], it['y']); i_ = int((dd ** 2).sum(1).argmin()); d_ = math.sqrt(float((dd[i_] ** 2).sum()))
            if d_ > 30: _keepi.append(it); continue
            if m not in _pts:
                ms_ = [o for o in protos[m].objects if o.type == 'MESH']; big = max(ms_, key=lambda o: o.dimensions.x * o.dimensions.y + o.dimensions.y * o.dimensions.z) if ms_ else None
                if big is None: _pts[m] = _npc.zeros((1, 2))
                else:
                    v_ = _npc.empty(len(big.data.vertices) * 3, _npc.float32); big.data.vertices.foreach_get('co', v_); v_ = v_.reshape(-1, 3)[::max(1, len(big.data.vertices) // 1500)]; mw_ = _npc.array(big.matrix_world); v_ = v_ @ mw_[:3, :3].T
                    _pts[m] = (v_ + (mw_[:3, 3] if len(ms_) == 1 else 0))[:, :2]
            q_ = _pts[m] * it['s']; c_, s_ = math.cos(it['r']), math.sin(it['r']); q_ = _npc.stack([q_[:, 0] * c_ - q_[:, 1] * s_, q_[:, 0] * s_ + q_[:, 1] * c_], -1)
            a0 = _rt[max(0, i_ - 1)]; a1 = _rt[min(len(_rt) - 1, i_ + 1)]; t_ = (a1 - a0) / max(1e-6, _npc.linalg.norm(a1 - a0)); n_ = _npc.array([-t_[1], t_[0]]); off = float((_npc.array([it['x'], it['y']]) - _rt[i_]) @ n_)
            sg = 1.0 if off >= 0 else -1.0; near = float(((q_ @ n_) * sg).min()) + abs(off); lack = 6.2 - near
            if lack <= 0: _keepi.append(it)
            elif lack <= 4.0: _keepi.append(dict(it, x=it['x'] + n_[0] * sg * lack, y=it['y'] + n_[1] * sg * lack)); _moved += 1
            else: _gone += 1
        S['items'] = _keepi; print('PLANT nothing over the rail: moved', _moved, 'taken away', _gone, flush=True)
    except Exception:
        import traceback; traceback.print_exc()
# The runner has 16 GB and a frame used 14.6 of them (23 December, measured: the scanned rocks of the shore alone cost 1.5 GB while
# the scene was handed to the path tracer, a tree seen four times 0.7 GB). Rocks, trunks and roots keep their shape with a quarter
# of their triangles (their picture and normal map carry the grain), so for the frames each heavy one is thinned as it is drawn.
# a scan of a shrub is often several plants side by side: set out large near the road, one of them stood on the asphalt (24 December, seen at
# metre 6397). Every such scan is laid down with all its plants; where the foot of one stands nearer than 5.7 m to the road's middle, it goes.
if not AREA_RUN and os.environ.get('CLEAN', '1') != '0' and S.get('route'):
    try:
        import numpy as _npf; bpy.context.view_layer.update()
        _ra = _npf.array([r_[:2] for r_ in S['route']], float); _rt2 = _npf.concatenate([_ra[:-1] + (_ra[1:] - _ra[:-1]) * t_ for t_ in _npf.arange(0, 1, 0.1)] + [_ra[-1:]]); _feet = {}; _left = []; _out = {}
        for it in S['items']:
            m = it['m']
            if m not in protos or not (m.startswith('shrub_0') or 'tree' in m or 'rooibos' in m or 'pachira' in m): _left.append(it); continue
            if m not in _feet:
                f_ = []
                for o in protos[m].all_objects:
                    if o.type != 'MESH' or not len(o.data.vertices): continue
                    v_ = _npf.empty(len(o.data.vertices) * 3, _npf.float32); o.data.vertices.foreach_get('co', v_); mw_ = _npf.array(o.matrix_world); v_ = v_.reshape(-1, 3) @ mw_[:3, :3].T + mw_[:3, 3]
                    q_ = v_[v_[:, 2] < v_[:, 2].min() + 0.06 * max(0.2, float(_npf.ptp(v_[:, 2])))]; f_.append(q_[::max(1, len(q_) // 60), :2])
                _feet[m] = _npf.concatenate(f_) if f_ else _npf.zeros((1, 2)); print('PLANT', m, 'feet reach', round(float(_npf.abs(_feet[m]).max()), 2), 'm from its middle', flush=True)
            far_ = float(_npf.hypot(*_feet[m].T).max()) * it['s']; d0 = float(_npf.hypot(*(_rt2 - (it['x'], it['y'])).T).min())
            if d0 - far_ > 5.8: _left.append(it); continue
            q_ = _feet[m] * it['s']; c_, s_ = math.cos(it['r']), math.sin(it['r']); X_ = q_[:, 0] * c_ - q_[:, 1] * s_ + it['x']; Y_ = q_[:, 0] * s_ + q_[:, 1] * c_ + it['y']
            nr_ = _rt2[_npf.hypot(_rt2[:, 0] - it['x'], _rt2[:, 1] - it['y']) < d0 + far_ + 8]; dm_ = float(_npf.hypot(X_[:, None] - nr_[None, :, 0], Y_[:, None] - nr_[None, :, 1]).min())
            if dm_ < 5.7: _out[m] = _out.get(m, 0) + 1
            else: _left.append(it)
        S['items'] = _left; print('PLANT feet on the road, taken away:', _out, flush=True)
    except Exception:
        import traceback; traceback.print_exc()
if not AREA_RUN and os.environ.get('THIN_ROCKS', '0') != '0':
    try:
        _nth = 0
        for m_, c_ in protos.items():
            if not any(k_ in m_ for k_ in ('rock', 'boulder', 'coast', 'stone', 'trunk', 'stump', 'root')): continue
            for o_ in c_.all_objects:
                if o_.type == 'MESH' and len(o_.data.polygons) > 30000:
                    md_ = o_.modifiers.new('thin', 'DECIMATE'); md_.ratio = max(0.06, 30000.0 / len(o_.data.polygons)); _nth += 1
                    print('PLANT thinned', o_.name, len(o_.data.polygons), 'faces to', int(len(o_.data.polygons) * md_.ratio), flush=True)
        print('PLANT thinned', _nth, 'heavy rocks and trunks', flush=True)
    except Exception:
        import traceback; traceback.print_exc()
# Leaves are thin: sunlight comes through them. A scanned plant arrives with colour, roughness and a cut-out only, and path-traced
# so its sunlit crown is right but everything lit from behind is black. Every cut-out (leaf) material passes part of the light,
# tinted by its own colour. Only for the frames rendered here: the exported colours are baked from the plain material.
def leafy(mat):
    if not mat or not mat.use_nodes or mat.get('leafy'): return
    nt = mat.node_tree; pb = nt.nodes.get('Principled BSDF')
    if not pb or not pb.inputs['Alpha'].is_linked or not pb.inputs['Base Color'].is_linked: return
    out = next((n_ for n_ in nt.nodes if n_.type == 'OUTPUT_MATERIAL' and n_.is_active_output), None)
    if not out or not out.inputs['Surface'].is_linked: return
    col = pb.inputs['Base Color'].links[0].from_socket; alp = pb.inputs['Alpha'].links[0].from_socket
    if _SW('LEAF_LIGHT', '1'):
        # (scans of leaves come out of a studio dark; a living leaf gives back a tenth to a sixth of green light)
        lv = nt.nodes.new('ShaderNodeHueSaturation'); lv.inputs['Value'].default_value = float(os.environ.get('LEAF_GAIN', '1.6')); lv.inputs['Saturation'].default_value = 0.95
        nt.links.new(col, lv.inputs['Color']); col = lv.outputs['Color']; nt.links.new(col, pb.inputs['Base Color'])
    tint = nt.nodes.new('ShaderNodeMix'); tint.data_type = 'RGBA'; tint.blend_type = 'MULTIPLY'; tint.inputs[0].default_value = 1.0
    nt.links.new(col, tint.inputs[6]); tint.inputs[7].default_value = (1.0, 1.25, 0.45, 1)          # light through a leaf is yellow-green
    tl = nt.nodes.new('ShaderNodeBsdfTranslucent'); nt.links.new(tint.outputs[2], tl.inputs['Color'])
    tr = nt.nodes.new('ShaderNodeBsdfTransparent')
    cut = nt.nodes.new('ShaderNodeMixShader'); nt.links.new(alp, cut.inputs[0]); nt.links.new(tr.outputs[0], cut.inputs[1]); nt.links.new(tl.outputs[0], cut.inputs[2])
    both = nt.nodes.new('ShaderNodeMixShader'); both.inputs[0].default_value = 0.45
    # a leaf's skin is waxy but not a mirror: scans that arrive nearly smooth made every leaf a black blade with a white streak
    rl = pb.inputs['Roughness']
    if rl.is_linked:
        src = rl.links[0].from_socket; mx = nt.nodes.new('ShaderNodeMath'); mx.operation = 'MAXIMUM'; mx.inputs[1].default_value = 0.42
        nt.links.new(src, mx.inputs[0]); nt.links.new(mx.outputs[0], rl)
    else: rl.default_value = max(rl.default_value, 0.42)
    nt.links.new(pb.outputs[0], both.inputs[1]); nt.links.new(cut.outputs[0], both.inputs[2]); nt.links.new(both.outputs[0], out.inputs['Surface'])
    mat['leafy'] = 1
if not AREA_RUN:
    for m_, c_ in protos.items():
        if any(k_ in m_ for k_ in ('rock', 'boulder', 'coast')): continue
        for o_ in c_.objects:
            if o_.type == 'MESH':
                for mt_ in o_.data.materials: leafy(mt_)
def gn_instancer(coll):
    ng = bpy.data.node_groups.new('inst_' + coll.name, 'GeometryNodeTree')
    ng.interface.new_socket('Geometry', in_out='INPUT', socket_type='NodeSocketGeometry')
    ng.interface.new_socket('Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
    N = ng.nodes; L = ng.links
    gi = N.new('NodeGroupInput'); go = N.new('NodeGroupOutput'); iop = N.new('GeometryNodeInstanceOnPoints')
    ci = N.new('GeometryNodeCollectionInfo'); ci.inputs['Collection'].default_value = coll
    rot = N.new('GeometryNodeInputNamedAttribute'); rot.data_type = 'FLOAT'; rot.inputs['Name'].default_value = 'rot'
    scl = N.new('GeometryNodeInputNamedAttribute'); scl.data_type = 'FLOAT'; scl.inputs['Name'].default_value = 'scl'
    cx = N.new('ShaderNodeCombineXYZ'); L.new(rot.outputs['Attribute'], cx.inputs['Z'])
    if not AREA_RUN:                            # (the wind's lean of each plant, p59_wind.py; without it these read 0)
        for ax_ in 'XY':
            wa = N.new('GeometryNodeInputNamedAttribute'); wa.data_type = 'FLOAT'; wa.inputs['Name'].default_value = 'wind' + ax_; L.new(wa.outputs['Attribute'], cx.inputs[ax_])
    L.new(gi.outputs[0], iop.inputs['Points']); L.new(ci.outputs[0], iop.inputs['Instance'])
    L.new(cx.outputs[0], iop.inputs['Rotation']); L.new(scl.outputs['Attribute'], iop.inputs['Scale'])
    L.new(iop.outputs[0], go.inputs[0])
    return ng
def scatter_points(name, coll, pts):
    me = bpy.data.meshes.new('pts_' + name); me.from_pydata([(p[0], p[1], p[2]) for p in pts], [], [])
    a1 = me.attributes.new('rot', 'FLOAT', 'POINT'); a2 = me.attributes.new('scl', 'FLOAT', 'POINT')
    for k, p in enumerate(pts):
        a1.data[k].value = p[3]; a2.data[k].value = p[4]
    ob = bpy.data.objects.new('pts_' + name, me); scn.collection.objects.link(ob)
    md = ob.modifiers.new('inst', 'NODES'); md.node_group = gn_instancer(coll)
    return ob
for nm_, co_, pts_ in scatter_points_later:
    if pts_: scatter_points(nm_, co_, pts_)
by = {}
for it in S['items']:
    if it['m'] in protos:
        by.setdefault(it['m'], []).append((it['x'], it['y'], it['z'], it['r'], it['s']) + ((it['j'],) if 'j' in it else ()))
if AREA_RUN:
    for m, pts in by.items():
        scatter_points(m, protos[m], pts)
# (for the frames rendered here the scanned models are set out by p38_place.py: one plant of a file at each place, not the whole file)

