# The next game's teaser, path traced: blender -b --python scene.py -- ASSETS OUT SHOT first,count,step W H SPP
import bpy,sys,os,math,random,numpy as np
from mathutils import Vector as V,Quaternion as Q,Matrix as M,noise as NZ
A,O,SHOT,FR,W,H,SPP=sys.argv[sys.argv.index('--')+1:]; W,H,SPP=int(W),int(H),int(SPP); FPS=30
LEN=dict(A=3.4,B=2.2,C=1.8,D=3.2,E=1.5,F=2.2); NF=int(LEN[SHOT]*FPS); a,c,s=map(int,FR.split(',')); FRAMES=[f for f in range(a,NF,s)][:c]
bpy.ops.wm.read_factory_settings(use_empty=True); S=bpy.context.scene; S.render.fps=FPS; C=S.collection; rad=math.radians
def ease(x): x=min(1,max(0,x)); return x*x*(3-2*x)
def kf(t,*K):       # value from (time,value) pairs, eased
    if t<=K[0][0]: return K[0][1]
    for (t0,v0),(t1,v1) in zip(K,K[1:]):
        if t<=t1: u=ease((t-t0)/(t1-t0)); return v0+(v1-v0)*u
    return K[-1][1]
def empty(n,p=None):
    e=bpy.data.objects.new(n,None); C.objects.link(e); e.parent=p; return e
def load(path,name):
    old=set(bpy.data.objects); bpy.ops.import_scene.gltf(filepath=path); N=[o for o in bpy.data.objects if o not in old]; r=empty(name)
    for o in N:
        if o.name.startswith('Icosphere'): bpy.data.objects.remove(o); continue
    N=[o for o in bpy.data.objects if o not in old and o!=r]
    for o in N:
        if o.parent is None: o.parent=r
    for o in N:
        if o.animation_data:
            for t in list(o.animation_data.nla_tracks): o.animation_data.nla_tracks.remove(t)
    bpy.context.view_layer.update(); return dict(root=r,objs=N,arm=next((o for o in N if o.type=='ARMATURE'),None),mesh=[o for o in N if o.type=='MESH'])
def order(arm):
    d=[]; 
    def go(b): d.append(b); [go(k) for k in b.children]
    for b in arm.data.bones:
        if not b.parent: go(b)
    return d
def find(arm,pre): return next((b.name for b in arm.data.bones if b.name==pre or b.name.startswith(pre+'_') and b.name[len(pre)+1:].isdigit()),None)
class Baker:        # writes one key for every frame, bone turns given in the world's axes
    def __init__(s,arm): s.arm=arm; s.o=order(arm); s.q={b.name:[] for b in s.o}; s.l={b.name:[] for b in s.o}; s.rel={b.name:((b.parent.matrix_local.inverted()@b.matrix_local) if b.parent else b.matrix_local).to_quaternion() for b in s.o}; s.aq=arm.matrix_world.to_quaternion()
    def frame(s,fun,loc={}):
        Wd={}
        for b in s.o:
            pb=s.arm.pose.bones[b.name]; P=Wd[b.parent.name] if b.parent else s.aq; inh=P@s.rel[b.name]; w=inh@pb.matrix_basis.to_quaternion(); n=fun(b.name,w); w=n if n is not None else w; Wd[b.name]=w; s.q[b.name].append(inh.inverted()@w); s.l[b.name].append(loc.get(b.name,pb.matrix_basis.to_translation()))
    def done(s,name):
        ac=bpy.data.actions.new(name); n=len(next(iter(s.q.values()))); fr=np.arange(-1,n-1,dtype=np.float32)
        for b in s.o:
            q=s.q[b.name]
            for i in range(1,n):
                if q[i].dot(q[i-1])<0: q[i]=-q[i]
            for path,arr,k in((f'pose.bones["{b.name}"].rotation_quaternion',np.array([list(x) for x in q],np.float32),4),(f'pose.bones["{b.name}"].location',np.array([list(x) for x in s.l[b.name]],np.float32),3)):
                for i in range(k):
                    fc=ac.fcurves.new(path,index=i); fc.keyframe_points.add(n); fc.keyframe_points.foreach_set('co',np.stack([fr,arr[:,i]],1).ravel()); fc.update()
            s.arm.pose.bones[b.name].rotation_mode='QUATERNION'
        s.arm.animation_data_create(); s.arm.animation_data.action=ac
def seek(t): f=t*FPS; S.frame_set(int(math.floor(f)),subframe=f-math.floor(f))
TS=[f/FPS for f in range(-1,NF+2)]
def keyobj(o,fun):
    o.rotation_mode='QUATERNION'
    for i,t in enumerate(TS):
        p,q,sc=fun(t); o.location=p; o.rotation_quaternion=q; o.scale=(sc,)*3
        for d in('location','rotation_quaternion','scale'): o.keyframe_insert(d,frame=i-1)
yaw=lambda d:Q((0,0,1),rad(d))
# ---------- who does what, second by second (hero faces +Y, the giant faces -Y)
HERO=dict(A=(lambda t:None,lambda t:(0,-7,0)),B=(lambda t:.02+.1*t,lambda t:(0,0,0)),C=None,D=(lambda t:.15+t*1.12,lambda t:(-.3,kf(t,(0,2.2),(3.2,3.4)),0)),E=(lambda t:2.6+.8*t,lambda t:(2.6,1.0,0)),F=(lambda t:.62+t*.22,lambda t:(kf(t,(0,-.9),(2.2,-.2)),kf(t,(0,3.4),(2.2,5.2)),kf(t,(0,3.0),(2.2,4.3)))))[SHOT]
BOSS=dict(A=None,B=lambda t:(1.0,kf(t,(0,19),(2.2,15.5)),0),C=lambda t:(0,9,0),D=lambda t:(.4,kf(t,(0,8.8),(3.2,7.6)),0),E=lambda t:(0,7.5,0),F=lambda t:(.5,9.2,0))[SHOT]
def bossturn(t):    # degrees about the world's X (forward +) for spine, neck, head, jaw, right arm, right forearm, left arm, left forearm; then about Z for the spine
    if SHOT=='B': w=math.sin(t*4); return 8,4,0,0,-18*w-6,-20,18*w-6,-20,5*w
    if SHOT=='C': return kf(t,(0,-10),(.5,-16),(.9,14),(1.8,18)),kf(t,(0,0),(.9,8)),kf(t,(0,0),(.5,8),(.9,-22),(1.8,-26)),kf(t,(0,0),(.5,0),(.85,34),(1.8,30)),kf(t,(0,0),(.9,-25)),-30,kf(t,(0,0),(.9,-25)),-30,3*math.sin(t*40)*ease((t-.7)*4)
    if SHOT=='D': return kf(t,(0,4),(.7,-10),(1.2,24),(1.9,10),(2.5,-6),(2.9,22)),5,-8,kf(t,(0,10),(1.0,26),(1.6,8),(2.7,28)),kf(t,(0,-60),(.7,-165),(1.15,-45),(1.9,-20)),kf(t,(0,-30),(.7,-50),(1.15,-5)),kf(t,(0,-10),(1.7,-20),(2.5,-150),(2.95,-50)),kf(t,(0,-30),(2.5,-60),(2.95,-5)),kf(t,(0,-10),(.7,-18),(1.2,14),(2.5,16),(2.95,-14))
    if SHOT=='E': return kf(t,(0,-14),(.35,-16),(.6,34),(1.5,38)),6,-20,kf(t,(0,10),(.6,30)),kf(t,(0,-160),(.35,-172),(.6,-58),(1.5,-52)),kf(t,(0,-50),(.6,-8)),kf(t,(0,-160),(.35,-172),(.6,-58),(1.5,-52)),kf(t,(0,-50),(.6,-8)),0
    return kf(t,(0,-4),(2.2,-14)),-6,-14,24,kf(t,(0,-40),(2.2,-95)),-40,kf(t,(0,-20),(2.2,-60)),-50,kf(t,(0,6),(2.2,-6))
