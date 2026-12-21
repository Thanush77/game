# SALTLINE bake, step 3 (runs inside Blender, CPU only):
#   blender -b --python bake.py -- SECTION_DIR ASSETS_DIR OUT_DIR [samples] [lightmap_px]
# Builds the stretch in Blender from the exported geometry and the Poly Haven scans, then
#   1. path-traces a preview from the driver's view (how close we are to the target picture),
#   2. bakes the sunset light (direct + bounced, shadows included) into lightmaps for the terrain and the road,
#      which the phone shows without computing any light itself.
# Times every step into timing.json, so the full 3 km can be sized to the free build minutes.
import bpy, sys, os, json, math, time
from mathutils import Vector, Euler

argv = sys.argv[sys.argv.index('--') + 1:]
SEC, ASSETS, OUT = argv[0], argv[1], argv[2]
SAMPLES = int(argv[3]) if len(argv) > 3 else 128
LMPX = int(argv[4]) if len(argv) > 4 else 2048
HERO = os.environ.get('HERO') == '1'   # one full-quality frame of the finished look, no lightmap
if HERO: SAMPLES = 320
os.makedirs(OUT, exist_ok=True)
T = {}; t0 = time.time()
def mark(k):
    global t0
    T[k] = round(time.time() - t0, 1); t0 = time.time(); print('STEP', k, T[k], flush=True)

S = json.load(open(os.path.join(SEC, 'section.json')))
bpy.ops.wm.read_factory_settings(use_empty=True)
scn = bpy.context.scene
scn.render.engine = 'CYCLES'
scn.cycles.device = 'CPU'
scn.cycles.samples = SAMPLES
scn.cycles.use_denoising = True
scn.cycles.denoiser = 'OPENIMAGEDENOISE'
scn.cycles.max_bounces = 6
scn.view_settings.view_transform = 'AgX'
scn.view_settings.look = 'AgX - Punchy'
scn.view_settings.exposure = -0.1

# ---------------------------------------------------------------- materials from the scans
def img(path, colour):
    im = bpy.data.images.load(path, check_existing=True)
    im.colorspace_settings.name = 'sRGB' if colour else 'Non-Color'
    return im

def scan_nodes(nt, name, vec, scale=1.0):
    """diffuse, roughness and normal of one Poly Haven texture set, sampled at vec*scale"""
    N = nt.nodes; L = nt.links
    m = N.new('ShaderNodeMapping'); m.inputs['Scale'].default_value = (scale, scale, scale); L.new(vec, m.inputs['Vector'])
    out = {}
    for k, colour in (('diff', True), ('rough', False), ('nor', False)):
        t = N.new('ShaderNodeTexImage'); t.image = img(os.path.join(ASSETS, 'tex', f'{name}_{k}.jpg'), colour)
        L.new(m.outputs['Vector'], t.inputs['Vector']); out[k] = t.outputs['Color']
    nm = N.new('ShaderNodeNormalMap'); L.new(out['nor'], nm.inputs['Color']); out['normal'] = nm.outputs['Normal']
    return out

def mix(nt, fac, a, b, kind='RGBA'):
    n = nt.nodes.new('ShaderNodeMix'); n.data_type = kind
    if kind == 'RGBA':
        nt.links.new(fac, n.inputs[0]); nt.links.new(a, n.inputs[6]); nt.links.new(b, n.inputs[7]); return n.outputs[2]
    nt.links.new(fac, n.inputs[0]); nt.links.new(a, n.inputs[4]); nt.links.new(b, n.inputs[5]); return n.outputs[1]

