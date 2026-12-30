# blender -b --python preview.py -- NAME GLB OUT : what a model holds (bones, actions, size) and five frames of its motion
import bpy,sys,math,mathutils
n,g,o=sys.argv[sys.argv.index('--')+1:]
bpy.ops.wm.read_factory_settings(use_empty=True); S=bpy.context.scene; bpy.ops.import_scene.gltf(filepath=g)
M=[x for x in S.objects if x.type=='MESH' and not x.name.startswith('Icosphere')]; A=[x for x in S.objects if x.type=='ARMATURE']
print('CAST',n,'meshes',[(m.name,len(m.data.polygons)) for m in M][:12]); 
for a in A: print('CAST',n,'arm',a.name,len(a.data.bones),'|',' '.join(b.name for b in a.data.bones)[:1500])
for a in bpy.data.actions: print('CAST',n,'action',a.name,[round(v) for v in a.frame_range])
R=[a.frame_range for a in bpy.data.actions] or [(1,1)]; f0,f1=int(R[0][0]),int(max(r[1] for r in R))
def bb():
    d=bpy.context.evaluated_depsgraph_get(); P=[]
    for m in M:
        e=m.evaluated_get(d); me=e.to_mesh(); st=max(1,len(me.vertices)//3000); P+=[e.matrix_world@me.vertices[i].co for i in range(0,len(me.vertices),st)]; e.to_mesh_clear()
    return [min(p[i] for p in P) for i in range(3)],[max(p[i] for p in P) for i in range(3)]
S.frame_set(f0); lo,hi=bb(); S.frame_set((f0+f1)//2); l2,h2=bb(); lo=[min(a,b) for a,b in zip(lo,l2)]; hi=[max(a,b) for a,b in zip(hi,h2)]; print('CAST',n,'box',[round(v,2) for v in lo],[round(v,2) for v in hi])
c=mathutils.Vector([(a+b)/2 for a,b in zip(lo,hi)]); r=max(b-a for a,b in zip(lo,hi))
w=bpy.data.worlds.new('w'); S.world=w; w.use_nodes=True; w.node_tree.nodes['Background'].inputs[0].default_value=(.5,.55,.65,1); w.node_tree.nodes['Background'].inputs[1].default_value=.7
s=bpy.data.objects.new('s',bpy.data.lights.new('s','SUN')); s.data.energy=4; s.rotation_euler=(.9,.2,.8); S.collection.objects.link(s)
k=bpy.data.objects.new('c',bpy.data.cameras.new('c')); S.collection.objects.link(k); S.camera=k; k.data.lens=50; k.data.clip_end=r*50; k.data.clip_start=r*.01
S.render.engine='CYCLES'; S.cycles.samples=16; S.cycles.use_denoising=True; S.render.resolution_x=460; S.render.resolution_y=420
for i in range(5):
    S.frame_set(int(f0+(f1-f0)*i/5)); an=math.radians([-60,-20,35,-60,160][i]); d=mathutils.Vector((math.sin(an),-math.cos(an),.22)); k.location=c+d*r*1.75; k.rotation_euler=(c-k.location).to_track_quat('-Z','Y').to_euler()
    S.render.filepath=f'{o}/{n}-{i}.png'; bpy.ops.render.render(write_still=True)

if n in('hero','manrig','pants'):
    k.data.type='ORTHO'; k.data.ortho_scale=r*1.05; S.render.resolution_x=S.render.resolution_y=1100; S.cycles.samples=24; print('CAST',n,'ortho centre',[round(v,3) for v in c],'scale',round(r*1.05,3))
    for i,an in enumerate((0,90)): a=math.radians(an); d=mathutils.Vector((math.sin(a),-math.cos(a),0)); k.location=c+d*r*2; k.rotation_euler=(c-k.location).to_track_quat('-Z','Y').to_euler(); S.render.filepath=f'{o}/big-{n}-{i}.png'; bpy.ops.render.render(write_still=True)
