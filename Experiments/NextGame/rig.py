# Makes the hero: joints for the free "Man base mesh" (BlakkMato, CC BY), trousers from "Male apparel pack" (assetfactory, CC BY), boots and wraps of our own. blender -b --python rig.py -- ASSETS OUT
import bpy,sys,math,numpy as np
from mathutils import Vector as V,Matrix as M
from mathutils.kdtree import KDTree
A,O=sys.argv[sys.argv.index('--')+1:]
bpy.ops.wm.read_factory_settings(use_empty=True); S=bpy.context.scene; S.render.fps=30
bpy.ops.import_scene.gltf(filepath=A+'/solus.glb'); print('SOLUS',[(a.name,[round(x) for x in a.frame_range]) for a in bpy.data.actions]); sa=next(o for o in S.objects if o.type=='ARMATURE'); print('SOLUS bones',[b.name for b in sa.data.bones]); bpy.ops.wm.read_factory_settings(use_empty=True); S=bpy.context.scene
def imp(p): old=set(bpy.data.objects); bpy.ops.import_scene.gltf(filepath=p); return [o for o in bpy.data.objects if o not in old]
def bake(o): o.data=o.data.copy(); o.data.transform(o.matrix_world); o.parent=None; o.matrix_world=M()
N=imp(A+'/hero.glb'); bpy.context.view_layer.update(); H=[o for o in N if o.type=='MESH' and not o.name.startswith('Ico')]
for o in H: bake(o)
T=M.Translation((577.051,0,0))
for o in H: o.data.transform(T); o.data.transform(M.Scale(.01,4))
for o in N:
    if o not in H: bpy.data.objects.remove(o)
def co(o): p=np.empty(len(o.data.vertices)*3,np.float32); o.data.vertices.foreach_get('co',p); return p.reshape(-1,3)
for o in H: p=co(o); print('PIECE',o.name,o.data.materials[0].name if o.data.materials else '',len(p),p.min(0).round(3),p.max(0).round(3))
bpy.ops.object.select_all(action='DESELECT')
for o in H: o.select_set(True)
bpy.context.view_layer.objects.active=H[0]; bpy.ops.object.join(); B=bpy.context.object; B.name='body'
bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT'); bpy.ops.mesh.remove_doubles(threshold=.0002); bpy.ops.object.mode_set(mode='OBJECT'); P=co(B); print('BODY',len(P),P.min(0),P.max(0))
cm=lambda x,y,z:V((x/100,y/100,z/100))
J=dict(Hips=cm(0,4,97),Spine=cm(0,4.5,106),Spine1=cm(0,5.5,117),Spine2=cm(0,7,130),Neck=cm(0,9,155),Head=cm(0,6,165),HeadTop=cm(0,4,188))
L=dict(Shoulder=cm(4,8,150),Arm=cm(20,9.6,148.5),ForeArm=cm(44.3,9.4,133.6),Hand=cm(63.4,7,122.6),UpLeg=cm(9.6,3.2,93),Leg=cm(13.4,4.5,53),Foot=cm(15.4,10.5,12),ToeBase=cm(16.5,-1,4.5),ToeEnd=cm(17,-8,3.5))
hd=(cm(78.9,0,112)-cm(63.4,0,122.6)).normalized(); tips=dict(Index=3.2,Middle=8.4,Ring=11.8,Pinky=15.0); kn=dict(Index=4.0,Middle=6.8,Ring=9.4,Pinky=11.7); ln=dict(Index=17.6,Middle=18.8,Ring=17.8,Pinky=15.6)
kd=KDTree(len(P)); [kd.insert(p,i) for i,p in enumerate(P)]; kd.balance()
def snap(p,r,n=3):
    for _ in range(n):
        q=[c for c,_,_ in kd.find_range(p,r)]
        if len(q)>5: lo=[min(c[i] for c in q) for i in range(3)]; hi=[max(c[i] for c in q) for i in range(3)]; p=V([(a+b)/2 for a,b in zip(lo,hi)])*.6+p*.4
    return p