def terrain_material():
    mat = bpy.data.materials.new('terrain'); mat.use_nodes = True; nt = mat.node_tree; N = nt.nodes; L = nt.links
    bsdf = N['Principled BSDF']
    geo = N.new('ShaderNodeNewGeometry'); xyz = N.new('ShaderNodeSeparateXYZ'); L.new(geo.outputs['Position'], xyz.inputs[0])
    pos = geo.outputs['Position']
    grass = scan_nodes(nt, 'aerial_grass_rock' if os.path.exists(os.path.join(ASSETS, 'tex', 'aerial_grass_rock_diff.jpg')) else 'coast_sand_rocks_02', pos, 0.2)
    gt = N.new('ShaderNodeMix'); gt.data_type = 'RGBA'; gt.blend_type = 'MULTIPLY'; gt.inputs[0].default_value = 1.0; L.new(grass['diff'], gt.inputs[6]); gt.inputs[7].default_value = (0.55, 0.92, 0.36, 1); grass['diff'] = gt.outputs[2]
    forest = scan_nodes(nt, 'forest_ground_04', pos, 0.3)
    sand = scan_nodes(nt, 'damp_beach_sand', pos, 0.3)
    rock = scan_nodes(nt, 'coast_land_rocks_01', pos, 0.12)
    noise = N.new('ShaderNodeTexNoise'); noise.inputs['Scale'].default_value = 0.02; L.new(pos, noise.inputs['Vector'])
    # height bands: wet sand at the waterline, grass and scrub above, forest floor on the hill
    sandF = N.new('ShaderNodeMapRange'); sandF.inputs[1].default_value = 6.0; sandF.inputs[2].default_value = 3.0; L.new(xyz.outputs['Z'], sandF.inputs[0])
    hillF = N.new('ShaderNodeMapRange'); hillF.inputs[1].default_value = 30.0; hillF.inputs[2].default_value = 55.0; L.new(xyz.outputs['Z'], hillF.inputs[0])
    slope = N.new('ShaderNodeSeparateXYZ'); L.new(geo.outputs['Normal'], slope.inputs[0])
    rockF = N.new('ShaderNodeMapRange'); rockF.inputs[1].default_value = 0.8; rockF.inputs[2].default_value = 0.6; L.new(slope.outputs['Z'], rockF.inputs[0])
    c = mix(nt, noise.outputs['Fac'], grass['diff'], forest['diff']); c = mix(nt, hillF.outputs[0], c, mix(nt, noise.outputs['Fac'], forest['diff'], grass['diff']))
    c = mix(nt, rockF.outputs[0], c, rock['diff']); c = mix(nt, sandF.outputs[0], c, sand['diff'])
    r = mix(nt, rockF.outputs[0], grass['rough'], rock['rough']); r = mix(nt, sandF.outputs[0], r, sand['rough'])
    n = mix(nt, rockF.outputs[0], grass['normal'], rock['normal'], 'VECTOR'); n = mix(nt, sandF.outputs[0], n, sand['normal'], 'VECTOR')
    L.new(c, bsdf.inputs['Base Color']); L.new(r, bsdf.inputs['Roughness']); L.new(n, bsdf.inputs['Normal'])
    return mat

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
    L.new(a['diff'], wet.inputs[6]); wet.inputs[7].default_value = (0.42, 0.42, 0.42, 1)
    paint = N.new('ShaderNodeRGB'); paint.outputs[0].default_value = (0.75, 0.75, 0.72, 1)
    col = mix(nt, line.outputs[0], wet.outputs[2], paint.outputs[0]); col = mix(nt, sh.outputs[0], col, g['diff'])
    # puddles from large-scale noise: near-zero roughness, flat normal
    pn = N.new('ShaderNodeTexNoise'); pn.inputs['Scale'].default_value = 0.35; pn.inputs['Detail'].default_value = 6
    L.new(uv, pn.inputs['Vector'])
    pud = N.new('ShaderNodeMapRange'); pud.inputs[1].default_value = 0.44; pud.inputs[2].default_value = 0.5; L.new(pn.outputs['Fac'], pud.inputs[0])
    rr = N.new('ShaderNodeMath'); rr.operation = 'MULTIPLY'; rr.inputs[1].default_value = 0.28; L.new(a['rough'], rr.inputs[0])
    rough = mix(nt, pud.outputs[0], rr.outputs[0], N.new('ShaderNodeValue').outputs[0], 'FLOAT')
    rough = mix(nt, sh.outputs[0], rough, g['rough'], 'FLOAT')
    flat = N.new('ShaderNodeNewGeometry').outputs['Normal']
    rip = N.new('ShaderNodeTexVoronoi'); rip.inputs['Scale'].default_value = 9.0; L.new(uv, rip.inputs['Vector'])
    rwv = N.new('ShaderNodeMath'); rwv.operation = 'SINE'; rm_ = N.new('ShaderNodeMath'); rm_.operation = 'MULTIPLY'; rm_.inputs[1].default_value = 60.0
    L.new(rip.outputs['Distance'], rm_.inputs[0]); L.new(rm_.outputs[0], rwv.inputs[0])
    rb_ = N.new('ShaderNodeBump'); rb_.inputs['Strength'].default_value = 0.06; rb_.inputs['Distance'].default_value = 0.001; L.new(rwv.outputs[0], rb_.inputs['Height'])
    nrm = mix(nt, pud.outputs[0], a['normal'], rb_.outputs['Normal'], 'VECTOR')
    L.new(col, bsdf.inputs['Base Color']); L.new(rough, bsdf.inputs['Roughness']); L.new(nrm, bsdf.inputs['Normal'])
    bsdf.inputs['Coat Weight'].default_value = 0.55; bsdf.inputs['Coat Roughness'].default_value = 0.06
    return mat

def metal(name, rgb, rough):
    m = bpy.data.materials.new(name); m.use_nodes = True; b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*rgb, 1); b.inputs['Metallic'].default_value = 1.0; b.inputs['Roughness'].default_value = rough
    return m