place={}; SW=[]
if HERO:
    K=load(A+'/strong.glb','hero'); X=load(A+'/combo.glb','src'); kr=K['root']; ka=K['arm']; xa=X['arm']; k=empty('heroplace'); kr.parent=k
    kr.scale=(1.95/2.14/100,)*3; bpy.context.view_layer.update(); xm=[o for o in X['mesh']]
    MAP=[('hips','Hips'),('spine','Spine'),('chest','Spine2'),('neck','Neck'),('head','Head')]
    for s1,s2 in(('L','Left'),('R','Right')): MAP+=[(f'{s1}_shoulder',s2+'Shoulder'),(f'{s1}_arm',s2+'Arm'),(f'{s1}_elbow',s2+'ForeArm'),(f'{s1}_wrist',s2+'Hand'),(f'{s1}_leg',s2+'UpLeg'),(f'{s1}_knee',s2+'Leg'),(f'{s1}_foot',s2+'Foot')]+[(f'{s1}_{x}{i}',f'{s2}Hand{y}{i}') for x,y in(('pink','Pinky'),('ring','Ring'),('middle','Middle'),('point','Index'),('thumb','Thumb')) for i in(1,2,3)]
    MAP=[(find(ka,p),find(xa,q)) for p,q in MAP]; print('MAP missing',[m for m in MAP if None in m]); MAP={p:q for p,q in MAP if p and q}
    NEXT={'arm':'elbow','elbow':'wrist','wrist':'middle1','leg':'knee','knee':'anke','foot':'toes','spine':'chest','chest':'neck','neck':'head','shoulder':'arm'}; NX={'Arm':'ForeArm','ForeArm':'Hand','Hand':'HandMiddle1','UpLeg':'Leg','Leg':'Foot','Foot':'ToeBase','Spine':'Spine2','Spine2':'Neck','Neck':'Head','Shoulder':'Arm'}
    def rest(o,n): return o.matrix_world@o.data.bones[n].head_local
    AL={}
    for p,q in MAP.items():
        s0=p[:2] if p[:2] in('L_','R_') else ''; e=p[len(s0):].rsplit('_',1)[0]; side={'L_':'Left','R_':'Right','':''}[s0]; e2=q[len(side):].rsplit('_',1)[0]
        n1=find(ka,s0+NEXT[e]) if e in NEXT else (find(ka,p.rsplit('_',1)[0][:-1]+str(int(e[-1])+1)) if e[-1] in '12' else None); n2=find(xa,side+NX[e2]) if e2 in NX else (find(xa,q.rsplit('_',1)[0][:-1]+str(int(e2[-1])+1)) if e2[-1] in '12' else None)
        AL[p]=(rest(ka,n1)-rest(ka,p)).rotation_difference(rest(xa,n2)-rest(xa,q)) if n1 and n2 else Q()
    for p in list(AL):
        e=p[2:].rsplit('_',1)[0]
        if e[-1:]=='3' and p[:2] in('L_','R_'): AL[p]=AL.get(find(ka,p[:2]+e[:-1]+'2'),Q())
    R1={p:(ka.matrix_world@ka.data.bones[p].matrix_local).to_quaternion() for p in MAP}; R2={q:(xa.matrix_world@xa.data.bones[q].matrix_local).to_quaternion() for q in MAP.values()}
    hp,hq=find(ka,'hips'),find(xa,'Hips'); rs=(rest(ka,hp).z)/(rest(xa,hq).z); print('hip ratio',rs)
    # the source's sword: the long thin mesh
    def pts(o): e=o.evaluated_get(bpy.context.evaluated_depsgraph_get()); m=e.to_mesh(); p=np.empty(len(m.vertices)*3); m.vertices.foreach_get('co',p); p=p.reshape(-1,3); e.to_mesh_clear(); w=np.array(e.matrix_world); return p@w[:3,:3].T+w[:3,3]
    def shape(o): p=pts(o); p=p-p.mean(0); return np.sqrt(np.linalg.eigvalsh(np.cov(p.T)))
    sw=max(X['mesh'],key=lambda o:shape(o)[2]/max(1e-6,shape(o)[1])); print('sword is',sw.name,[ (o.name,shape(o).round(3).tolist()) for o in X['mesh']])
    B=Baker(ka); hm=find(ka,'R_middle1'); hw=find(ka,'R_wrist'); xh=find(xa,'RightHand'); A0=B.aq; H0=None
    for t in TS:
        u=HERO[0](t)
        if u is None: u=.0
        seek(u); D={p:(xa.matrix_world@xa.pose.bones[q].matrix).to_quaternion()@R2[q].inverted() for p,q in MAP.items()}
        calm=.0
        def fun(n,w): return D[n]@AL[n]@R1[n] if n in D else None
        disp=(xa.matrix_world@xa.pose.bones[hq].head)-rest(xa,hq); 
        if H0 is None: H0=disp.copy()
        dv=V((disp.x-H0.x if SHOT in 'BA' else (disp.x-H0.x)*.6,(disp.y-H0.y)*.6,disp.z))*rs
        lo=(ka.matrix_world.to_3x3()@ka.data.bones[hp].matrix_local.to_3x3()).inverted()@dv if ka.data.bones[hp].parent is None else (ka.matrix_world.to_3x3()@ka.data.bones[hp].matrix_local.to_3x3()).inverted()@dv
        B.frame(fun,{hp:lo}); P=pts(sw); m=P.mean(0); ev,ax=np.linalg.eigh(np.cov((P-m).T)); d=V(ax[:,2]); hd=xa.matrix_world@xa.pose.bones[xh].head; d=d if d.dot(V(m)-hd)>0 else -d; SW.append((d,V(ax[:,1])))
    B.done('heroact')
    for o in X['objs']+[X['root']]: bpy.data.objects.remove(o)
    # where his hand is, frame by frame, then the sword's own path
    path=[]
    for i,(d,n) in enumerate(SW):
        S.frame_set(i-1); g=(ka.matrix_world@ka.pose.bones[hm].head)*.55+(ka.matrix_world@ka.pose.bones[hw].head)*.45; y=d.normalized(); x=(n-y*n.dot(y)).normalized(); 
        if path and x.dot(path[-1][2])<0: x=-x
        path.append((g,y,x))
    keyobj(k,lambda t:(HERO[1](t),yaw(180),1))
