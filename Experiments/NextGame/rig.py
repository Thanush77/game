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
KEEP=[]
for o in list(H):
    if o.data.materials[0].name.startswith(('Material__26','Material__40','pant')): bpy.data.objects.remove(o)
    else: KEEP.append(o)
H=KEEP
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
    for h in hs: tb.append(slicebox(body,body[:,2],h,side,.03) or (0,0,0,0)); tp.append(slicebox(new,nz,h,side,.03) or tb[-1])
    sm=lambda a:np.stack([np.convolve(np.pad(a[:,c],6,'edge'),np.hanning(13)/np.hanning(13).sum(),'valid') for c in range(a.shape[1])],1); tb=sm(np.array(tb,float));tp=sm(np.array(tp,float)); I=p[:,0]*side>=0
    f=lambda t,c: np.interp(nz[I],hs,t[:,c]); bc=(f(tb,0)+f(tb,1))/2; bw=(f(tb,1)-f(tb,0))/2; pc=(f(tp,0)+f(tp,1))/2; pw=(f(tp,1)-f(tp,0))/2+1e-6; by=(f(tb,2)+f(tb,3))/2; bh=(f(tb,3)-f(tb,2))/2; py=(f(tp,2)+f(tp,3))/2; ph=(f(tp,3)-f(tp,2))/2+1e-6; ez=np.interp(nz[I],[.08,.2,.5,.86,1.0,1.05],[.030,.026,.022,.016,.012,.009]); up=np.clip((nz[I]-.84)/.04,0,1)
    xl=bc+(p[I,0]-pc)*(bw+ez)/pw; xu=p[I,0]/(np.abs(f(tp,1) if side>0 else f(tp,0))+1e-6)*(np.abs(f(tb,1) if side>0 else f(tb,0))+ez); new[I,0]=xl*(1-up)+xu*up; new[I,1]=by+(p[I,1]-py)*(bh+ez)/ph
G.data.vertices.foreach_set('co',new.astype(np.float32).ravel()); G.data.update(); legs=np.array([1.0 if ('Leg' in n or 'Foot' in n or n in('Hips','Spine')) else 0 for n in names],np.float32); weigh(G,legs); feet=np.array([1.0 if ('Leg' in n or 'Foot' in n or 'Toe' in n) else 0 for n in names],np.float32)
# boots: his own feet, thicker, with a sole
import bmesh
def part(name,keep,grow,vox=None):
    o=B.copy(); o.data=B.data.copy(); o.name=name; S.collection.objects.link(o); o.modifiers.clear(); bpy.ops.object.select_all(action='DESELECT'); o.select_set(True); bpy.context.view_layer.objects.active=o; m=o.modifiers.new('d','SUBSURF'); m.levels=2; bpy.ops.object.modifier_apply(modifier='d'); bm=bmesh.new(); bm.from_mesh(o.data); bmesh.ops.delete(bm,geom=[v for v in bm.verts if not keep(v.co)],context='VERTS'); bm.to_mesh(o.data); bm.free(); o.data.update(); bpy.ops.object.select_all(action='DESELECT'); o.select_set(True); bpy.context.view_layer.objects.active=o
    for kind,kw in(('SOLIDIFY',dict(thickness=grow*2,offset=0)),('REMESH',dict(mode='VOXEL',voxel_size=vox or .006)),('SMOOTH',dict(factor=.6,iterations=9))): m=o.modifiers.new('m',kind); [setattr(m,k,v) for k,v in kw.items()]; bpy.ops.object.modifier_apply(modifier='m')
    o.data.polygons.foreach_set('use_smooth',[True]*len(o.data.polygons)); return o