def water():
    m = bpy.data.materials.new('sea'); m.use_nodes = True; nt = m.node_tree; N = nt.nodes; L = nt.links; b = N['Principled BSDF']
    b.inputs['Base Color'].default_value = (0.01, 0.03, 0.04, 1); b.inputs['Roughness'].default_value = 0.05; b.inputs['IOR'].default_value = 1.33
    w = N.new('ShaderNodeTexWave'); w.inputs['Scale'].default_value = 0.6; w.inputs['Distortion'].default_value = 6; w.inputs['Detail'].default_value = 8
    bump = N.new('ShaderNodeBump'); bump.inputs['Strength'].default_value = 0.08; L.new(w.outputs['Fac'], bump.inputs['Height']); L.new(bump.outputs['Normal'], b.inputs['Normal'])
    return m

# ---------------------------------------------------------------- geometry
def import_obj(name):
    bpy.ops.wm.obj_import(filepath=os.path.join(SEC, name + '.obj'), forward_axis='Y', up_axis='Z')
    return bpy.context.selected_objects[0]

terrain = import_obj('terrain'); terrain.data.materials.append(terrain_material())
road = import_obj('road'); road.data.materials.append(road_material())
rail = import_obj('rail'); rail.data.materials.append(metal('rail', (0.75, 0.77, 0.78), 0.3))
for o in (terrain, road, rail):
    for p in o.data.polygons:
        p.use_smooth = True
bpy.ops.mesh.primitive_plane_add(size=20000, location=(0, 0, 0.0)); sea = bpy.context.active_object; sea.data.materials.append(water())
post_mat = metal('post', (0.42, 0.43, 0.45), 0.5)
bpy.ops.mesh.primitive_cube_add(size=1); post = bpy.context.active_object; post.scale = (0.07, 0.05, 0.45); post.data.materials.append(post_mat)
for x, y, z, yaw in S['posts']:
    o = post.copy(); o.location = (x, y, z + 0.45); o.rotation_euler = (0, 0, yaw); scn.collection.objects.link(o)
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
lib = bpy.data.collections.new('lib')  # kept out of the scene: its models appear only through the instancers
protos = {}
for m in sorted({it['m'] for it in S['items']}):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=os.path.join(ASSETS, 'models', m, m + '.gltf'))
    new = [o for o in bpy.data.objects if o not in before]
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

# ---------------------------------------------------------------- palms: no free scanned palm exists, so they are modelled here
def frond_image():
    W, H = 128, 512; im = bpy.data.images.new('frond', W, H, alpha=True); px = [0.0] * (W * H * 4)
    import random; rnd = random.Random(7)
    for y in range(H):
        t = y / H; half = 0.5 * W * (0.10 + 0.9 * math.sin(math.pi * min(1, t * 1.1)))
        for x in range(W):
            dx = abs(x - W / 2)
            # leaflets: thin bands angled back from the midrib
            band = ((y + dx * 0.9) % 6) < 3.4
            inside = dx < half and (band or dx < 2.2)
            if inside:
                g = 0.18 + 0.12 * rnd.random() + 0.1 * (1 - t); r = g * 0.62 + 0.03 * rnd.random(); b = g * 0.22
                if dx < 2.2: r, g, b = 0.35, 0.33, 0.18
                i = (y * W + x) * 4; px[i:i + 4] = [r, g, b, 1.0]
    im.pixels = px; im.pack(); return im