w0=L['Hand']
for f in kn:
    a=w0+hd*.092; a.y=kn[f]/100; b=w0+hd*(ln[f]/100); b.y=tips[f]/100
    for i in range(4): L[f'Hand{f}{i+1}']=snap(a+(b-a)*(i/3*(1 if i<3 else .97)),.011) if i<3 else a+(b-a)
a=w0+hd*.035+V((0,-.022,0)); b=w0+hd*.10+V((0,-.075,-.006))
for i in range(4): L[f'HandThumb{i+1}']=snap(a+(b-a)*(i/3),.013) if 0<i<3 else a+(b-a)*(i/3)
print('JOINTS',{k:[round(x*100,1) for x in v] for k,v in L.items()})
am=bpy.data.armatures.new('rig'); R=bpy.data.objects.new('rig',am); S.collection.objects.link(R); bpy.context.view_layer.objects.active=R; bpy.ops.object.mode_set(mode='EDIT'); E=am.edit_bones
def bone(n,h,t,p): b=E.new(n); b.head=h; b.tail=t; b.parent=E[p] if p else None; return b
ch=['Hips','Spine','Spine1','Spine2','Neck','Head','HeadTop']
for i in range(6): bone(ch[i],J[ch[i]],J[ch[i+1]],ch[i-1] if i else None)
for sd,sx in(('Left',1),('Right',-1)):
    m=lambda v:V((v.x*sx,v.y,v.z))
    bone(sd+'Shoulder',m(L['Shoulder']),m(L['Arm']),'Spine2'); bone(sd+'Arm',m(L['Arm']),m(L['ForeArm']),sd+'Shoulder'); bone(sd+'ForeArm',m(L['ForeArm']),m(L['Hand']),sd+'Arm'); bone(sd+'Hand',m(L['Hand']),m(L['HandMiddle1']),sd+'ForeArm')
    for f in list(kn)+['Thumb']:
        for i in(1,2,3): bone(f'{sd}Hand{f}{i}',m(L[f'Hand{f}{i}']),m(L[f'Hand{f}{i+1}']),f'{sd}Hand{f}{i-1}' if i>1 else sd+'Hand')
    bone(sd+'UpLeg',m(L['UpLeg']),m(L['Leg']),'Hips'); bone(sd+'Leg',m(L['Leg']),m(L['Foot']),sd+'UpLeg'); bone(sd+'Foot',m(L['Foot']),m(L['ToeBase']),sd+'Leg'); bone(sd+'ToeBase',m(L['ToeBase']),m(L['ToeEnd']),sd+'Foot')
bpy.ops.object.mode_set(mode='OBJECT')
# weights: heat from a closed copy of the body, carried over to every piece by the nearest point
Cp=B.copy(); Cp.data=B.data.copy(); S.collection.objects.link(Cp); bpy.ops.object.select_all(action='DESELECT'); Cp.select_set(True); bpy.context.view_layer.objects.active=Cp
rm=Cp.modifiers.new('r','REMESH'); rm.mode='VOXEL'; rm.voxel_size=.007; bpy.ops.object.modifier_apply(modifier='r'); print('closed copy',len(Cp.data.vertices))
R.select_set(True); bpy.context.view_layer.objects.active=R; print('heat',bpy.ops.object.parent_set(type='ARMATURE_AUTO'))
q=np.zeros((len(Cp.data.vertices),len(am.bones)),np.float32); names=[b.name for b in am.bones]; gi={g.index:names.index(g.name) for g in Cp.vertex_groups if g.name in names}
for v in Cp.data.vertices:
    for g in v.groups:
        if g.group in gi: q[v.index,gi[g.group]]=g.weight