if BOSS:
    G=load(A+'/solani.glb','boss'); g=empty('bossplace'); G['root'].parent=g; ga=G['arm']; ga.data.pose_position='POSE'; b0=ga.animation_data.action; ln=b0.frame_range[1]/FPS; F=lambda n:find(ga,n)
    I={F('b_Spine_Middle01'):0,F('b_Neck'):1,F('b_Head'):2,F('b_Mouth_Lower'):3,F('b_UpperArm_Big_R'):4,F('b_LowerArm_Big_R'):5,F('b_UpperArm_Big_L'):6,F('b_LowerArm_Big_L'):7}; print('BOSS bones',I); BB=Baker(ga)
    for t in TS:
        seek((t+.3)%ln); r=bossturn(t)
        def fun(n,w):
            if n in I and I[n] is not None: q=Q((1,0,0),rad(r[I[n]])); q=q@Q((0,0,1),rad(r[8])) if I[n]==0 else q; return q@w
        BB.frame(fun)
    BB.done('bossact'); BZ=1.12; keyobj(g,lambda t:(BOSS(t),yaw(0),BZ))
DR=dict(A=lambda t:((-14+t*6.5,-34+t*34,19+t*3.0+math.sin(t*3)*.6),12,2.6),F=lambda t:((-26+t*12,62-t*3,24+t*1.5),-115,2.6),B=lambda t:((30-t*9,95,42),75,2.8))
if SHOT in DR:
    D3=load(A+'/mythic.glb','dragon'); d3=empty('dragonplace'); D3['root'].parent=d3; ac=D3['arm'].animation_data.action
    for fc in ac.fcurves: 
        m=fc.modifiers.new('CYCLES')
        for kp in fc.keyframe_points: kp.co.x=kp.co.x*1.25-20; kp.handle_left.x=kp.handle_left.x*1.25-20; kp.handle_right.x=kp.handle_right.x*1.25-20
    keyobj(d3,lambda t:(DR[SHOT](t)[0],yaw(180-DR[SHOT](t)[1])@Q((0,1,0),rad(8)),DR[SHOT](t)[2]))
# ---------- materials
def tree(n): m=bpy.data.materials.new(n); m.use_nodes=True; T=m.node_tree; return m,T,T.nodes['Principled BSDF']
def img(T,path,sc,col,vec):
    t=T.nodes.new('ShaderNodeTexImage'); t.image=bpy.data.images.load(path,check_existing=True); t.image.colorspace_settings.name='sRGB' if col else 'Non-Color'; t.projection='BOX'; t.projection_blend=.3; mp=T.nodes.new('ShaderNodeVectorMath'); mp.operation='SCALE'; mp.inputs['Scale'].default_value=1/sc; T.links.new(vec,mp.inputs[0]); T.links.new(mp.outputs[0],t.inputs[0]); return t.outputs[0]
def rock(n,tex,sc,dark=1,snow=False,wet=0,sc2=None):
    m,T,P=tree(n); L=T.links.new; N=T.nodes.new; gm=N('ShaderNodeNewGeometry'); po=gm.outputs['Position']; pa=lambda k:f'{A}/tex/{tex}_{k}.jpg'; c=img(T,pa('diff'),sc,1,po)
    if sc2: x=N('ShaderNodeMix'); x.data_type='RGBA'; x.blend_type='OVERLAY'; x.inputs[0].default_value=.7; L(c,x.inputs[6]); L(img(T,pa('diff'),sc2,1,po),x.inputs[7]); c=x.outputs[2]
    h=N('ShaderNodeHueSaturation'); h.inputs['Saturation'].default_value=.55; h.inputs['Value'].default_value=dark; L(c,h.inputs['Color']); c=h.outputs[0]; r=img(T,pa('rough'),sc,0,po)
    if snow:
        sp=N('ShaderNodeSeparateXYZ'); L(gm.outputs['Normal'],sp.inputs[0]); sz=N('ShaderNodeSeparateXYZ'); L(po,sz.inputs[0]); nt=N('ShaderNodeTexNoise'); nt.inputs['Scale'].default_value=.012; nt.inputs['Detail'].default_value=8; L(po,nt.inputs['Vector'])
        e=N('ShaderNodeMath'); e.operation='MULTIPLY_ADD'; L(nt.outputs[0],e.inputs[0]); e.inputs[1].default_value=.9; L(sp.outputs[2],e.inputs[2]); q=N('ShaderNodeMapRange'); L(e.outputs[0],q.inputs[0]); q.inputs[1].default_value=1.16; q.inputs[2].default_value=1.26; z=N('ShaderNodeMapRange'); L(sz.outputs[2],z.inputs[0]); z.inputs[1].default_value=90; z.inputs[2].default_value=260; k=N('ShaderNodeMath'); k.operation='MULTIPLY'; L(q.outputs[0],k.inputs[0]); L(z.outputs[0],k.inputs[1])
        x=N('ShaderNodeMix'); x.data_type='RGBA'; L(k.outputs[0],x.inputs[0]); L(c,x.inputs[6]); x.inputs[7].default_value=(.75,.8,.88,1); c=x.outputs[2]
    if wet:
        nt=N('ShaderNodeTexNoise'); nt.inputs['Scale'].default_value=.35; nt.inputs['Detail'].default_value=5; L(po,nt.inputs['Vector']); q=N('ShaderNodeMapRange'); L(nt.outputs[0],q.inputs[0]); q.inputs[1].default_value=.52; q.inputs[2].default_value=.62; q.inputs[3].default_value=1; q.inputs[4].default_value=1-wet; k=N('ShaderNodeMath'); k.operation='MULTIPLY'; L(q.outputs[0],k.inputs[0]); L(r,k.inputs[1]); r=k.outputs[0]
    L(c,P.inputs['Base Color']); L(r,P.inputs['Roughness']); nm=N('ShaderNodeNormalMap'); nm.inputs[0].default_value=1; b=N('ShaderNodeBump'); b.inputs['Strength'].default_value=.6; b.inputs['Distance'].default_value=sc*.03; L(img(T,pa('disp'),sc,0,po),b.inputs['Height']); L(b.outputs[0],P.inputs['Normal']); return m
def glow(n,col,k,alpha=False):
    m=bpy.data.materials.new(n); m.use_nodes=True; T=m.node_tree; T.nodes.clear(); o=T.nodes.new('ShaderNodeOutputMaterial'); e=T.nodes.new('ShaderNodeEmission'); e.inputs[0].default_value=(*col,1); e.inputs[1].default_value=k
    if alpha: at=T.nodes.new('ShaderNodeAttribute'); at.attribute_name='a'; tr=T.nodes.new('ShaderNodeBsdfTransparent'); mx=T.nodes.new('ShaderNodeMixShader'); T.links.new(at.outputs['Fac'],mx.inputs[0]); T.links.new(tr.outputs[0],mx.inputs[1]); T.links.new(e.outputs[0],mx.inputs[2]); T.links.new(mx.outputs[0],o.inputs[0])
    else: T.links.new(e.outputs[0],o.inputs[0])
    m['e']=1; return m