def palm_collection():
    import bmesh
    col = bpy.data.collections.new('palm'); lib.children.link(col)
    # trunk: 12 m, tapering, curving gently, ring scars from a wave bump
    bm = bmesh.new(); rings = 28; sides = 12; prev = None
    for i in range(rings + 1):
        t = i / rings; z = 12.0 * t; xo = 1.4 * t * t; r = 0.24 - 0.09 * t + 0.03 * math.exp(-((t - 0.02) / 0.04) ** 2)
        ring = [bm.verts.new((xo + r * math.cos(a * 2 * math.pi / sides), r * math.sin(a * 2 * math.pi / sides), z)) for a in range(sides)]
        if prev:
            for a in range(sides):
                bm.faces.new((prev[a], prev[(a + 1) % sides], ring[(a + 1) % sides], ring[a]))
        prev = ring
    me = bpy.data.meshes.new('trunk'); bm.to_mesh(me); bm.free()
    for p in me.polygons: p.use_smooth = True
    tr = bpy.data.objects.new('trunk', me); col.objects.link(tr)
    bark = bpy.data.materials.new('palm_bark'); bark.use_nodes = True; nt = bark.node_tree; N = nt.nodes; L = nt.links; b = N['Principled BSDF']
    oc = N.new('ShaderNodeTexCoord').outputs['Object']
    bp_ = os.path.join(ASSETS, 'tex', 'bark_brown_02_diff.jpg')
    if os.path.exists(bp_):
        bt = N.new('ShaderNodeTexImage'); bt.image = img(bp_, True); bt.projection = 'BOX'; bt.projection_blend = 0.3
        mp = N.new('ShaderNodeMapping'); mp.inputs['Scale'].default_value = (2.2, 2.2, 0.9); L.new(oc, mp.inputs['Vector']); L.new(mp.outputs['Vector'], bt.inputs['Vector'])
        tint = N.new('ShaderNodeMix'); tint.data_type = 'RGBA'; tint.blend_type = 'MULTIPLY'; tint.inputs[0].default_value = 1.0
        L.new(bt.outputs['Color'], tint.inputs[6]); tint.inputs[7].default_value = (0.95, 0.88, 0.78, 1); L.new(tint.outputs[2], b.inputs['Base Color'])
    else:
        b.inputs['Base Color'].default_value = (0.2, 0.17, 0.13, 1)
    b.inputs['Roughness'].default_value = 0.9
    # leaf-base scars: offset rows of diamond-ish plates spiralling up the trunk
    br = N.new('ShaderNodeTexBrick'); br.offset = 0.5; br.inputs['Scale'].default_value = 1.0
    br.inputs['Brick Width'].default_value = 0.18; br.inputs['Row Height'].default_value = 0.11; br.inputs['Mortar Size'].default_value = 0.012; br.inputs['Mortar Smooth'].default_value = 0.6
    mp2 = N.new('ShaderNodeMapping'); mp2.inputs['Rotation'].default_value = (0, 0, 0.0); L.new(oc, mp2.inputs['Vector']); L.new(mp2.outputs['Vector'], br.inputs['Vector'])
    bump = N.new('ShaderNodeBump'); bump.inputs['Strength'].default_value = 0.45; L.new(br.outputs['Fac'], bump.inputs['Height']); L.new(bump.outputs['Normal'], b.inputs['Normal'])
    me.materials.append(bark)
    # fronds: a curved midrib with hundreds of separate drooping leaflets, the way a real coconut palm leaf is built
    fm = bpy.data.materials.new('palm_leaf'); fm.use_nodes = True; nt = fm.node_tree; N = nt.nodes; L = nt.links
    pb = N['Principled BSDF']; pb.inputs['Roughness'].default_value = 0.5
    nz = N.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = 3.0
    cr = N.new('ShaderNodeValToRGB'); cr.color_ramp.elements[0].color = (0.09, 0.15, 0.03, 1); cr.color_ramp.elements[1].color = (0.24, 0.27, 0.07, 1)
    L.new(nz.outputs['Fac'], cr.inputs['Fac']); L.new(cr.outputs['Color'], pb.inputs['Base Color'])
    tl = N.new('ShaderNodeBsdfTranslucent'); L.new(cr.outputs['Color'], tl.inputs['Color'])
    mx = N.new('ShaderNodeMixShader'); mx.inputs[0].default_value = 0.4
    L.new(pb.outputs[0], mx.inputs[1]); L.new(tl.outputs[0], mx.inputs[2]); L.new(mx.outputs[0], N['Material Output'].inputs['Surface'])
    rm = bpy.data.materials.new('palm_rib'); rm.use_nodes = True; rb = rm.node_tree.nodes['Principled BSDF']; rb.inputs['Base Color'].default_value = (0.22, 0.2, 0.1, 1); rb.inputs['Roughness'].default_value = 0.6
    bm = bmesh.new(); rnd = __import__('random').Random(3)
    crown = Vector((1.4, 0, 12.0)); up_z = Vector((0, 0, 1))
    def rib_point(d, ln, up, t):
        dist = ln * t; h = dist * up - 0.55 * dist * dist / ln
        return crown + d * dist + Vector((0, 0, h))
    for f in range(28):
        a = f * 2.39996 + rnd.random() * 0.25; up = 1.15 if f < 6 else 0.2 + rnd.random() * 0.55; ln = 3.6 + rnd.random() * 1.6; segs = 30
        d = Vector((math.cos(a), math.sin(a), 0)); side = Vector((-math.sin(a), math.cos(a), 0))
        dead = f > 24     # a few old brown fronds hanging low
        pts = [rib_point(d, ln, up - (0.9 if dead else 0), j / segs) for j in range(segs + 1)]
        # midrib: a thin ribbon
        for j in range(segs):
            w0 = 0.035 * (1 - j / segs) + 0.008; w1 = 0.035 * (1 - (j + 1) / segs) + 0.008
            v = [bm.verts.new(pts[j] - side * w0), bm.verts.new(pts[j] + side * w0), bm.verts.new(pts[j + 1] + side * w1), bm.verts.new(pts[j + 1] - side * w1)]
            fc = bm.faces.new(v); fc.material_index = 1
        for j in range(3, segs):
            t = j / segs; tang = (pts[j + 1] - pts[j]).normalized()
            for sd in (1, -1):
                for k in range(2):     # two leaflets per side per segment, slightly fanned
                    ll = (0.95 * math.sin(math.pi * min(1.0, t * 1.05)) + 0.12) * (0.85 + 0.3 * rnd.random())
                    droop = 0.55 + 0.5 * t + 0.25 * rnd.random()
                    dirv = (side * sd * math.cos(droop) - up_z * math.sin(droop) + tang * (0.45 + 0.1 * k)).normalized()
                    base = pts[j] + tang * (k * 0.06); wl = 0.028 + 0.012 * rnd.random()
                    nrm = dirv.cross(tang).normalized()
                    mid = base + dirv * ll * 0.5 - up_z * 0.06 * ll; tip = base + dirv * ll - up_z * 0.16 * ll
                    q = [bm.verts.new(base), bm.verts.new(mid + nrm * wl), bm.verts.new(tip), bm.verts.new(mid - nrm * wl)]
                    fc = bm.faces.new(q); fc.material_index = 2 if dead else 0
    me2 = bpy.data.meshes.new('fronds'); bm.to_mesh(me2); bm.free(); me2.materials.append(fm); me2.materials.append(rm)
    dm = bpy.data.materials.new('palm_dead'); dm.use_nodes = True; db = dm.node_tree.nodes['Principled BSDF']; db.inputs['Base Color'].default_value = (0.28, 0.2, 0.11, 1); db.inputs['Roughness'].default_value = 0.8
    me2.materials.append(dm)
    fr = bpy.data.objects.new('fronds', me2); col.objects.link(fr)
    return col