bt=part('boots',lambda c:c.z<.27,.011); q3=co(bt); k=np.clip((.062-q3[:,2])/.03,0,1); q3[:,2]=q3[:,2]*(1-k)+(-.004)*k; bt.data.vertices.foreach_set('co',q3.ravel()); bt.data.update(); weigh(bt,feet)
wr=part('wraps',lambda c:.47<abs(c.x)<.715 and c.z>1.0,.0045,.005); weigh(wr)
# a close black shirt: his own body, a little further out; the shader cuts sleeves and collar cleanly
ts=B.copy(); ts.data=B.data.copy(); ts.name='shirt'; S.collection.objects.link(ts); ts.modifiers.clear(); bm=bmesh.new(); bm.from_mesh(ts.data); bmesh.ops.delete(bm,geom=[v for v in bm.verts if v.co.z<.96 or v.co.z>1.60 or abs(v.co.x)>.46],context='VERTS'); bm.to_mesh(ts.data); bm.free(); bpy.ops.object.select_all(action='DESELECT'); ts.select_set(True); bpy.context.view_layer.objects.active=ts
for kind,kw in(('SUBSURF',dict(levels=2,render_levels=2)),('SMOOTH',dict(factor=.5,iterations=10)),('DISPLACE',dict(strength=.0075,mid_level=0))): m=ts.modifiers.new('m',kind); [setattr(m,k,v) for k,v in kw.items()]; bpy.ops.object.modifier_apply(modifier='m')
q4=co(ts); from mathutils import noise as NZ; nn=np.empty(len(q4)*3,np.float32); ts.data.vertices.foreach_get('normal',nn); nn=nn.reshape(-1,3); rest4=q4.copy()
for i,p_ in enumerate(q4): lowk=np.clip((1.30-p_[2])/.22,0,1); f1=NZ.noise(V((p_[0]*7+p_[2]*4,p_[1]*7,p_[2]*13)))+.5*NZ.noise(V((p_[0]*15-p_[2]*9,p_[1]*15,p_[2]*24+5))); q4[i]+=nn[i]*(max(-.4,f1)*(.0050+.0085*lowk)+.003*lowk)
ts.data.vertices.foreach_set('co',q4.ravel()); ts.data.update(); q4=rest4; at=ts.data.attributes.new('rest','FLOAT_VECTOR','POINT'); at.data.foreach_set('vector',q4.ravel()); ts.data.polygons.foreach_set('use_smooth',[True]*len(ts.data.polygons)); nl=np.array([0.0 if ('Leg' in n or 'Foot' in n or 'Toe' in n) else 1 for n in names],np.float32); weigh(ts,nl)
# belt
nl2=np.array([1.0 if n in('Hips','Spine') else 0 for n in names],np.float32); be=part('belt',lambda c:.998<c.z<1.052 and abs(c.x)<.25,.019,.005); weigh(be,nl2)
def mt(n,col,ro,met=0,bump=None):
    m=bpy.data.materials.new(n); m.use_nodes=True; T=m.node_tree; Pn=T.nodes['Principled BSDF']; Pn.inputs['Base Color'].default_value=(*col,1); Pn.inputs['Roughness'].default_value=ro; Pn.inputs['Metallic'].default_value=met
    if bump: tc=T.nodes.new('ShaderNodeTexCoord'); nt=T.nodes.new(bump[0]); nt.inputs['Scale'].default_value=bump[1]; T.links.new(tc.outputs['Object'],nt.inputs[0]); b=T.nodes.new('ShaderNodeBump'); b.inputs['Strength'].default_value=bump[2]; b.inputs['Distance'].default_value=.002; T.links.new(nt.outputs[0],b.inputs['Height']); T.links.new(b.outputs[0],Pn.inputs['Normal'])
    return m