def meshobj(n,v,f,mat,smooth=False):
    me=bpy.data.meshes.new(n); me.from_pydata([tuple(p) for p in v],[],[tuple(q) for q in f]); me.materials.append(mat); o=bpy.data.objects.new(n,me); C.objects.link(o)
    if smooth: me.polygons.foreach_set('use_smooth',[True]*len(me.polygons))
    return o
# ---------- the land
def vn(x,y,seed):
    xi=np.floor(x).astype(np.int64); yi=np.floor(y).astype(np.int64); fx=x-xi; fy=y-yi; fx=fx*fx*fx*(fx*(fx*6-15)+10); fy=fy*fy*fy*(fy*(fy*6-15)+10)
    def hs(a,b): n=(a*374761393+b*668265263+seed*974634777)&0xffffffff; n=((n^(n>>13))*1274126177)&0xffffffff; return ((n^(n>>16))&0xffff)/65535.
    return (hs(xi,yi)*(1-fx)+hs(xi+1,yi)*fx)*(1-fy)+(hs(xi,yi+1)*(1-fx)+hs(xi+1,yi+1)*fx)*fy
def fbm(x,y,o,seed,ridge=False):
    t=0; am=1; w=1; tot=0
    for i in range(o):
        n=vn(x,y,seed+i)
        if ridge: n=(1-abs(2*n-1))**2*w; w=np.clip(n*1.6,0,1)
        t=t+n*am; tot+=am; am*=.5; x,y=(x*.8-y*.6)*2.03+7.1,(x*.6+y*.8)*2.03-3.7
    return t/tot
FX,FY,FZ=-34,205,30     # the fortress on its hill
def land(x,y):
    r=np.hypot(x,y); d=np.hypot(x-FX,(y-FY)); h=(fbm(x/22,y/22,5,3)-.5)*3.2*np.clip((r-12)/40,0,1)+(fbm(x/3,y/3,4,9)-.5)*.35
    side=np.clip((np.abs(x)-55-y*.10)/420,0,1)+np.clip((y-330)/1500,0,1)+np.clip((-y-120)/600,0,1); m=fbm(x/900,y/900,10,21,True)
    h=h+m*np.clip(side,0,1.3)**.8*1050; hill=FZ*np.exp(-np.clip(d-46,0,None)**2/(2*42**2))*(.86+.28*fbm(x/30,y/30,5,5)); k=np.clip(1-(d-46)/30,0,1); h=h*(1-k)+(hill)*k+ (1-k)*hill; return h
def grid(n,x0,x1,y0,y1,nx,ny,mat,dz=0,hole=None):
    X,Y=np.meshgrid(np.linspace(x0,x1,nx),np.linspace(y0,y1,ny)); Z=land(X,Y)+dz
    if hole: Z-=np.where((X>hole[0])&(X<hole[1])&(Y>hole[2])&(Y<hole[3]),1.2,0)
    me=bpy.data.meshes.new(n); me.vertices.add(nx*ny); me.vertices.foreach_set('co',np.stack([X,Y,Z],-1).astype(np.float32).ravel()); i=np.arange(nx*ny).reshape(ny,nx); q=np.stack([i[:-1,:-1],i[:-1,1:],i[1:,1:],i[1:,:-1]],-1).reshape(-1,4); k=len(q); me.loops.add(k*4); me.loops.foreach_set('vertex_index',q.ravel().astype(np.int32)); me.polygons.add(k); me.polygons.foreach_set('loop_start',np.arange(k,dtype=np.int32)*4); me.polygons.foreach_set('use_smooth',np.ones(k,bool)); me.update(); me.validate(); me.materials.append(mat); o=bpy.data.objects.new(n,me); C.objects.link(o); return o
mr=rock('ground','rocky_terrain_02',3.2,.42,wet=.75); mh=rock('hill','aerial_rocks_02',26,.5,sc2=140,snow=True)
grid('near',-45,45,-45,60,720,840,mr); grid('mid',-260,260,-200,420,900,1050,mh,hole=(-44,44,-44,59)); grid('far',-3200,3200,-900,5200,1300,1250,mh,dz=-2,hole=(-258,258,-198,418))
cg=load(A+'/citygate.glb','fort'); cg['root'].scale=(3.1,)*3; cg['root'].location=(FX,FY,FZ-6.5)
def gz(x,y): return float(land(np.array([x]),np.array([y]))[0])
rnd=random.Random(5); LIB={}
def lib(n):
    if n not in LIB:
        p=f'{A}/models/{n}/{n}.gltf'
        if not os.path.exists(p): LIB[n]=[]; return []
        l=load(p,'lib'+n); r=[]
        for o in l['mesh']: me=o.data.copy(); me.transform(M.Diagonal((*o.matrix_world.to_scale(),1))); c0=sum((V(b) for b in o.bound_box),V())/8; r.append(me)
        for o in l['objs']+[l['root']]: bpy.data.objects.remove(o)
        LIB[n]=r
    return LIB[n]
def put(n,x,y,sc,sink=.1):
    L=lib(n)
    if not L: return
    me=rnd.choice(L); o=bpy.data.objects.new(n,me); C.objects.link(o); zs=min(v.co.z for v in me.vertices[:400]) if 0 else 0; o.location=(x,y,gz(x,y)-sink*sc); o.rotation_euler=(rnd.uniform(-.15,.15),rnd.uniform(-.15,.15),rnd.uniform(0,6.3)); o.scale=(sc*rnd.uniform(.8,1.25),)*3
for i in range(2600):
    r=3+42*rnd.random()**.75; an=rnd.uniform(0,6.283); x,y=r*math.cos(an),r*math.sin(an)+4
    if vn(np.array([x/5]),np.array([y/5]),77)[0]>.5 and abs(x)+.3*abs(y-5)>3.2: put('grass_medium_01',x,y,rnd.uniform(.8,1.7),.02)
for i in range(230):
    r=4+40*rnd.random(); an=rnd.uniform(0,6.283); x,y=r*math.cos(an),r*math.sin(an)+4
    if abs(x)>2.6 or y>26: put(rnd.choice(['rock_moss_set_01','rock_moss_set_02','rock_07','rock_09']),x,y,rnd.uniform(.35,1.4))