if S.get('palms'):
    pc = palm_collection()
    scatter_points('palms', pc, [(p['x'], p['y'], p['z'] - 0.2, p['r'], p['h'] / 12.0) for p in S['palms']])
mark('scatter')

# ---------------------------------------------------------------- the player's car: the SALTLINE GT3 (black, carbon wing), placed where the game's chase view sees it
car_objs = []
CAR = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'SaltlineGame', 'game', 'models', 'car', 'CarConcept.gltf')
if S.get('car') and os.path.exists(CAR):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=CAR)
    car_objs = [o for o in bpy.data.objects if o not in before]
    rig = bpy.data.objects.new('car_rig', None); scn.collection.objects.link(rig)
    for o in car_objs:
        if o.parent is None: o.parent = rig
    for o in car_objs:
        if o.type != 'MESH': continue
        for m in o.data.materials:
            if not m or not m.use_nodes: continue
            pb = m.node_tree.nodes.get('Principled BSDF')
            if not pb: continue
            if 'Paint' in m.name:
                for l in list(pb.inputs['Base Color'].links): m.node_tree.links.remove(l)
                pb.inputs['Base Color'].default_value = (0.012, 0.012, 0.014, 1); pb.inputs['Metallic'].default_value = 0.55
                pb.inputs['Roughness'].default_value = 0.22; pb.inputs['Coat Weight'].default_value = 1.0; pb.inputs['Coat Roughness'].default_value = 0.02
                # rain beads sitting on the clear coat
                mn_ = m.node_tree.nodes; ml_ = m.node_tree.links
                vo = mn_.new('ShaderNodeTexVoronoi'); vo.inputs['Scale'].default_value = 90.0
                ml_.new(mn_.new('ShaderNodeTexCoord').outputs['Object'], vo.inputs['Vector'])
                dr = mn_.new('ShaderNodeMapRange'); dr.inputs[1].default_value = 0.0; dr.inputs[2].default_value = 0.22; dr.inputs[3].default_value = 1.0; dr.inputs[4].default_value = 0.0
                ml_.new(vo.outputs['Distance'], dr.inputs[0])
                bu = mn_.new('ShaderNodeBump'); bu.inputs['Strength'].default_value = 0.35; bu.inputs['Distance'].default_value = 0.002
                ml_.new(dr.outputs[0], bu.inputs['Height']); ml_.new(bu.outputs['Normal'], pb.inputs['Coat Normal'])
            if m.name.startswith('Rim'):
                pb.inputs['Base Color'].default_value = (0.05, 0.05, 0.055, 1); pb.inputs['Metallic'].default_value = 0.9; pb.inputs['Roughness'].default_value = 0.3
            if m.name == 'Brake':
                pb.inputs['Base Color'].default_value = (0.75, 0.04, 0.03, 1)
            if m.name == 'Brakelight':
                pb.inputs['Emission Strength'].default_value = max(pb.inputs['Emission Strength'].default_value, 1.0) * 8
    # carbon swan-neck wing and splitter, like the game's build
    bpy.context.view_layer.update()
    pts = [o.matrix_world @ Vector(c) for o in car_objs if o.type == 'MESH' for c in o.bound_box]
    mn = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts))); mx_ = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    carb = bpy.data.materials.new('carbon'); carb.use_nodes = True; cbn = carb.node_tree.nodes['Principled BSDF']
    cbn.inputs['Base Color'].default_value = (0.012, 0.013, 0.015, 1); cbn.inputs['Roughness'].default_value = 0.3; cbn.inputs['Coat Weight'].default_value = 1.0
    def box(name, size, loc, rot=(0, 0, 0)):
        bpy.ops.mesh.primitive_cube_add(size=1, location=loc, rotation=rot); o = bpy.context.active_object; o.name = name
        o.scale = size; o.data.materials.append(carb); o.parent = rig; car_objs.append(o); return o
    span = min(1.9, (mx_.x - mn.x) * 0.78); rear = mn.y   # glTF +Z (front) becomes Blender -Y, so the rear is max y
    rear = mx_.y
    box('wing', (span, 0.36, 0.035), (0, rear - 0.32, mx_.z + 0.1), (math.radians(-8), 0, 0))
    for sx in (1, -1): box('endplate', (0.012, 0.46, 0.3), (sx * span / 2, rear - 0.17, mx_.z + 0.06))
    for sx in (0.32, -0.32): box('neck', (0.016, 0.18, 0.34), (sx, rear - 0.42, mx_.z - 0.08), (math.radians(20), 0, 0))
    box('splitter', ((mx_.x - mn.x) * 0.82, 0.32, 0.025), (0, mn.y + 0.08, 0.1))
    # full-width LED light bar across the tail, carbon diffuser with fins, twin exhausts
    led = bpy.data.materials.new('led_bar'); led.use_nodes = True; lnt_ = led.node_tree; lnt_.nodes.clear()
    le_ = lnt_.nodes.new('ShaderNodeEmission'); le_.inputs['Color'].default_value = (1.0, 0.04, 0.02, 1); le_.inputs['Strength'].default_value = 35.0
    lo_ = lnt_.nodes.new('ShaderNodeOutputMaterial'); lnt_.links.new(le_.outputs[0], lo_.inputs['Surface'])
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, rear - 0.05, mn.z + (mx_.z - mn.z) * 0.62)); lb = bpy.context.active_object
    lb.scale = ((mx_.x - mn.x) * 0.66, 0.02, 0.018); lb.data.materials.append(led); lb.parent = rig; car_objs.append(lb)
    box('diffuser', ((mx_.x - mn.x) * 0.6, 0.45, 0.02), (0, rear - 0.3, 0.16), (math.radians(-12), 0, 0))
    for k in range(-3, 4): box('fin', (0.008, 0.42, 0.11), (k * 0.17, rear - 0.28, 0.2))
    ex = bpy.data.materials.new('exhaust'); ex.use_nodes = True; exb = ex.node_tree.nodes['Principled BSDF']; exb.inputs['Base Color'].default_value = (0.5, 0.45, 0.4, 1); exb.inputs['Metallic'].default_value = 1.0; exb.inputs['Roughness'].default_value = 0.35
    for sx in (0.16, -0.16):
        bpy.ops.mesh.primitive_cylinder_add(radius=0.045, depth=0.18, location=(sx, rear - 0.06, 0.3), rotation=(math.radians(90), 0, 0)); ep = bpy.context.active_object
        ep.data.materials.append(ex); ep.parent = rig; car_objs.append(ep)
    rig.scale = (0.946, 0.946, 0.946)
    rig.location = Vector(S['car']['pos']); rig.rotation_euler = (0, 0, S['car']['yaw'] + math.pi / 2)
