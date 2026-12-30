# blender -b --python street.py -- ASSETS OUT : the free city scenes by daylight, seen from the pavement and from above
import bpy,sys,math,numpy as np
from mathutils import Vector as V
A,O=sys.argv[sys.argv.index('--')+1:]
def go(n,hide,views,scale=1):
    bpy.ops.wm.read_factory_settings(use_empty=True); S=bpy.context.scene; bpy.ops.import_scene.gltf(filepath=f'{A}/{n}.glb'); bpy.context.view_layer.update()
    for o in list(S.objects):
        if o.type!='MESH': continue
        bb=[o.matrix_world@V(b) for b in o.bound_box]; lo=[min(b[i] for b in bb) for i in range(3)]; hi=[max(b[i] for b in bb) for i in range(3)]; m=o.data.materials[0] if o.data.materials else None; em=''
        if m and m.use_nodes: em=','.join(sorted(x.type for x in m.node_tree.nodes))
        print('OBJ',n,o.name[:50],len(o.data.polygons),[round(x,1) for x in lo],[round(x,1) for x in hi],em[:120])
        if hide(o,lo,hi): o.hide_render=True; print('  hidden')
    w=bpy.data.worlds.new('w'); S.world=w; w.use_nodes=True; T=w.node_tree; en=T.nodes.new('ShaderNodeTexEnvironment'); en.image=bpy.data.images.load(A+'/hdr/kloofendal_43d_clear_puresky.hdr'); T.links.new(en.outputs[0],T.nodes['Background'].inputs[0]); T.nodes['Background'].inputs[1].default_value=.7
    c=bpy.data.objects.new('c',bpy.data.cameras.new('c')); S.collection.objects.link(c); S.camera=c; c.data.clip_end=1e6; S.render.engine='CYCLES'; S.cycles.samples=24; S.cycles.use_denoising=True; S.render.resolution_x=960; S.render.resolution_y=402; S.view_settings.view_transform='AgX'; S.render.image_settings.file_format='JPEG'
    for i,(p,l,f) in enumerate(views): c.location=p; c.data.clip_start=.05 if n!='block' else 5; c.rotation_euler=(V(l)-V(p)).to_track_quat('-Z','Y').to_euler(); c.data.lens=f; S.render.filepath=f'{O}/{n}-{i}.jpg'; bpy.ops.render.render(write_still=True)
big=lambda o,lo,hi: hi[0]-lo[0]>150 and hi[2]-lo[2]>40
P=[((0,0,1.7),(math.sin(math.radians(a))*10,math.cos(math.radians(a))*10,3),22) for a in(0,60,120,180,240,300)]
go('postwar',big,[((0,-60,60),(10,9,0),28)]+P+[((10,20,1.7),(10,60,5),24),((10,-15,1.7),(10,30,4),24)])
go('block',lambda *a:False,[((-6000,-45000,14000),(-6000,-15000,0),28),((-6000,-22000,200),(-6000,-10000,1500),24),((-12000,-15000,200),(0,-14000,1500),24)])
go('deadend',lambda *a:False,[((0,-300,250),(0,-60,40),28),((0,-60,5),(0,60,30),20),((0,40,5),(0,-150,30),20)])
go('far',lambda *a:False,[((-210,-80,60),(-210,200,20),28),((-210,60,2),(-210,300,25),24),((-120,200,2),(-300,205,25),24)])