Q=co(Cp); hit=q.sum(1)>.01; print('weighted share',hit.mean()); 
seg=np.array([(list(b.head_local),list(b.tail_local)) for b in am.bones],np.float32)
if hit.mean()<.9:      # no heat: distance to the bones instead
    a,b=seg[:,0],seg[:,1]; d=np.empty_like(q)
    for i in range(len(a)): u=b[i]-a[i]; s=np.clip(((Q-a[i])@u)/(u@u),0,1)[:,None]; d[:,i]=np.linalg.norm(Q-(a[i]+s*u),axis=1)
    d/=np.array([.17 if n in('Hips','Spine','Spine1','Spine2') else .09 if 'UpLeg' in n else .1 if n=='Head' else .055 if 'Leg' in n or 'Arm' in n else .05 if 'Neck' in n or 'Shoulder' in n else .02 for n in names]); q=1/(d+.05)**7; hit[:]=True
q[~hit]=0; good=np.where(hit)[0]; kq=KDTree(len(good)); [kq.insert(Q[i],int(i)) for i in good]; kq.balance()
def weigh(o,only=None,smooth=1):
    p=co(o); W=np.zeros((len(p),len(names)),np.float32)
    for i,x in enumerate(p):
        for c,j,dd in kq.find_n(x,6 if smooth else 1): W[i]+=q[j]/(dd+.002)
    if only is not None: W*=only
    hz=p[:,2]; k=np.clip((hz-1.62)/.03,0,1)*(np.abs(p[:,0])<.14); W/=W.sum(1,keepdims=True)+1e-9; hI=names.index('Head'); W*=(1-k)[:,None]; W[:,hI]+=k
    top=np.sort(W,1)[:,-4:-3]; W=np.where(W>=top,W,0); W/=W.sum(1,keepdims=True)+1e-9; o.vertex_groups.clear()
    for j,n in enumerate(names):
        g=o.vertex_groups.new(name=n); I=np.where(W[:,j]>.004)[0]
        for i in I: g.add([int(i)],float(W[i,j]),'REPLACE')
    for m in list(o.modifiers): o.modifiers.remove(m)
    m=o.modifiers.new('rig','ARMATURE'); m.object=R; m.use_deform_preserve_volume=True; o.parent=R
bpy.data.objects.remove(Cp); weigh(B)
# trousers: the first pair of the pack, drawn onto his legs height by height
N=imp(A+'/pants.glb'); bpy.context.view_layer.update(); PM=[o for o in N if o.type=='MESH']; K=[]
for o in PM: bake(o); p=co(o); (K.append(o) if p[:,0].mean()<-2 else bpy.data.objects.remove(o))
for o in N:
    try:
        if o not in K: bpy.data.objects.remove(o)
    except ReferenceError: pass
bpy.ops.object.select_all(action='DESELECT')
for o in K: o.select_set(True)
bpy.context.view_layer.objects.active=K[0]; bpy.ops.object.join(); G=bpy.context.object; G.name='trousers'; p=co(G); print('TROUSERS',len(p),p.min(0),p.max(0)); cx=np.median(p[:,0]); cx=(p[:,0].min()+p[:,0].max())/2; p[:,0]-=cx; z=p[:,2]; z1=z.max(); z0=z.min(); 
mid=np.abs(p[:,0])<.06; zc=[h for h in np.linspace(z0,z1,120) if (mid&(np.abs(z-h)<.05)).sum()>0]; crotch=min(h for h in zc if h>z0+(z1-z0)*.5); print('crotch at',(crotch-z0)/(z1-z0)); nz=np.where(z>=crotch,.862+(z-crotch)/(z1-crotch)*(1.045-.862),.095+(z-z0)/(crotch-z0)*(.862-.095)); body=P
def slicebox(pt,zz,h,side,dz): k=(np.abs(zz-h)<dz)&((pt[:,0]*side>.002) if side else True)&(np.abs(pt[:,0])<(.30 if pt is body else 9)); a=pt[k]; return (a[:,0].min(),a[:,0].max(),a[:,1].min(),a[:,1].max()) if len(a)>3 else None
new=p.copy(); new[:,2]=nz; hs=np.linspace(.08,1.05,60)
for side in(1,-1):
    tb=[];tp=[]
    for h in hs: tb.append(slicebox(body,body[:,2],h,side,.012) or (0,0,0,0)); tp.append(slicebox(new,nz,h,side,.014) or tb[-1])
    tb=np.array(tb);tp=np.array(tp); I=p[:,0]*side>=0
    f=lambda t,c: np.interp(nz[I],hs,t[:,c]); bc=(f(tb,0)+f(tb,1))/2; bw=(f(tb,1)-f(tb,0))/2; pc=(f(tp,0)+f(tp,1))/2; pw=(f(tp,1)-f(tp,0))/2+1e-6; by=(f(tb,2)+f(tb,3))/2; bh=(f(tb,3)-f(tb,2))/2; py=(f(tp,2)+f(tp,3))/2; ph=(f(tp,3)-f(tp,2))/2+1e-6; ez=np.interp(nz[I],[.08,.2,.5,.86,1.0,1.05],[.022,.02,.016,.012,.008,.006]); up=np.clip((nz[I]-.84)/.04,0,1)
    xl=bc+(p[I,0]-pc)*(bw+ez)/pw; xu=p[I,0]/(np.abs(f(tp,1) if side>0 else f(tp,0))+1e-6)*(np.abs(f(tb,1) if side>0 else f(tb,0))+ez); new[I,0]=xl*(1-up)+xu*up; new[I,1]=by+(p[I,1]-py)*(bh+ez)/ph