mark('car')

# ---------------------------------------------------------------- sky and sun
world = bpy.data.worlds.new('sky'); scn.world = world; world.use_nodes = True; wn = world.node_tree; N = wn.nodes; L = wn.links
env = N.new('ShaderNodeTexEnvironment'); env.image = bpy.data.images.load(os.path.join(ASSETS, 'sky.hdr'))
# find the sun in the photo and turn the photo so its sun sits where the game's sun is
px = env.image.pixels; W, H = env.image.size; best, bu, bv = -1, 0, 0
step = 4
arr = list(px[:])  # RGBA floats
for y in range(H // 2 - 2, H - 1, step):
    row = y * W * 4
    for x in range(0, W, step):
        i = row + x * 4; l = arr[i] + arr[i + 1] + arr[i + 2]
        if l > best:
            best, bu, bv = l, x, y
del arr
el, az = math.radians(S['sun']['elev']), math.radians(S['sun']['azim'])
sun_dir = Vector((math.sin(az) * math.cos(el), math.cos(az) * math.cos(el), math.sin(el)))
u = (bu + 0.5) / W
photo_ang = (u - 0.5) * 2 * math.pi                        # Blender equirect: u = atan2(d.y, -d.x)/2pi + 0.5
want_ang = math.atan2(sun_dir.y, -sun_dir.x)
mp = N.new('ShaderNodeMapping'); tc = N.new('ShaderNodeTexCoord'); L.new(tc.outputs['Generated'], mp.inputs['Vector'])
mp.inputs['Rotation'].default_value = (0, 0, photo_ang - want_ang)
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
L.new(clampN.outputs[2], warm.inputs[6]); warm.inputs[7].default_value = (1.45, 0.9, 0.62, 1)
cool = N.new('ShaderNodeMix'); cool.data_type = 'RGBA'; cool.blend_type = 'MULTIPLY'; cool.inputs[0].default_value = 1.0
L.new(warm.outputs[2], cool.inputs[6]); cool.inputs[7].default_value = (0.86, 0.86, 0.96, 1)
L.new(cool.outputs[2], bg.inputs['Color']); bg.inputs['Strength'].default_value = 1.3
# the sun itself: a disc 0.6 degrees across, far away, very bright, so it glows like the real thing
bpy.ops.mesh.primitive_uv_sphere_add(radius=26.0, location=tuple(Vector(S['cam']['pos']) + sun_dir * 2500.0)); sd_ = bpy.context.active_object
sm = bpy.data.materials.new('sun_disc'); sm.use_nodes = True; snt = sm.node_tree; snt.nodes.clear()
em = snt.nodes.new('ShaderNodeEmission'); em.inputs['Color'].default_value = (1.0, 0.62, 0.3, 1); em.inputs['Strength'].default_value = 28.0
so_ = snt.nodes.new('ShaderNodeOutputMaterial'); snt.links.new(em.outputs[0], so_.inputs['Surface']); sd_.data.materials.append(sm)
sd_.visible_shadow = False; sd_.visible_diffuse = False; sd_.visible_glossy = True

# ---------------------------------------------------------------- sunset cloud deck: broken cumulus 1.6 km up, lit orange-gold toward the sun,
# grey-violet away from it, the way low sun lights the underside of clouds over the sea
bpy.ops.mesh.primitive_plane_add(size=60000, location=(S['cam']['pos'][0], S['cam']['pos'][1], 1600.0)); cl = bpy.context.active_object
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

# ---------------------------------------------------------------- the far coast: forested mountains across the bay and inland, with a town's lights along the shore
import bmesh
cx, cy = S['cam']['pos'][0], S['cam']['pos'][1]
bm = bmesh.new(); nA, nR = 240, 30; R0, R1 = 3500.0, 16000.0; grid = []
import random as _r; rr_ = _r.Random(11)
def hn(x, y):
    return (math.sin(x * 0.00061 + 1.3) * math.cos(y * 0.00053) + 0.5 * math.sin(x * 0.0017 + y * 0.0013) + 0.25 * math.sin(x * 0.0043 - y * 0.0037) + 0.12 * math.sin(x * 0.011 + y * 0.009))
for j in range(nR + 1):
    row = []
    for i in range(nA):
        a = i / nA * 2 * math.pi; t = j / nR; r = R0 + (R1 - R0) * t ** 1.4
        x = cx + math.sin(a) * r; y = cy + math.cos(a) * r; deg = (math.degrees(a)) % 360
        sd = (deg - math.degrees(math.atan2(sun_dir.x, sun_dir.y))) % 360    # bearing relative to the sun
        sea = 0.0 if (190 < deg < 300) or (sd < 9 or sd > 348) else 1.0    # open water to the west and under the sun
        far_hills = 1.0 if 300 <= deg and sd >= 9 and sd <= 60 else 0.0      # a lower headland across the bay, left of the sun
        h = (500 + 700 * abs(hn(x, y)) + 260 * hn(x * 2.1, y * 2.1)) * min(1.0, t * 6) * (1 - 0.4 * t)
        if far_hills: h = h * 0.4 * (1.0 if r > 6000 else 0.0)
        h *= sea if not far_hills else 1.0
        row.append(bm.verts.new((x, y, max(-25.0, h - 30))))
    grid.append(row)
for j in range(nR):
    for i in range(nA):
        bm.faces.new((grid[j][i], grid[j][(i + 1) % nA], grid[j + 1][(i + 1) % nA], grid[j + 1][i]))
mme = bpy.data.meshes.new('far_mountains'); bm.to_mesh(mme); bm.free()
for p in mme.polygons: p.use_smooth = True
mo = bpy.data.objects.new('far_mountains', mme); scn.collection.objects.link(mo)
mmat = bpy.data.materials.new('far_forest'); mmat.use_nodes = True; mnt = mmat.node_tree; mb = mnt.nodes['Principled BSDF']
fn = mnt.nodes.new('ShaderNodeTexNoise'); fn.inputs['Scale'].default_value = 0.02; mnt.links.new(mnt.nodes.new('ShaderNodeTexCoord').outputs['Object'], fn.inputs['Vector'])
fr_ = mnt.nodes.new('ShaderNodeValToRGB'); fr_.color_ramp.elements[0].color = (0.035, 0.05, 0.025, 1); fr_.color_ramp.elements[1].color = (0.09, 0.1, 0.05, 1)
mnt.links.new(fn.outputs['Fac'], fr_.inputs['Fac']); mnt.links.new(fr_.outputs['Color'], mb.inputs['Base Color']); mb.inputs['Roughness'].default_value = 0.95
mme.materials.append(mmat)
# town lights strung along the far shore toward the sun
lm = bpy.data.materials.new('town_light'); lm.use_nodes = True; lnt = lm.node_tree; lnt.nodes.clear(); le = lnt.nodes.new('ShaderNodeEmission'); le.inputs['Color'].default_value = (1.0, 0.7, 0.35, 1); le.inputs['Strength'].default_value = 40.0
lo = lnt.nodes.new('ShaderNodeOutputMaterial'); lnt.links.new(le.outputs[0], lo.inputs['Surface'])
bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=1.6); lamp_proto = bpy.context.active_object; lamp_proto.data.materials.append(lm); lamp_proto.visible_shadow = False
lp = []
sun_az = math.atan2(sun_dir.x, sun_dir.y)
for k in range(700):
    a = sun_az + math.radians(-28 + rr_.random() * 40); r = 3700 + rr_.random() * 2200
    x = cx + math.sin(a) * r; y = cy + math.cos(a) * r; lp.append((x, y, 8 + rr_.random() ** 2 * 140, 0.0, 0.6 + rr_.random() * 0.8))