for x,y,z in[(-15,20,2.6),(17,24,3.0),(-22,6,2.0),(20,4,1.8),(-11,34,2.4),(12,40,2.8)]: put(rnd.choice(['boulder_01','namaqualand_boulder_02','namaqualand_boulder_05']),x,y,z,.2)
# swords left in the ground, and torn banners
steel,T,P=tree('steel'); P.inputs['Base Color'].default_value=(.16,.15,.15,1); P.inputs['Metallic'].default_value=1; P.inputs['Roughness'].default_value=.38
leather,T,P=tree('leather'); P.inputs['Base Color'].default_value=(.02,.014,.01,1); P.inputs['Roughness'].default_value=.7
def swordmesh(mat,L=1.22,w=.052,th=.011):
    v=[];f=[]; Y=[0.12,.2,L*.55,L*.86,L]; WW=[w*1.15,w,w*.92,w*.72,.002]
    for y,q in zip(Y,WW): v+=[(-q,y,0),(0,y,th*q/w),(q,y,0),(0,y,-th*q/w)]
    for i in range(4):
        for j in range(4): f.append((i*4+j,i*4+(j+1)%4,i*4+4+(j+1)%4,i*4+4+j))
    me=meshobj('blade',v,f,mat); 
    def bx(x0,x1,y0,y1,z,m): q=[(a,b,c) for a in(x0,x1) for b in(y0,y1) for c in(-z,z)]; return meshobj('part',q,[(0,1,3,2),(4,6,7,5),(0,4,5,1),(2,3,7,6),(0,2,6,4),(1,5,7,3)],m)
    p=[me,bx(-.15,.15,.09,.125,.018,steel),bx(-.016,.016,-.16,.09,.016,leather),bx(-.03,.03,-.21,-.16,.025,steel)]
    e=empty('sword'); [setattr(o,'parent',e) for o in p]; return e,me
for i in range(26):
    r=5+24*rnd.random()**.8; an=rnd.uniform(0,6.283); x,y=r*math.cos(an),r*math.sin(an)+3
    if abs(x)<2.2 and y>-14 and y<18: continue
    e,_=swordmesh(steel); e.location=(x,y,gz(x,y)+.85+rnd.uniform(-.1,.2)); e.rotation_euler=(rad(-90)+rnd.uniform(-.35,.35),rnd.uniform(-.3,.3),rnd.uniform(0,6.3)); e.rotation_mode='XYZ'