G.data.vertices.foreach_set('co',new.astype(np.float32).ravel()); G.data.update(); legs=np.array([1.0 if ('Leg' in n or n in('Hips','Spine')) else 0 for n in names],np.float32); weigh(G,legs)
# boots: his own feet, thicker, with a sole
import bmesh
def part(name,keep,grow,vox=None):
    o=B.copy(); o.data=B.data.copy(); o.name=name; S.collection.objects.link(o); o.modifiers.clear(); bm=bmesh.new(); bm.from_mesh(o.data); bmesh.ops.delete(bm,geom=[v for v in bm.verts if not keep(v.co)],context='VERTS'); bm.to_mesh(o.data); bm.free(); o.data.update(); bpy.ops.object.select_all(action='DESELECT'); o.select_set(True); bpy.context.view_layer.objects.active=o
    for kind,kw in(('SOLIDIFY',dict(thickness=grow*2,offset=0)),('REMESH',dict(mode='VOXEL',voxel_size=vox or .006)),('SMOOTH',dict(factor=.6,iterations=9))): m=o.modifiers.new('m',kind); [setattr(m,k,v) for k,v in kw.items()]; bpy.ops.object.modifier_apply(modifier='m')
    o.data.polygons.foreach_set('use_smooth',[True]*len(o.data.polygons)); return o
bt=part('boots',lambda c:c.z<.25,.011); q3=co(bt); lo=q3[:,2]<.022; q3[lo,2]=np.minimum(q3[lo,2],.0)*0-.012+.0; bt.data.vertices.foreach_set('co',q3.ravel()); bt.data.update(); weigh(bt)
wr=part('wraps',lambda c:.50<abs(c.x)<.735 and c.z>1.0,.0018,.004); weigh(wr)
def mt(n,col,ro,met=0,bump=None):
    m=bpy.data.materials.new(n); m.use_nodes=True; T=m.node_tree; Pn=T.nodes['Principled BSDF']; Pn.inputs['Base Color'].default_value=(*col,1); Pn.inputs['Roughness'].default_value=ro; Pn.inputs['Metallic'].default_value=met
    if bump: tc=T.nodes.new('ShaderNodeTexCoord'); nt=T.nodes.new(bump[0]); nt.inputs['Scale'].default_value=bump[1]; T.links.new(tc.outputs['Object'],nt.inputs[0]); b=T.nodes.new('ShaderNodeBump'); b.inputs['Strength'].default_value=bump[2]; b.inputs['Distance'].default_value=.002; T.links.new(nt.outputs[0],b.inputs['Height']); T.links.new(b.outputs[0],Pn.inputs['Normal'])
    return m