lc = bpy.data.collections.new('town_lights_proto'); lc.objects.link(lamp_proto)
for c_ in list(lamp_proto.users_collection):
    if c_ is not lc: c_.objects.unlink(lamp_proto)
scatter_points('town_lights', lc, lp)
sun = bpy.data.lights.new('sun', 'SUN'); sun.energy = 5.0; sun.angle = math.radians(0.6); sun.color = (1.0, 0.55, 0.28)
so = bpy.data.objects.new('sun', sun); scn.collection.objects.link(so)
so.rotation_euler = (-sun_dir).to_track_quat('-Z', 'Y').to_euler()
T['sun_px'] = [bu, bv, W, H]
mark('sky')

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

# ---------------------------------------------------------------- 1. preview from the driver's view
cam = bpy.data.cameras.new('cam'); cam.lens = 24; co = bpy.data.objects.new('cam', cam); scn.collection.objects.link(co); scn.camera = co
co.location = Vector(S['cam']['pos']); co.rotation_euler = (Vector(S['cam']['look']) - co.location).to_track_quat('-Z', 'Y').to_euler()
scn.render.resolution_x, scn.render.resolution_y = (1920, 1080) if HERO else (1280, 720)
scn.render.image_settings.file_format = 'JPEG'; scn.render.image_settings.quality = 92
scn.render.filepath = os.path.join(OUT, 'preview.jpg')
bpy.ops.render.render(write_still=True)
mark('preview_render')