for o,m in((bt,mt('bootleather',(.014,.013,.013),.42,0,('ShaderNodeTexNoise',70,.35))),(wr,mt('wrap',(.022,.022,.025),.75,0,('ShaderNodeTexWave',38,.9))),(be,mt('beltleather',(.016,.014,.013),.4,0,('ShaderNodeTexNoise',120,.3)))): o.data.materials.clear(); o.data.materials.append(m)
fm=mt('shirtcloth',(.012,.012,.014),.92,0); T=fm.node_tree; Pn=T.nodes['Principled BSDF']; Pn.inputs['Sheen Weight'].default_value=.12; Pn.inputs['Specular IOR Level'].default_value=.25; NN=T.nodes.new; at=NN('ShaderNodeAttribute'); at.attribute_name='rest'; sp=NN('ShaderNodeSeparateXYZ'); T.links.new(at.outputs['Vector'],sp.inputs[0])
def mth(op,a,b,c=None):
    n=NN('ShaderNodeMath'); n.operation=op
    for i,x in enumerate((a,b,c)):
        if x is None: continue
        if isinstance(x,(int,float)): n.inputs[i].default_value=x
        else: T.links.new(x,n.inputs[i])
    return n.outputs[0]
X,Y,Z=sp.outputs; ax=mth('ABSOLUTE',X,None); arm=mth('ADD',mth('MULTIPLY',mth('SUBTRACT',ax,.20),.852),mth('MULTIPLY',mth('SUBTRACT',1.485,Z),.523)); low=mth('LESS_THAN',Z,1.24); sl=mth('MAXIMUM',mth('LESS_THAN',arm,.150),mth('MAXIMUM',mth('LESS_THAN',ax,.185),low)); yy_=mth('DIVIDE',mth('SUBTRACT',Y,.040),.096); xx_=mth('DIVIDE',X,.098); neck=mth('MAXIMUM',mth('GREATER_THAN',mth('ADD',mth('MULTIPLY',xx_,xx_),mth('MULTIPLY',yy_,yy_)),1.0),mth('LESS_THAN',Z,1.40)); ok=mth('MULTIPLY',mth('MULTIPLY',sl,mth('GREATER_THAN',Z,1.02)),neck); T.links.new(ok,Pn.inputs['Alpha'])
ln=mth('MULTIPLY',mth('MULTIPLY',mth('GREATER_THAN',ax,.19),mth('GREATER_THAN',Z,1.24)),mth('LESS_THAN',mth('ABSOLUTE',mth('SUBTRACT',arm,.140),None),.0016)); dg=mth('LESS_THAN',mth('ABSOLUTE',mth('SUBTRACT',mth('ADD',X,mth('MULTIPLY',mth('SUBTRACT',Z,1.30),.62)),.02),None),.0014); cb=mth('MAXIMUM',ln,mth('MULTIPLY',dg,mth('LESS_THAN',Y,.03))); mx=NN('ShaderNodeMix'); mx.data_type='RGBA'; T.links.new(cb,mx.inputs[0]); mx.inputs[6].default_value=(.012,.012,.014,1); mx.inputs[7].default_value=(.01,.06,.55,1); T.links.new(mx.outputs[2],Pn.inputs['Base Color'])
wv=NN('ShaderNodeTexNoise'); wv.inputs['Scale'].default_value=9; wv.inputs['Detail'].default_value=3; wv.inputs['Distortion'].default_value=.8; T.links.new(at.outputs['Vector'],wv.inputs[0]); w2=NN('ShaderNodeTexNoise'); w2.inputs['Scale'].default_value=900; T.links.new(at.outputs['Vector'],w2.inputs[0]); b1=NN('ShaderNodeBump'); b1.inputs['Strength'].default_value=.8; b1.inputs['Distance'].default_value=.012; T.links.new(wv.outputs[0],b1.inputs['Height']); b2=NN('ShaderNodeBump'); b2.inputs['Strength'].default_value=.25; b2.inputs['Distance'].default_value=.0006; T.links.new(w2.outputs[0],b2.inputs['Height']); T.links.new(b1.outputs[0],b2.inputs['Normal']); T.links.new(b2.outputs[0],Pn.inputs['Normal']); ts.data.materials.clear(); ts.data.materials.append(fm)
for s_ in G.material_slots:      # charcoal trousers
    T2=s_.material.node_tree; Pn=next(n for n in T2.nodes if n.type=='BSDF_PRINCIPLED'); L0=[l for l in T2.links if l.to_socket==Pn.inputs['Base Color']]
    if L0: hs=T2.nodes.new('ShaderNodeHueSaturation'); hs.inputs['Saturation'].default_value=.3; hs.inputs['Value'].default_value=.45; T2.links.new(L0[0].from_socket,hs.inputs['Color']); T2.links.new(hs.outputs[0],Pn.inputs['Base Color'])
