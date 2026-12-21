# SALTLINE bake part: runs inside bake.py's namespace (scn, S, SEC, ASSETS, OUT, HERO, img, scan_nodes, mix, mark, Vector, math ...).
# Owner: vegetation, trees, rocks (instancing). Edit only this file for this part.
lib = bpy.data.collections.new('lib')  # kept out of the scene: its models appear only through the instancers
protos = {}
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
        by.setdefault(it['m'], []).append((it['x'], it['y'], it['z'], it['r'], it['s']))
for m, pts in by.items():
    scatter_points(m, protos[m], pts)