if HERO:
    T['hero'] = True; json.dump(T, open(os.path.join(OUT, 'timing.json'), 'w'), indent=1); print('DONE hero', flush=True); sys.exit(0)
# ---------------------------------------------------------------- 2. bake the light into lightmaps (terrain and road)
scn.cycles.samples = max(32, SAMPLES // 2)
scn.render.bake.use_pass_direct = True; scn.render.bake.use_pass_indirect = True; scn.render.bake.use_pass_color = False
scn.render.bake.margin = 4
# the ground is baked with the road taken away, so the light under the road is the light on the road
# (rails, palms and the car's surroundings still cast their shadows there); the game uses it for both
road.hide_render = True
for o in car_objs: o.hide_render = True
im = bpy.data.images.new('lm_terrain', LMPX, LMPX, float_buffer=True)
for mat in terrain.data.materials:
    n = mat.node_tree.nodes.new('ShaderNodeTexImage'); n.image = im; mat.node_tree.nodes.active = n
bpy.ops.object.select_all(action='DESELECT'); terrain.select_set(True); bpy.context.view_layer.objects.active = terrain
bpy.ops.object.bake(type='DIFFUSE')
road.hide_render = False
im.filepath_raw = os.path.join(OUT, 'lightmap_terrain.exr'); im.file_format = 'OPEN_EXR'; im.save()
# for the game: 1024 px Radiance HDR (three.js reads it with RGBELoader) and a PNG preview
gm = im.copy(); gm.scale(1024, 1024)
gm.filepath_raw = os.path.join(OUT, 'lightmap_game.hdr'); gm.file_format = 'HDR'; gm.save()
pv = im.copy(); pv.scale(1024, 1024); pv.filepath_raw = os.path.join(OUT, 'lightmap_terrain_preview.png'); pv.file_format = 'PNG'; pv.save()
json.dump({'box': S['box'], 'section': [S['S0'], S['S1']], 'uv': 'u=(x-x0)/(x1-x0), v=(y-y0)/(y1-y0), map metres'}, open(os.path.join(OUT, 'lightmap_game.json'), 'w'))
mark('bake_terrain')

T['samples'] = SAMPLES; T['lightmap_px'] = LMPX; T['section'] = [S['S0'], S['S1']]; T['scatter'] = len(S['items'])
json.dump(T, open(os.path.join(OUT, 'timing.json'), 'w'), indent=1)
print('DONE', json.dumps(T), flush=True)