NI=bpy.data.images.load(__import__('os').path.join(__import__('os').path.dirname(__import__('os').path.abspath(__file__)),'skin.jpg')); NI.pack()
for s_ in B.material_slots:
    T2=s_.material.node_tree; Pn=next(n for n in T2.nodes if n.type=='BSDF_PRINCIPLED')
    for l in T2.links:
        if l.to_socket==Pn.inputs['Base Color'] and l.from_node.type=='TEX_IMAGE': l.from_node.image=NI
# skin: light goes a little into it, and it is wet
for s_ in B.material_slots:
    T2=s_.material.node_tree; Pn=next(n for n in T2.nodes if n.type=='BSDF_PRINCIPLED'); Pn.inputs['Subsurface Weight'].default_value=.18; Pn.inputs['Subsurface Radius'].default_value=(1,.35,.2); Pn.inputs['Subsurface Scale'].default_value=.008; Pn.inputs['Coat Weight'].default_value=.10; Pn.inputs['Coat Roughness'].default_value=.30
    for l in [l for l in T2.links if l.to_socket==Pn.inputs['Base Color']]: hs=T2.nodes.new('ShaderNodeHueSaturation'); hs.inputs['Saturation'].default_value=.80; hs.inputs['Value'].default_value=.86; src=l.from_socket; T2.links.new(src,hs.inputs['Color']); T2.links.new(hs.outputs[0],Pn.inputs['Base Color'])
su=B.modifiers.new('fine','SUBSURF'); su.levels=0; su.render_levels=2
# hair: grown strand by strand, in locks, falling over the brow
rg=np.random.default_rng(12); hb=P[(P[:,2]>1.70)]; top=P[:,2].max(); c0=np.array([0,.022,1.795]); print('HEAD',hb.min(0),hb.max(0)); from mathutils.bvhtree import BVHTree
bv=BVHTree.FromObject(B,bpy.context.evaluated_depsgraph_get()); R.data.pose_position='REST'
crown=np.array([.012,.075,1.88]); G_=[]; tries=0
while len(G_)<760 and tries<40000:
    tries+=1; d=rg.normal(0,1,3); d[2]=abs(d[2])*1.0-.12; d/=np.linalg.norm(d); hit=bv.ray_cast(V(c0+d*.3),V(-d),.4)
    if hit[0] is None: continue
    r=np.array(hit[0]); y=r[1]; hl=1.824+.012*abs(r[0])/.05 if y<-.045 else np.interp(y,[-.045,-.01,.05,.11,.14],[1.828,1.79,1.785,1.735,1.70])
    if r[2]<hl or r[2]<1.69: continue
    G_.append((r,np.array(hit[1])))
print('locks',len(G_)); NP=11; paths=[];rad=[]
def grow(r,n,L_,seedv,lift,grav):
    p=r+n*.0005; out=r-crown; out-=n*out.dot(n); out/=np.linalg.norm(out)+1e-6; ff=np.clip((.055-r[1])/.05,0,1)*np.clip((r[2]-1.80)/.03,0,1); out=out*(1-ff)+np.array([.55,-1,.05])*ff*.9; d=out*.75+n*lift+seedv*.26; d/=np.linalg.norm(d); q=[p.copy()]; st=L_/(NP-1)
    for k in range(NP-1):
        d=d+np.array([0,0,-1])*grav*(.35+k/NP)+seedv*.06; d/=np.linalg.norm(d); p=p+d*st; h=bv.find_nearest(V(p)); 
        if h[0] is not None:
            nn=np.array(h[1]); gap=(p-np.array(h[0])).dot(nn); lim=.0025+.013*min(1,k/4)*(.35+lift)
            if gap<lim: p=p+nn*(lim-gap)
        q.append(p.copy())
    return np.array(q)
