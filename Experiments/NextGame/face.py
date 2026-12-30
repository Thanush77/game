# His skin picture and the shape under it, to work on them outside Blender. blender -b --python face.py -- ASSETS OUT
import bpy,sys,numpy as np
A,O=sys.argv[sys.argv.index('--')+1:]
bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.gltf(filepath=A+'/hero.glb'); bpy.context.view_layer.update()
P=[];U=[];n=0
for o in bpy.data.objects:
    if o.type!='MESH' or not o.data.materials or not o.data.materials[0].name.startswith('Material__172'): continue
    me=o.data; me.calc_loop_triangles(); co=np.empty(len(me.vertices)*3,np.float32); me.vertices.foreach_get('co',co); w=np.array(o.matrix_world); co=co.reshape(-1,3)@w[:3,:3].T+w[:3,3]; uv=np.empty(len(me.loops)*2,np.float32); me.uv_layers[0].data.foreach_get('uv',uv); uv=uv.reshape(-1,2); lv=np.empty(len(me.loops),np.int32); me.loops.foreach_get('vertex_index',lv); lt=np.empty(len(me.loop_triangles)*3,np.int32); me.loop_triangles.foreach_get('loops',lt); P.append(co[lv[lt]].reshape(-1,3,3)); U.append(uv[lt].reshape(-1,3,2)); m=me.materials[0]; print(o.name,len(lt)//3)
P=np.concatenate(P); P[...,0]+=577.051; np.savez_compressed(O+'/face.npz',p=P*.01,uv=np.concatenate(U))
for x in m.node_tree.nodes:
    if x.type=='TEX_IMAGE': print(x.image.name,x.image.size[:],[l.to_socket.name for l in x.outputs[0].links]); x.image.filepath_raw=f'{O}/{x.image.name}.png'; x.image.file_format='PNG'; x.image.save()