cloth,T,P=tree('cloth'); P.inputs['Base Color'].default_value=(.16,.012,.01,1); P.inputs['Roughness'].default_value=.9
at=T.nodes.new('ShaderNodeTexCoord'); nt=T.nodes.new('ShaderNodeTexNoise'); nt.inputs['Scale'].default_value=9; nt.inputs['Detail'].default_value=6; T.links.new(at.outputs['UV'],nt.inputs['Vector']); sp=T.nodes.new('ShaderNodeSeparateXYZ'); T.links.new(at.outputs['UV'],sp.inputs[0]); ad=T.nodes.new('ShaderNodeMath'); ad.operation='ADD'; T.links.new(nt.outputs[0],ad.inputs[0]); T.links.new(sp.outputs[0],ad.inputs[1]); lt=T.nodes.new('ShaderNodeMath'); lt.operation='LESS_THAN'; T.links.new(ad.outputs[0],lt.inputs[0]); lt.inputs[1].default_value=1.28; T.links.new(lt.outputs[0],P.inputs['Alpha'])
BAN=[]
for x,y,hh in[(-6.5,3,5.5),(7.5,9,6.2),(-9,15,6),(10.5,-4,5),(-5,-13,5),(6,22,6.5),(-14,27,7)]:
    n1,n2=24,10; o=meshobj('ban',[(0,0,0)]*(n1*n2),[(j*n1+i,j*n1+i+1,j*n1+n1+i+1,j*n1+n1+i) for j in range(n2-1) for i in range(n1-1)],cloth,True); uv=o.data.uv_layers.new(); 
    for l in o.data.loops: uv.data[l.index].uv=((l.vertex_index%n1)/(n1-1),(l.vertex_index//n1)/(n2-1))
    z=gz(x,y); BAN.append((o,x,y,z+hh,rnd.uniform(0,6))); bpy.ops.mesh.primitive_cylinder_add(radius=.035,depth=hh+.6,location=(x,y,z+hh/2-.2),rotation=(rnd.uniform(-.06,.06),rnd.uniform(-.06,.06),0)); bpy.context.object.data.materials.append(leather)
def banners(t):
    n1,n2=24,10; u=np.tile(np.linspace(0,1,n1),n2); v=np.repeat(np.linspace(0,1,n2),n1)
    for o,x,y,z,ph in BAN: ln=2.6; a=.22*u; w=np.sin(u*7-t*9+ph+v*1.2)*a+np.sin(u*13-t*14+ph)*a*.3; o.data.vertices.foreach_set('co',np.stack([x+u*ln*.92,y-u*ln*.25+w,z-v*1.3-u*u*.5+np.sin(u*5-t*7+ph)*.08*u],-1).astype(np.float32).ravel()); o.data.update()
# ---------- hero's sword, its light and trail; the giant's burning cracks
ember=(1,.30,.055)
if HERO:
    hot,T,P=tree('hot'); P.inputs['Base Color'].default_value=(.03,.025,.025,1); P.inputs['Metallic'].default_value=1; P.inputs['Roughness'].default_value=.3; tc=T.nodes.new('ShaderNodeTexCoord'); nt=T.nodes.new('ShaderNodeTexNoise'); nt.inputs['Scale'].default_value=16; nt.inputs['Detail'].default_value=4; T.links.new(tc.outputs['Object'],nt.inputs['Vector']); sp=T.nodes.new('ShaderNodeSeparateXYZ'); T.links.new(tc.outputs['Object'],sp.inputs[0]); ab=T.nodes.new('ShaderNodeMath'); ab.operation='ABSOLUTE'; T.links.new(sp.outputs[0],ab.inputs[0]); mr2=T.nodes.new('ShaderNodeMapRange'); T.links.new(ab.outputs[0],mr2.inputs[0]); mr2.inputs[1].default_value=.03; mr2.inputs[2].default_value=.012; ml=T.nodes.new('ShaderNodeMath'); ml.operation='MULTIPLY'; T.links.new(mr2.outputs[0],ml.inputs[0]); T.links.new(nt.outputs[0],ml.inputs[1]); HK=T.nodes.new('ShaderNodeMath'); HK.operation='MULTIPLY'; T.links.new(ml.outputs[0],HK.inputs[0]); P.inputs['Emission Color'].default_value=(*ember,1); T.links.new(HK.outputs[0],P.inputs['Emission Strength'])
    he,blade=swordmesh(hot,1.34,.06,.013); he.parent=k; hl=bpy.data.objects.new('hl',bpy.data.lights.new('hl','POINT')); C.objects.link(hl); hl.parent=he; hl.location=(0,.8,0); hl.data.color=ember; hl.data.shadow_soft_size=.25
    kq=k.matrix_world.to_quaternion() if 0 else Q(); SM=[]
    i180=yaw(180).inverted()
    for i,(g0,y,x) in enumerate(path):        # (the path was read before he was placed: his own space)
        z=x.cross(y); R=M((x,y,z)).transposed().to_quaternion(); he.rotation_mode='QUATERNION'; he.location=g0; he.rotation_quaternion=R; he.keyframe_insert('location',frame=i-1); he.keyframe_insert('rotation_quaternion',frame=i-1); SM.append((g0,R))
    trail=meshobj('trail',[(0,0,0)]*3,[(0,1,2)],glow('trail',ember,7,True))
    def tm(t):
        i=(t*FPS)+1; i=min(max(i,0),len(SM)-1.001); a=int(i); u=i-a; p=SM[a][0].lerp(SM[a+1][0],u); q=SM[a][1].slerp(SM[a+1][1],u); return V(HERO[1](t))+yaw(180)@(p+q@V((0,.45,0))),V(HERO[1](t))+yaw(180)@(p+q@V((0,1.32,0)))
    def dotrail(t):
        span={'D':.17,'F':.75,'E':.15}.get(SHOT,0); v=[];f=[];al=[]; n=26
        if span:
            for i in range(n): u=i/(n-1); p,q=tm(max(0,t-span*u)); v+=[p,q]; e=(1-u)**1.8; al+=[e*.02,e*.55]
            f=[(2*i,2*i+1,2*i+3,2*i+2) for i in range(n-1)]
        me=bpy.data.meshes.new('tr'); me.from_pydata([tuple(p) for p in v],[],f); me.materials.append(trail.data.materials[0]); a=me.attributes.new('a','FLOAT','POINT'); [setattr(a.data[i],'value',x) for i,x in enumerate(al)]; old=trail.data; trail.data=me; bpy.data.meshes.remove(old)
if BOSS:
    for o in G['mesh']:
        for sl in o.material_slots:
            m=sl.material
            if not m or not m.use_nodes: continue
            T=m.node_tree; P=next((n for n in T.nodes if n.type=='BSDF_PRINCIPLED'),None)
            if not P: continue
            N=T.nodes.new; tc=N('ShaderNodeTexCoord'); ns=N('ShaderNodeTexNoise'); ns.inputs['Scale'].default_value=5; mx=N('ShaderNodeVectorMath'); mx.operation='MULTIPLY_ADD'; T.links.new(ns.outputs['Color'],mx.inputs[0]); mx.inputs[1].default_value=(.10,)*3; T.links.new(tc.outputs['Generated'],mx.inputs[2]); T.links.new(tc.outputs['Generated'],ns.inputs['Vector']); vo=N('ShaderNodeTexVoronoi'); vo.feature='DISTANCE_TO_EDGE'; vo.inputs['Scale'].default_value=11; T.links.new(mx.outputs[0],vo.inputs['Vector']); a1=N('ShaderNodeMapRange'); T.links.new(vo.outputs[0],a1.inputs[0]); a1.inputs[1].default_value=.030; a1.inputs[2].default_value=.004; n2=N('ShaderNodeTexNoise'); n2.inputs['Scale'].default_value=3.1; n2.inputs['Detail'].default_value=3; T.links.new(tc.outputs['Generated'],n2.inputs['Vector']); a2=N('ShaderNodeMapRange'); T.links.new(n2.outputs[0],a2.inputs[0]); a2.inputs[1].default_value=.50; a2.inputs[2].default_value=.64; k2=N('ShaderNodeMath'); k2.operation='MULTIPLY'; T.links.new(a1.outputs[0],k2.inputs[0]); T.links.new(a2.outputs[0],k2.inputs[1]); k3=N('ShaderNodeMath'); k3.operation='MULTIPLY'; T.links.new(k2.outputs[0],k3.inputs[0]); k3.inputs[1].default_value=9; P.inputs['Emission Color'].default_value=(1,.22,.03,1); T.links.new(k3.outputs[0],P.inputs['Emission Strength'])
            for l in list(T.links):
                if l.to_socket==P.inputs['Emission Color']: T.links.remove(l)
    ml=bpy.data.objects.new('mouth',bpy.data.lights.new('mouth','POINT')); C.objects.link(ml); ml.data.color=ember; ml.data.shadow_soft_size=.12; hb=find(ga,'b_Mouth_Lower')
# ---------- sparks, embers, dust, stones
def streaks(n,mat): return meshobj(n,[(0,0,0)]*3,[(0,1,2)],mat)
emb=streaks('embers',glow('embers',(1,.33,.07),26)); spk=streaks('sparks',glow('sparks',(1,.45,.13),60))
def setstreaks(o,P0,D,r):      # six-sided slivers along D
    n=len(P0)
    if n==0: P0=np.zeros((1,3))-99; D=np.ones((1,3))*.01; r=np.array([.001]); n=1
    L=np.linalg.norm(D,axis=1,keepdims=True)+1e-9; d=D/L; u=np.cross(d,[.3,.5,.81]); u/=np.linalg.norm(u,axis=1,keepdims=True)+1e-9; w=np.cross(d,u); r=r[:,None]; v=np.stack([P0-D/2,P0+u*r,P0+w*r,P0-u*r,P0-w*r,P0+D/2],1).reshape(-1,3); b=np.array([(0,2,1),(0,3,2),(0,4,3),(0,1,4),(5,1,2),(5,2,3),(5,3,4),(5,4,1)]); f=(b[None]+np.arange(n)[:,None,None]*6).reshape(-1,3); me=bpy.data.meshes.new('s'); me.from_pydata(v.tolist(),[],f.tolist()); me.materials.append(o.data.materials[0]); old=o.data; o.data=me; bpy.data.meshes.remove(old)
rg=np.random.default_rng(3); NE=900 if SHOT!='A' else 1400; e0=rg.uniform([-14,-14,0],[14,18,9],(NE,3)); ev=rg.normal([.9,-.5,.9],[.5,.5,.5],(NE,3)); eph=rg.uniform(0,6.3,(NE,3)); er=rg.uniform(.003,.0085,NE)
def embers(t):
    def p(t): q=e0+ev*t+np.sin(eph+t*np.array([2.1,1.7,2.6]))*.35; q[:,2]=np.mod(q[:,2],9); return q
    a,b=p(t),p(t+.012); d=b-a; bad=np.abs(d[:,2])>1; d[bad]=.01; setstreaks(emb,a,d*1.6+1e-4,er)
HIT=dict(D=[(.98,(0.2,4.6,1.7),260),(1.55,(.4,5.6,2.0),300),(2.55,(-.1,5.9,2.2),320)],E=[(.60,(-.6,3.3,.1),260),(.62,(1.0,3.2,.1),200)],F=[]).get(SHOT,[]); hv=[(rg.normal([0,-1.5,2.6],[3.6,3.0,2.4],(n,3)),rg.uniform(.3,.9,n)) for _,_,n in HIT]
def sparks(t):
    P0=[];D=[]
    for (t0,p,n),(v,lf) in zip(HIT,hv):
        u=t-t0
        if u<0: continue
        k=lf>u; q=np.array(p)+v*u+np.array([0,0,-4.9])*u*u; vv=v+np.array([0,0,-9.8])*u; P0.append(q[k]); D.append(vv[k]*.030)
    P0=np.concatenate(P0) if P0 else np.zeros((0,3)); D=np.concatenate(D) if D else np.zeros((0,3)); setstreaks(spk,P0,D,np.full(len(P0),.004))
dust,T,P=tree('dust'); T.nodes.clear(); N=T.nodes.new; o_=N('ShaderNodeOutputMaterial'); df=N('ShaderNodeBsdfDiffuse'); df.inputs[0].default_value=(.42,.36,.31,1); tl=N('ShaderNodeBsdfTranslucent'); tl.inputs[0].default_value=(.55,.46,.38,1); a1=N('ShaderNodeAddShader'); T.links.new(df.outputs[0],a1.inputs[0]); T.links.new(tl.outputs[0],a1.inputs[1]); tr=N('ShaderNodeBsdfTransparent'); mx=N('ShaderNodeMixShader'); uvn=N('ShaderNodeTexCoord'); oi=N('ShaderNodeObjectInfo'); nt=N('ShaderNodeTexNoise'); nt.noise_dimensions='4D'; nt.inputs['Scale'].default_value=2.6; nt.inputs['Detail'].default_value=9; nt.inputs['Roughness'].default_value=.62; T.links.new(uvn.outputs['UV'],nt.inputs['Vector']); mw=N('ShaderNodeMath'); mw.operation='MULTIPLY'; mw.inputs[1].default_value=90; T.links.new(oi.outputs['Random'],mw.inputs[0]); T.links.new(mw.outputs[0],nt.inputs['W']); vd=N('ShaderNodeVectorMath'); vd.operation='DISTANCE'; vd.inputs[1].default_value=(.5,.5,0); T.links.new(uvn.outputs['UV'],vd.inputs[0]); r1=N('ShaderNodeMapRange'); T.links.new(vd.outputs['Value'],r1.inputs[0]); r1.inputs[1].default_value=.5; r1.inputs[2].default_value=.05; r1.interpolation_type='SMOOTHSTEP'; r2=N('ShaderNodeMapRange'); T.links.new(nt.outputs[0],r2.inputs[0]); r2.inputs[1].default_value=.36; r2.inputs[2].default_value=.72; m1=N('ShaderNodeMath'); m1.operation='MULTIPLY'; T.links.new(r1.outputs[0],m1.inputs[0]); T.links.new(r2.outputs[0],m1.inputs[1]); m2=N('ShaderNodeMath'); m2.operation='MULTIPLY'; T.links.new(m1.outputs[0],m2.inputs[0]); T.links.new(oi.outputs['Alpha'],m2.inputs[1]); T.links.new(m2.outputs[0],mx.inputs[0]); T.links.new(tr.outputs[0],mx.inputs[1]); T.links.new(a1.outputs[0],mx.inputs[2]); T.links.new(mx.outputs[0],o_.inputs[0])
DU=[]
for i in range({'E':46,'D':26,'B':10,'F':12,'C':8}.get(SHOT,0)):
    me=bpy.data.meshes.new('d'); me.from_pydata([(-1,-1,0),(1,-1,0),(1,1,0),(-1,1,0)],[],[(0,1,2,3)]); uv=me.uv_layers.new(); [setattr(uv.data[j],'uv',u) for j,u in enumerate([(0,0),(1,0),(1,1),(0,1)])]; me.materials.append(dust); o=bpy.data.objects.new('d',me); C.objects.link(o); o.visible_shadow=False; an=rnd.uniform(0,6.28); DU.append((o,an,rnd.uniform(.5,1.2),rnd.uniform(0,6),rnd.random()))
def dusts(t,cam):
    for o,an,sp,ro,u in DU:
        if SHOT=='E': q=max(0,t-.6); r=1.0+7*sp*(1-math.exp(-q*2.6)); p=V((.2+math.cos(an)*r,3.3+math.sin(an)*r*.9,.3+u*2.6*(1-math.exp(-q*2.2)))); sz=.4+2.6*(1-math.exp(-q*2.5)); al=0 if t<.6 else .75*math.exp(-q*.7)
        else: p=V((math.cos(an)*(3+6*sp)+t*.5,7+math.sin(an)*5*sp,.5+u*.7)); sz=1.8+u*1.4; al=.34
        o.location=p; o.rotation_euler=((cam-p).to_track_quat('Z','Y')@Q((0,0,1),ro+t*.2)).to_euler(); o.scale=(sz,)*3; o.color=(1,1,1,al)
ST=[]
if SHOT=='E':
    L=[m for n in('rock_07','rock_09','rock_moss_set_01') for m in lib(n)]
    for i in range(110):
        o=bpy.data.objects.new('st',rnd.choice(L)); C.objects.link(o); an=rnd.uniform(0,6.28); ST.append((o,V((math.cos(an)*rnd.uniform(1,6),math.sin(an)*rnd.uniform(1,5)-2.6,rnd.uniform(2.5,8))),V((rnd.uniform(-1,1.4),3.2+rnd.uniform(-.8,.8),0)),rnd.uniform(.05,.3),V((rnd.random(),rnd.random(),rnd.random())).normalized(),rnd.uniform(3,14)))
def stones(t):
    for o,v,p,sc,ax,w in ST: u=max(0,t-.6); o.location=p+v*u+V((0,0,-4.9*u*u)) if u>0 else (0,0,-50); o.rotation_mode='QUATERNION'; o.rotation_quaternion=Q(ax,w*u); o.scale=(sc,)*3
# ---------- sky, sun, air
SKY=os.environ.get('SKY','kloppenheim_06_puresky'); w=bpy.data.worlds.new('w'); S.world=w; w.use_nodes=True; T=w.node_tree; bg=T.nodes['Background']; en=T.nodes.new('ShaderNodeTexEnvironment'); en.image=bpy.data.images.load(f'{A}/hdr/{SKY}.hdr'); im=en.image; iw,ih=im.size; px=np.empty(iw*ih*4,np.float32); im.pixels.foreach_get(px); lum=px.reshape(ih,iw,4)[:,:,:3].sum(2); s8=lum[:ih//8*8,:iw//8*8].reshape(ih//8,8,iw//8,8).mean((1,3)); s8[:ih//16]=0; j,i=np.unravel_index(np.argmax(s8),s8.shape); u=(i+.5)/s8.shape[1]; el=((j+.5)/s8.shape[0]-.5)*180; print('SUN in sky u',u,'elevation',el,'max',s8.max())
az=-(u-.5)*360      # (Blender: u=.5 looks along +X? the picture's middle is -Y... set by turning until the sun stands over +Y, right of the giant)
mp=T.nodes.new('ShaderNodeMapping'); tc=T.nodes.new('ShaderNodeTexCoord'); T.links.new(tc.outputs['Generated'],mp.inputs[0]); T.links.new(mp.outputs[0],en.inputs[0]); T.links.new(en.outputs[0],bg.inputs[0])
SAZ={'A':6,'B':-6,'C':24,'D':22,'E':12,'F':10}[SHOT]; ang=math.pi*2*(.5-u)       # direction of picture column u: x=cos(ang) , y=sin(ang) with u=.5 -> +X
want=math.pi/2-rad(SAZ); mp.inputs['Rotation'].default_value=(0,0,ang-want); SE={'A':9,'B':9,'C':14,'D':13,'E':11,'F':15}[SHOT]
hs=T.nodes.new('ShaderNodeHueSaturation'); hs.inputs['Saturation'].default_value=.75; T.links.new(en.outputs[0],hs.inputs['Color']); mu=T.nodes.new('ShaderNodeMix'); mu.data_type='RGBA'; mu.blend_type='MULTIPLY'; mu.inputs[0].default_value=1; mu.inputs[7].default_value=(.82,.92,1.08,1); T.links.new(hs.outputs[0],mu.inputs[6]); T.links.new(mu.outputs[2],bg.inputs[0]); bg.inputs[1].default_value=float(os.environ.get('SKYK','.55'))
sd=V((math.cos(want)*math.cos(rad(SE)),math.sin(want)*math.cos(rad(SE)),math.sin(rad(SE)))); su=bpy.data.objects.new('sun',bpy.data.lights.new('sun','SUN')); C.objects.link(su); su.data.energy=float(os.environ.get('SUNK','6')); su.data.color=(1,.72,.47); su.data.angle=rad(1.2); su.rotation_euler=sd.to_track_quat('Z','Y').to_euler()
rim=bpy.data.objects.new('fill',bpy.data.lights.new('fill','AREA')); C.objects.link(rim); rim.data.shape='DISK'; rim.data.size=7; rim.data.color=(.62,.78,1); rim.data.energy={'C':900,'D':700,'B':90,'E':900,'F':700}.get(SHOT,0)
def air(n,b0,b1,d,col=(.80,.86,.95)):
    m=bpy.data.materials.new(n); m.use_nodes=True; T=m.node_tree; T.nodes.clear(); o=T.nodes.new('ShaderNodeOutputMaterial'); vs=T.nodes.new('ShaderNodeVolumeScatter'); vs.inputs[0].default_value=(*col,1); vs.inputs['Density'].default_value=d; vs.inputs['Anisotropy'].default_value=.55; T.links.new(vs.outputs[0],o.inputs['Volume']); q=[(a,b,c) for a in(b0[0],b1[0]) for b in(b0[1],b1[1]) for c in(b0[2],b1[2])]; ob=meshobj(n,q,[(0,1,3,2),(4,6,7,5),(0,4,5,1),(2,3,7,6),(0,2,6,4),(1,5,7,3)],m); return ob
FOG=float(os.environ.get('FOG','1')); air('haze',(-3000,-600,-40),(3000,5000,420),.00042*FOG); air('mist',(-240,-90,-10),(240,400,26),.0030*FOG); air('low',(-90,-60,-8),(90,150,1.6),.018*FOG)
# ---------- the camera
cam=bpy.data.objects.new('cam',bpy.data.cameras.new('cam')); C.objects.link(cam); S.camera=cam; cd=cam.data; cd.clip_end=9000; cd.clip_start=.05; cd.sensor_width=36
def view(t):     # place, look at, lens, shake, focus distance (0: all sharp), f-number
    sh=lambda k,f=9:V((NZ.noise(V((t*f,1,0))),NZ.noise(V((t*f,5,0))),NZ.noise(V((t*f,9,0)))))*k
    if SHOT=='A': return V((2.2-t*.5,-17.5+t*1.6,2.3+t*.55)),V((-5,60,12+t*1.2)),27,sh(.03,1.5),0,8
    if SHOT=='B': return V((-1.15+t*.12,-3.6+t*.35,.55+t*.1)),V((.35,8,2.75+t*.25)),30,sh(.03+.05*max(0,math.sin(t*6))**6,7),kf(t,(0,3.7),(1.0,3.7),(1.6,18)),2.4
    if SHOT=='C': return V((1.5-t*.35,2.3+t*.75,3.1)),V((.05,8.0,5.6-.25*ease((t-.6)*3))),40,sh(.02+.16*ease((t-.7)*5),14),5.4-t*.6,2.8
    if SHOT=='D': an=rad(-62+t*20); c=V((0,5.2,1.6)); return c+V((math.sin(an)*7.4,-math.cos(an)*7.4,-.55+t*.25)),c+V((.1,.5,1.15)),25,sh(.07+.22*sum(math.exp(-(t-h[0])*7) for h in HIT if t>=h[0]),12),0,8
    if SHOT=='E': return V((.5,-4.6-t*.35,.42)),V((.15,6.5,2.9-.6*ease((t-.3)*3))),19,sh(.05+(.45*math.exp(-(t-.6)*5) if t>=.6 else 0),15),0,8
    return V((-4.6+t*.35,-.6+t*.3,2.1+t*.25)),V((.1,6.4,5.0+t*.35)),26,sh(.03,3),0,8
for i,t in enumerate(TS):
    p,l,ln,sk,fo,fn=view(t); cam.location=p+sk*.4; cam.rotation_mode='QUATERNION'; q=(l+sk*2-cam.location).to_track_quat('-Z','Y'); cam.rotation_quaternion=q; cd.lens=ln; cam.keyframe_insert('location',frame=i-1); cam.keyframe_insert('rotation_quaternion',frame=i-1)
# ---------- render
R=S.render; R.engine='CYCLES'; cy=S.cycles; cy.device='CPU'; cy.samples=SPP; cy.use_adaptive_sampling=True; cy.adaptive_threshold=.03; cy.use_denoising=True; cy.denoiser='OPENIMAGEDENOISE'; cy.max_bounces=5; cy.diffuse_bounces=2; cy.glossy_bounces=2; cy.transmission_bounces=2; cy.volume_bounces=0; cy.transparent_max_bounces=24; cy.sample_clamp_indirect=4; cy.sample_clamp_direct=40; cy.caustics_reflective=cy.caustics_refractive=False; cy.use_light_tree=True
R.use_motion_blur=True; R.motion_blur_shutter=.5; R.resolution_x=W; R.resolution_y=H; R.use_persistent_data=True; R.image_settings.file_format='OPEN_EXR'; R.image_settings.color_mode='RGB'; R.image_settings.exr_codec='DWAA'; S.view_settings.view_transform='Standard'
os.makedirs(O,exist_ok=True)
import time
for f in FRAMES:
    t0=time.time(); t=f/FPS; S.frame_set(f); p,l,ln,sk,fo,fn=view(t); cd.dof.use_dof=fo>0; cd.dof.focus_distance=max(.1,fo); cd.dof.aperture_fstop=fn
    banners(t+3); embers(t+4); sparks(t); dusts(t,cam.location.copy()); stones(t)
    if HERO: dotrail(t); hk={'A':0,'B':kf(t,(0,0),(.35,0),(1.0,1))}.get(SHOT,1); HK.inputs[1].default_value=34*hk; hl.data.energy=170*hk*(1+.15*math.sin(t*37))
    if BOSS: ml.location=ga.matrix_world@ga.pose.bones[hb].tail; ml.data.energy={'C':kf(t,(0,20),(.6,40),(.95,900)),'B':30}.get(SHOT,220)
    rim.location=cam.location+V((-3,-1,4)); rim.rotation_euler=(rim.location-V((0,6,3))).to_track_quat('Z','Y').to_euler()
    R.filepath=f'{O}/{SHOT}_{f:04d}.exr'; bpy.ops.render.render(write_still=True); print('DONE',SHOT,f,round(time.time()-t0,1),'s',flush=True)