for r,n in G_:
    front=np.clip((-r[1]-.005)/.05,0,1); side=np.clip((1.80-r[2])/.07,0,1); L_=rg.uniform(.062,.092)*(1-.66*side)*(1+.42*front); sv=rg.normal(0,1,3); sv[0]+=.55*front; lift=rg.uniform(.22,.55)*(1-.55*side); g=grow(r,n,L_,sv*(1-.45*front),lift*(1-.6*front),rg.uniform(.24,.42)*(1+1.5*front)); g[:,2]=np.maximum(g[:,2],np.where((g[:,1]<-.05)&(np.abs(g[:,0])<.07),1.738+.026*rg.random(),0))
    t1=np.cross(n,[0,0,1.0]); t1/=np.linalg.norm(t1)+1e-6; t2=np.cross(n,t1); tw=rg.uniform(0,6)
    for _ in range(46):
        a_=rg.uniform(0,6.283); rr=.0120*math.sqrt(rg.random()); u=np.linspace(0,1,NP)[:,None]; off=(t1*math.cos(a_)+t2*math.sin(a_))*rr; w_=(1-u**1.6*.72); ls=rg.uniform(.80,1.04); base=g[0]+off; k=np.linspace(0,ls*(NP-1),NP); gg=np.stack([np.interp(k,range(NP),g[:,c]) for c in range(3)],1); st=gg+off*w_+rg.normal(0,.0013,(1,3))*u*2+np.sin(u*5+tw)*off*.25; h=bv.find_nearest(V(st[0])); st[0]=np.array(h[0]); paths.append(st)
hc=bpy.data.hair_curves.new('hair'); hc.add_curves([NP]*len(paths)); PP=np.concatenate(paths).astype(np.float32); hc.attributes['position'].data.foreach_set('vector',PP.ravel()); ra=hc.attributes.new('radius','FLOAT','POINT') if 'radius' not in hc.attributes else hc.attributes['radius']; ra.data.foreach_set('value',np.tile(np.linspace(.000055,.000018,NP),len(paths)).astype(np.float32)); ho=bpy.data.objects.new('hair',hc); S.collection.objects.link(ho); hm=bpy.data.materials.new('hair'); hm.use_nodes=True; T=hm.node_tree; T.nodes.clear(); hp=T.nodes.new('ShaderNodeBsdfHairPrincipled'); hp.parametrization='MELANIN'; hp.inputs['Melanin'].default_value=1; hp.inputs['Melanin Redness'].default_value=0; hp.inputs['Roughness'].default_value=.26; hp.inputs['Radial Roughness'].default_value=.35; hp.inputs['Random Roughness'].default_value=.2; oo=T.nodes.new('ShaderNodeOutputMaterial'); T.links.new(hp.outputs[0],oo.inputs[0]); hc.materials.append(hm); print('strands',len(paths))
# the sheath across his lower back
ss=[]
for nm,sc,col in(('sheath',(.026,.013,.30),(.012,.012,.014)),('sheathband',(.029,.016,.012),(.01,.06,.5))): bpy.ops.mesh.primitive_cylinder_add(vertices=24,radius=1,depth=2); o=bpy.context.object; o.name=nm; o.scale=sc; o.data.materials.append(mt(nm,col,.3,.3)); ss.append(o)
for o in ss: o.location=(-.02,.245,1.06); o.rotation_euler=(0,math.radians(68),math.radians(4))
R.data.pose_position='POSE'; bpy.context.view_layer.update()
for o,b in((ho,'Head'),(ss[0],'Hips'),(ss[1],'Hips')): mw=o.matrix_world.copy(); o.parent=R; o.parent_type='BONE'; o.parent_bone=b; bpy.context.view_layer.update(); o.matrix_world=mw
# what the clothes hide goes away, so that nothing pokes through
bm=bmesh.new(); bm.from_mesh(B.data); bmesh.ops.delete(bm,geom=[v for v in bm.verts if (v.co.z<.97 and abs(v.co.x)<.32) or (v.co.z>.9 and (v.co.x/.112)**2+((v.co.y-.04)/.112)**2>1 and v.co.z<1.58 and (abs(v.co.x)-.20)*.852+(1.485-v.co.z)*.523<.105) or (v.co.z<1.36 and abs(v.co.x)<.20)],context='VERTS'); bm.to_mesh(B.data); bm.free(); B.data.update()
B.data.polygons.foreach_set('use_smooth',[True]*len(B.data.polygons)); G.data.polygons.foreach_set('use_smooth',[True]*len(G.data.polygons))
for s in B.material_slots:
    Pn=next((n for n in s.material.node_tree.nodes if n.type=='BSDF_PRINCIPLED'),None)
    if Pn: print('MAT',s.material.name,[(l.to_socket.name,l.from_node.type) for l in s.material.node_tree.links if l.to_node==Pn])
