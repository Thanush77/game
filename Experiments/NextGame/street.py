# blender -b --python street.py -- ASSETS OUT : the free city scenes by daylight, seen from the pavement and from above
import bpy,sys,math,numpy as np
from mathutils import Vector as V
A,O=sys.argv[sys.argv.index('--')+1:]
def go(n,hide,views,scale=1):
    bpy.ops.wm.read_factory_settings(use_empty=True); S=bpy.context.scene; bpy.ops.import_scene.gltf(filepath=f'{A}/{n}.glb'); r=bpy.data.objects.new('r',None); S.collection.objects.link(r)
    for o in S.objects:
        if o.parent is None and o!=r: o.parent=r
    r.scale=(scale,)*3; bpy.context.view_layer.update()
    for o in list(S.objects):
        if o.type!='MESH': continue
        bb=[o.matrix_world@V(b) for b in o.bound_box]; lo=[min(b[i] for b in bb) for i in range(3)]; hi=[max(b[i] for b in bb) for i in range(3)]; m=o.data.materials[0] if o.data.materials else None; em=''
        if m and m.use_nodes: em=','.join(sorted(x.type for x in m.node_tree.nodes))
        print('OBJ',n,o.name[:50],len(o.data.polygons),[round(x,1) for x in lo],[round(x,1) for x in hi],em[:120])
        if hide(o,lo,hi): o.hide_render=True; print('  hidden')
    w=bpy.data.worlds.new('w'); S.world=w; w.use_nodes=True; T=w.node_tree; en=T.nodes.new('ShaderNodeTexEnvironment'); en.image=bpy.data.images.load(A+'/hdr/kloofendal_43d_clear_puresky.hdr'); T.links.new(en.outputs[0],T.nodes['Background'].inputs[0]); T.nodes['Background'].inputs[1].default_value=.7
    c=bpy.data.objects.new('c',bpy.data.cameras.new('c')); S.collection.objects.link(c); S.camera=c; c.data.clip_end=1e6; S.render.engine='CYCLES'; S.cycles.samples=24; S.cycles.use_denoising=True; S.render.resolution_x=960; S.render.resolution_y=402; S.view_settings.view_transform='AgX'; S.view_settings.exposure=.6; sl=bpy.data.objects.new('sun',bpy.data.lights.new('sun','SUN')); S.collection.objects.link(sl); sl.data.energy=6; sl.data.angle=.009; sl.data.color=(1,.92,.80); sl.rotation_euler=(math.radians(50),0,math.radians(150)); S.render.image_settings.file_format='JPEG'
    for i,(p,l,f) in enumerate(views): c.data.type='PERSP' if f>0 else 'ORTHO'; c.data.ortho_scale=abs(f); S.render.resolution_y=402 if f>0 else 900; c.location=p; c.data.clip_start=.05 if n!='block' else 5; c.rotation_euler=(V(l)-V(p)).to_track_quat('-Z','Y').to_euler(); c.data.lens=max(1,f); S.render.filepath=f'{O}/{n}-{i}.jpg'; bpy.ops.render.render(write_still=True)

E=[((-60,-155,400),(-60,-154.9,0),-460),((-60,-200,200),(-60,-199.9,0),-120)]
for x,y in((-60,-215),(-20,-200),(-100,-200),(-150,-120),(20,-120),(60,-60)):
    for a in(0,90,180,270): E.append(((x,y,1.8),(x+math.sin(math.radians(a))*50,y+math.cos(math.radians(a))*50,9),22))
go('block',lambda *a:False,E,.01)