for o,m in((bt,mt('bootleather',(.012,.011,.010),.28,0,('ShaderNodeTexNoise',90,.5))),(wr,mt('wrap',(.02,.02,.022),.6,0,('ShaderNodeTexWave',42,.9)))): o.data.materials.clear(); o.data.materials.append(m)
# what the clothes hide goes away, so that nothing pokes through
bm=bmesh.new(); bm.from_mesh(B.data); bmesh.ops.delete(bm,geom=[v for v in bm.verts if v.co.z<.985 and abs(v.co.x)<.32],context='VERTS'); bm.to_mesh(B.data); bm.free(); B.data.update()
B.data.polygons.foreach_set('use_smooth',[True]*len(B.data.polygons)); G.data.polygons.foreach_set('use_smooth',[True]*len(G.data.polygons))
for s in B.material_slots:
    Pn=next((n for n in s.material.node_tree.nodes if n.type=='BSDF_PRINCIPLED'),None)
    if Pn: print('MAT',s.material.name,'alpha',s.material.blend_method,[(l.to_socket.name,l.from_node.type) for l in s.material.node_tree.links if l.to_node==Pn])
bpy.ops.wm.save_as_mainfile(filepath=A+'/hero.blend')
# ---- a look at him
w=bpy.data.worlds.new('w'); S.world=w; w.use_nodes=True; w.node_tree.nodes['Background'].inputs[0].default_value=(.10,.13,.2,1); w.node_tree.nodes['Background'].inputs[1].default_value=.6
def ar(l,c,e,s): x=bpy.data.lights.new('a','AREA'); x.color=c; x.energy=e; x.size=s; o=bpy.data.objects.new('a',x); S.collection.objects.link(o); o.location=l; o.rotation_euler=(V(l)-V((0,0,1.2))).to_track_quat('Z','Y').to_euler()
ar((-2,-2.6,2.6),(1,.85,.7),120,1); ar((2.4,1.6,2.4),(.2,.6,1),260,1); ar((-2.4,1.8,1.6),(1,.15,.5),200,1)
cam=bpy.data.objects.new('c',bpy.data.cameras.new('c')); S.collection.objects.link(cam); S.camera=cam; S.render.engine='CYCLES'; S.cycles.samples=40; S.cycles.use_denoising=True; S.view_settings.view_transform='AgX'
def shot(n,p,a,l,W=800,Hh=1000): cam.location=p; cam.rotation_euler=(V(a)-V(p)).to_track_quat('-Z','Y').to_euler(); cam.data.lens=l; S.render.resolution_x=W; S.render.resolution_y=Hh; S.render.image_settings.file_format='JPEG'; S.render.filepath=f'{O}/{n}.jpg'; bpy.ops.render.render(write_still=True)
shot('rest',(1.6,-4.2,1.3),(0,0,.98),45); shot('face',(.35,-.95,1.72),(0,0,1.70),50,1000,800)
import math
def turn(n,ax,d): b=R.pose.bones[n]; b.rotation_mode='QUATERNION'; ml=b.bone.matrix_local.to_3x3(); from mathutils import Quaternion; b.rotation_quaternion=Quaternion(ml.inverted()@V(ax),math.radians(d))@b.rotation_quaternion
for s,x in(('Left',1),('Right',-1)):
    turn(s+'Arm',(0,1,0),x*35); turn(s+'ForeArm',(1,0,0),-70); turn(s+'UpLeg',(1,0,0),-55 if x>0 else 15); turn(s+'Leg',(1,0,0),60)
    for f in('Index','Middle','Ring','Pinky'):
        for i in(1,2,3): turn(f'{s}Hand{f}{i}',(0,1,0),x*65)
turn('Spine1',(0,0,1),25); turn('Head',(0,0,1),-20)
shot('pose',(1.6,-4.2,1.3),(0,0,1.0),45); shot('pose2',(-2.6,2.8,1.5),(0,0,1.05),45)