bpy.ops.wm.save_as_mainfile(filepath=A+'/hero.blend')
# ---- a look at him
w=bpy.data.worlds.new('w'); S.world=w; w.use_nodes=True; w.node_tree.nodes['Background'].inputs[0].default_value=(.45,.60,.9,1); w.node_tree.nodes['Background'].inputs[1].default_value=.55
def ar(l,c,e,s): x=bpy.data.lights.new('a','AREA'); x.color=c; x.energy=e; x.size=s; o=bpy.data.objects.new('a',x); S.collection.objects.link(o); o.location=l; o.rotation_euler=(V(l)-V((0,0,1.2))).to_track_quat('Z','Y').to_euler()
sl_=bpy.data.objects.new('sun',bpy.data.lights.new('sun','SUN')); S.collection.objects.link(sl_); sl_.data.energy=4.5; sl_.data.angle=.01; sl_.data.color=(1,.93,.82); sl_.rotation_euler=(math.radians(48),0,math.radians(-52)); bpy.ops.mesh.primitive_plane_add(size=60); bpy.context.object.data.materials.append(mt('g',(.25,.24,.23),.9))
cam=bpy.data.objects.new('c',bpy.data.cameras.new('c')); S.collection.objects.link(cam); S.camera=cam; S.render.engine='CYCLES'; S.cycles.samples=40; S.cycles.use_denoising=True; S.view_settings.view_transform='AgX'
def shot(n,p,a,l,W=800,Hh=1000): cam.location=p; cam.rotation_euler=(V(a)-V(p)).to_track_quat('-Z','Y').to_euler(); cam.data.lens=l; S.render.resolution_x=W; S.render.resolution_y=Hh; S.render.image_settings.file_format='JPEG'; S.render.filepath=f'{O}/{n}.jpg'; bpy.ops.render.render(write_still=True)
shot('rest',(1.2,-3.6,1.3),(0,0,.96),52); shot('face',(.30,-.80,1.70),(0,0,1.755),58,1100,900); shot('side',(-.85,-.15,1.74),(0,0,1.76),55,900,900)
import math
def turn(n,ax,d): b=R.pose.bones[n]; b.rotation_mode='QUATERNION'; ml=b.bone.matrix_local.to_3x3(); from mathutils import Quaternion; b.rotation_quaternion=Quaternion(ml.inverted()@V(ax),math.radians(d))@b.rotation_quaternion
for s,x in(('Left',1),('Right',-1)):
    turn(s+'Arm',(0,1,0),x*35); turn(s+'ForeArm',(1,0,0),-70); turn(s+'UpLeg',(1,0,0),-55 if x>0 else 15); turn(s+'Leg',(1,0,0),60)
    for f in('Index','Middle','Ring','Pinky'):
        for i in(1,2,3): turn(f'{s}Hand{f}{i}',(0,1,0),x*65)
turn('Spine1',(0,0,1),25); turn('Head',(0,0,1),-20)
shot('pose',(1.2,-3.6,1.3),(0,0,1.0),52); shot('pose2',(-2.2,2.6,1.5),(0,0,1.05),50)
# lips
