# The next game's teaser by daylight, path traced: blender -b --python city.py -- ASSETS OUT SHOT first,count,step W H SPP
import bpy,sys,os,math,random,numpy as np
from mathutils import Vector as V,Quaternion as Q,Matrix as M,noise as NZ
A,O,SHOT,FR,W,H,SPP=sys.argv[sys.argv.index('--')+1:]; W,H,SPP=int(W),int(H),int(SPP); FPS=30
LEN=dict(A=3.4,B=2.6,C=2.4,D=2.4,E=3.2,F=1.8,G=2.4); NF=int(LEN[SHOT]*FPS); a,c,s=map(int,FR.split(',')); FRAMES=[f for f in range(a,NF,s)][:c]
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

def gait(t,k=1): return math.sin(t*6.283*k)
# ---------- the city: "Modern City Block", turned so that the side street runs along +Y from his feet
JX,JY,JR=-50.2,-189.4,rad(-39.5); ct=load(A+'/block.glb','city'); ct['root'].scale=(.01,)*3; ct['root'].rotation_euler=(0,0,JR); cR=M.Rotation(JR,3,'Z'); v0=cR@V((JX,JY,0)); ct['root'].location=(-v0.x,-v0.y,0); bpy.context.view_layer.update()
for o in ct['mesh']:
    if (o.matrix_world@V(o.bound_box[0])-(cR@V((150,-20,0))+ct['root'].location)).length<70 and max((o.matrix_world@V(b)).x for b in o.bound_box)-min((o.matrix_world@V(b)).x for b in o.bound_box)<45: o.hide_render=True
dg=bpy.context.evaluated_depsgraph_get()
def gray(x,y,top=4.0): h=S.ray_cast(dg,V((x,y,top)),V((0,0,-1))); return h[1].z if h[0] else 0.0
G0=gray(0,0); ct['root'].location.z-=G0; bpy.context.view_layer.update(); dg=bpy.context.evaluated_depsgraph_get(); GX0,GY0,GST=-32,-26,.4; GZ=np.array([[gray(GX0+i*GST,GY0+j*GST) for i in range(160)] for j in range(210)]); GZ[GZ>3.2]=0
def gz(x,y): u=min(158.9,max(0,(x-GX0)/GST)); v=min(208.9,max(0,(y-GY0)/GST)); i,j=int(u),int(v); u-=i; v-=j; return float((GZ[j,i]*(1-u)+GZ[j,i+1]*u)*(1-v)+(GZ[j+1,i]*(1-u)+GZ[j+1,i+1]*u)*v)
def gsoft(x,y,r=.8): return sum(gz(x+a*r,y+b*r) for a in(-1,0,1) for b in(-1,0,1))/9
print('ground',G0,[(x,y,round(gz(x,y),2)) for x,y in((0,5),(0,10),(0,20),(0,30),(3,5),(-3,5),(3,10),(-3,10),(0,-10))])
for o in ct['mesh']:
    for sl in o.material_slots:
        m=sl.material
        if not m or m.get('seen'): continue
        m['seen']=1; P=next((n for n in m.node_tree.nodes if n.type=='BSDF_PRINCIPLED'),None); nm=next((l.from_node.image.name for l in m.node_tree.links if P and l.to_socket==P.inputs['Base Color'] and l.from_node.type=='TEX_IMAGE'),''); print('CITYMAT',m.name,nm,[l.to_socket.name for l in m.node_tree.links if l.to_node==P])
# ---------- who does what, second by second. Everyone's own front is -Y; the hero is turned to look along +Y, the street the giant comes down
HERO=dict(
 A=dict(clip='idle',time=lambda t:.3+t*.6,at=lambda t:(0,0,0),yaw=180,sword='low'),
 B=dict(clip='walk',time=lambda t:.1+t*.92,at=lambda t:(0,-3.0+t*1.32,0),yaw=180,sword='drag'),
 C=dict(clip='idle',time=lambda t:.2+t*.5,at=lambda t:(0,0,0),yaw=180,sword='low'),
 E=dict(clip='combo',time=lambda t:.15+t*1.14,at=lambda t:(-.2,kf(t,(0,1.6),(3.2,3.0)),0),yaw=180,sword='clip'),
 F=None,D=dict(clip='idleh',time=lambda t:t*.6,at=lambda t:(.9,-1.2,0),yaw=180,sword='low'),
 G=dict(clip='combo',time=lambda t:1.08+t*.19,at=lambda t:(kf(t,(0,-1.4),(2.4,-.45)),kf(t,(0,3.4),(2.4,7.4)),kf(t,(0,3.0),(2.4,5.3))),yaw=180,sword='clip'))[SHOT]
BOSS=dict(A=None,B=None,C=None,D=lambda t:(kf(t,(0,3.4),(2.4,1.2)),kf(t,(0,30),(2.4,17)),0),E=None,F=lambda t:(0,11,0),G=lambda t:(.6,12.4,0))[SHOT]; BZ=1.45
def bossturn(t):
    if SHOT=='D': w=math.sin(t*5.2); return kf(t,(0,14),(1.3,10),(1.7,-8),(2.1,16)),4,kf(t,(0,0),(1.6,10),(2.0,-20)),kf(t,(0,4),(1.6,4),(1.95,30)),-26*w-14,-26,26*w-14,-26,9*w,-24*w,26*max(0,w),24*w,26*max(0,-w)
    if SHOT=='F': return kf(t,(0,-10),(.5,-18),(.85,16),(1.8,20)),kf(t,(0,0),(.9,8)),kf(t,(0,0),(.5,8),(.9,-24),(1.8,-28)),kf(t,(0,0),(.5,0),(.8,36),(1.8,31)),kf(t,(0,-10),(.9,-38)),-34,kf(t,(0,-10),(.9,-38)),-34,4*math.sin(t*38)*ease((t-.7)*4),0,0,0,0
    return kf(t,(0,-4),(2.4,-15)),-6,-15,26,kf(t,(0,-50),(2.4,-105)),-42,kf(t,(0,-20),(2.4,-66)),-50,kf(t,(0,8),(2.4,-6)),0,0,0,0
MON=dict(E=[('scary',lambda t:(kf(t,(0,.4),(.95,.25),(1.25,.9)),kf(t,(0,6.6),(.9,4.0),(1.25,5.2),(3.2,5.6)),0),lambda t:0,1.0),('crawler',lambda t:(kf(t,(0,-6.5),(1.65,-1.5),(2.2,-3.4)),kf(t,(0,9),(1.65,4.9),(2.2,6.4)),kf(t,(0,0),(1.1,0),(1.45,.9),(1.75,.5),(2.2,0))),lambda t:32,1.0),('scary',lambda t:(kf(t,(0,4.6),(2.6,1.0),(3.2,1.6)),kf(t,(0,15),(1.6,10),(2.6,5.5),(3.2,6.6)),0),lambda t:-22,1.08)],
 D=[('crawler',lambda t:(-3.4+t*.6,26-t*7.6,0),lambda t:4,1.0),('crawler',lambda t:(6.2-t*.9,31-t*8.2,0),lambda t:-6,1.1),('scary',lambda t:(-1.2+t*.2,24-t*3.6,0),lambda t:2,1.05)]).get(SHOT,[])

SRC=dict(combo=dict(Hips='Hips',Spine='Spine',Spine1='Spine1',Spine2='Spine2',Neck='Neck',Head='Head',**{f'{s}{b}':f'{s}{b}' for s in('Left','Right') for b in ['Shoulder','Arm','ForeArm','Hand','UpLeg','Leg','Foot','ToeBase']+[f'Hand{f}{i}' for f in('Index','Middle','Ring','Pinky','Thumb') for i in(1,2,3)]}),
 solus=dict(Hips='Hips',Spine='Spine',Spine1='Spine 1',Spine2='Chest',Neck='Neck',Head='Head',**{f'{s}{b}':f'{x}_{s[0]}' for s in('Left','Right') for b,x in(('Shoulder','Shoulder'),('Arm','Upper_Arm'),('ForeArm','Lower_Arm'),('Hand','hand'),('UpLeg','Upper_Leg'),('Leg','Lower_Leg'),('Foot','Foot'))}))
CH=dict(Spine='Spine1',Spine1='Spine2',Spine2='Neck',Neck='Head',Shoulder='Arm',Arm='ForeArm',ForeArm='Hand',Hand='HandMiddle1',UpLeg='Leg',Leg='Foot',Foot='ToeBase')
SW=[]; path=[]; up3=V((0,0,1))
if HERO:
    with bpy.data.libraries.load(os.environ.get('HEROB',A+'/hero.blend')) as (fr,to): to.objects=[n for n in fr.objects if n in('rig','body','trousers','boots','wraps','shirt','belt','hair','sheath','sheathband')]
    for o in to.objects: C.objects.link(o)
    ka=bpy.data.objects['rig']; 
    for pb in ka.pose.bones: pb.matrix_basis=M()
    k=empty('heroplace'); ka.parent=k; clip=HERO['clip']; lib_='combo' if clip=='combo' else 'solus'; X=load(f'{A}/{lib_}.glb','src'); xa=X['arm']
    if lib_=='solus':
        want=dict(walk='anim_walk_2_root',idle='anim_idle_Object',idleh='anim_idle_heavy_weapon')[clip]; ac=next(a_ for a_ in bpy.data.actions if want in a_.name); xa.animation_data.action=ac; print('CLIP',ac.name,ac.frame_range[:])
    MAP={p:find(xa,q) for p,q in SRC[lib_].items()}; print('MAP missing',[p for p,q in MAP.items() if not q]); MAP={p:q for p,q in MAP.items() if q}; bpy.context.view_layer.update()
    rest=lambda o,n:o.matrix_world@o.data.bones[n].head_local
    AL={}
    for p in MAP:
        sd=p[:4] if p.startswith('Left') else p[:5] if p.startswith('Right') else ''; b=p[len(sd):]; nx=sd+CH[b] if b in CH else (p[:-1]+str(int(p[-1])+1) if p[-1] in '12' else None)
        n2=MAP.get(nx) if nx else None
        if nx and nx.endswith('HandMiddle1') and not n2: n2=find(xa,'Middle_'+sd[0])
        if nx and nx.endswith('ToeBase') and not n2: n2=find(xa,'Toes_'+sd[0])
        AL[p]=(rest(ka,nx)-rest(ka,p)).rotation_difference(rest(xa,n2)-rest(xa,MAP[p])) if nx and n2 and nx in ka.data.bones else None
    for p in MAP:
        if AL[p] is None: AL[p]=AL.get(p[:-1]+'2') if p[-1]=='3' else Q()
    for p in MAP:
        if p in('Hips','Spine','Spine1','Spine2','Neck','Head') or p.endswith(('Shoulder','Foot','ToeBase')): AL[p]=Q()
    qr=lambda o,n:(o.matrix_world@o.data.bones[n].matrix_local).to_quaternion(); R1={p:qr(ka,p) for p in MAP}; R2={p:qr(xa,q) for p,q in MAP.items()}; rs=rest(ka,'Hips').z/rest(xa,MAP['Hips']).z; print('hip ratio',rs)
    def pts(o): e=o.evaluated_get(bpy.context.evaluated_depsgraph_get()); m=e.to_mesh(); p=np.empty(len(m.vertices)*3); m.vertices.foreach_get('co',p); p=p.reshape(-1,3); e.to_mesh_clear(); w=np.array(e.matrix_world); return p@w[:3,:3].T+w[:3,3]
    if lib_=='combo': sw=next(o for o in X['mesh'] if o.name.startswith('Object_8'))
    B=Baker(ka); H0=None; curl={}
    def fingers(sd,deg):
        for f in('Index','Middle','Ring','Pinky'):
            for i in(1,2,3): curl[f'{sd}Hand{f}{i}']=(1 if sd=='Left' else -1)*deg
    if lib_=='solus': fingers('Right',72); fingers('Left',30)
    LQ=np.log(2)
    clen=(xa.animation_data.action.frame_range[1])/FPS*(1 if lib_=='combo' else 1)
    for t in TS:
        u=HERO['time'](t); lap=0
        if clip!='combo': lap=int(u//clen); u=u%clen
        seek(u); D={p:(xa.matrix_world@xa.pose.bones[q].matrix).to_quaternion()@R2[p].inverted() for p,q in MAP.items()}; 
        if lib_=='solus':       # his own straight back; from the recording only how it sways
            TOR=('Hips','Spine','Spine1','Spine2','Neck','Head','LeftShoulder','RightShoulder'); now={p:D[p]@R2[p] for p in TOR if p in D}
            if t==TS[0]:
                seek(clen*.02); REF={p:(xa.matrix_world@xa.pose.bones[MAP[p]].matrix).to_quaternion() for p in now}; seek(u)
        def fun(n,w):
            r=D[n]@AL[n]@R1[n] if n in D else None
            if lib_=='solus' and n in now: r=Q((1,0,0),rad({'Spine':2.5,'Spine1':2,'Neck':1}.get(n,0)+(2 if clip=='walk' else 0)))@(now[n]@REF[n].inverted())@R1[n]
            if n in curl:       # close the hand round its own knuckle line
                b=ka.data.bones[n]; sd='Left' if n[0]=='L' else 'Right'; ax=(w if r is None else r)@b.matrix_local.to_quaternion().inverted()@V((0,1,0)); r=Q(ax,rad(curl[n]))@(w if r is None else r)
            if SHOT=='C' and n=='Head': r=Q((0,0,1),rad(kf(t,(0,-24),(.5,-24),(1.5,2))))@Q((1,0,0),rad(kf(t,(0,16),(.5,16),(1.5,-1))))@r
            if SHOT=='C' and n=='Neck': r=Q((0,0,1),rad(kf(t,(0,-10),(.5,-10),(1.5,0))))@r
            return r
        d0=(xa.matrix_world@xa.pose.bones[MAP['Hips']].head)-rest(xa,MAP['Hips']); H0=H0 or d0.copy(); dv=V(((d0.x-H0.x)*(.6 if clip=='combo' else 1),(d0.y-H0.y)*(.6 if clip=='combo' else 0),d0.z if clip=='combo' else d0.z-H0.z))*rs; lo=ka.data.bones['Hips'].matrix_local.to_3x3().inverted()@dv; B.frame(fun,{'Hips':lo})
        if lib_=='combo': P=pts(sw); m=P.mean(0); ev,ax=np.linalg.eigh(np.cov((P-m).T)); d=V(ax[:,2]); hd=xa.matrix_world@xa.pose.bones[MAP['RightHand']].head; SW.append((d if d.dot(V(m)-hd)>0 else -d,V(ax[:,1])))
        else: SW.append(({'low':V((-.30,-.36,-.88)),'drag':V((-.13,.80,-.60))}[HERO['sword']].normalized(),V((1,.1,0))))
    B.done('heroact')
    for o in X['objs']+[X['root']]: bpy.data.objects.remove(o)
    rt=min(ka.data.bones[x+'ToeBase'].head_local.z for x in('Left','Right')); ZF=[]
    for i in range(len(TS)):
        S.frame_set(i-1); ZF.append(rt-min(min((ka.matrix_world@ka.pose.bones[x+'ToeBase'].head).z for x in('Left','Right')),min((ka.matrix_world@ka.pose.bones[x+'Foot'].head).z-ka.data.bones['LeftFoot'].head_local.z+rt for x in('Left','Right'))))
    ZF=np.array(ZF); print('foot lift',ZF.min().round(3),ZF.max().round(3)); ZF=np.convolve(np.pad(ZF,3,'edge'),np.ones(7)/7,'valid') if clip!='combo' else np.full(len(ZF),np.median(ZF[:]) if 0 else float(np.clip(ZF.max(),-.3,.3)) if 0 else 0.0)
    def hat(t): x,y,z=HERO['at'](t); i=min(max(t*FPS+1,0),len(ZF)-1.001); q=int(i); return V((x,y,z+gsoft(x,y,.4)+ZF[q]+(ZF[q+1]-ZF[q])*(i-q)))
    for i,(d,n) in enumerate(SW):
        S.frame_set(i-1); g=(ka.matrix_world@ka.pose.bones['RightHandMiddle1'].head)*.62+(ka.matrix_world@ka.pose.bones['RightHand'].head)*.38; kn=((ka.matrix_world@ka.pose.bones['RightHandMiddle2'].head)-(ka.matrix_world@ka.pose.bones['RightHandMiddle1'].head)); g=g+kn*.55; y=d.normalized(); x=(n-y*n.dot(y)).normalized()
        if path and x.dot(path[-1][2])<0: x=-x
        path.append((g,y,x))
    HY=yaw(HERO['yaw']); keyobj(k,lambda t:(hat(t),HY,1))
def beast(name,glb,at,turn,scale,fun,loopt=0):
    G=load(f'{A}/{glb}.glb',name); g=empty(name+'place'); G['root'].parent=g; ga=G['arm']; ln=ga.animation_data.action.frame_range[1]/FPS; BB=Baker(ga); G['turns']=0
    for t in TS: seek((t*1.3+loopt)%ln); BB.frame(fun(ga,t))
    BB.done(name+'act'); lo=min(p.z for o in G['mesh'] for p in [o.matrix_world@V(b) for b in o.bound_box]); G['place']=g; keyobj(g,lambda t:(V(at(t))+V((0,0,gsoft(*at(t)[:2],1.0))),yaw(turn(t)),scale)); return G
if BOSS:
    def bf(ga,t):
        r=bossturn(t); F=lambda n:find(ga,n); I={F('b_Spine_Middle01'):0,F('b_Neck'):1,F('b_Head'):2,F('b_Mouth_Lower'):3,F('b_UpperArm_Big_R'):4,F('b_LowerArm_Big_R'):5,F('b_UpperArm_Big_L'):6,F('b_LowerArm_Big_L'):7,F('b_Thigh_R'):9,F('b_Thigh_L'):11}
        for x,q_ in(('R',10),('L',12)): I[ga.data.bones[F('b_Thigh_'+x)].children[0].name]=q_
        
        I.pop(None,None)
        if t==TS[0]: print('BOSS',I,[b.name for b in ga.data.bones if 'eg' in b.name or 'high' in b.name or 'oot' in b.name])
        return lambda n,w:(Q((1,0,0),rad(r[I[n]]))@(Q((0,0,1),rad(r[8])) if I[n]==0 else Q())@w) if n in I else None
    G=beast('boss','solani',BOSS,lambda t:0,BZ,bf); ga=G['arm']
ML=[]
for i,(nm,at,tu,sc) in enumerate(MON):
    ph=i*.37
    if nm=='scary':
        def ff(ga,t,ph=ph): w=gait(t+ph,1.7); T_={'CATRigLLeg1':(-34*w-10,0),'CATRigRLeg1':(34*w-10,0),'CATRigLLeg2':(26*max(0,w)+8,0),'CATRigRLeg2':(26*max(0,-w)+8,0),'CATRigSpine1':(20,4*w),'CATRigLArm1':(-38+14*w,0),'CATRigRArm1':(-38-14*w,0)}; J={find(ga,a_):v for a_,v in T_.items()}; return lambda n,q:Q((1,0,0),rad(J[n][0]))@Q((0,0,1),rad(J[n][1]))@q if n in J else None
        ML.append(beast(f'm{i}','scary',at,tu,.80*sc,ff,ph))
    else:
        def ff(ga,t,ph=ph):
            w=gait(t+ph,2.3); w2=gait(t+ph+.12,2.3); T_={'L_leg':34*w,'R_leg':34*w2,'L_frontarm':-32*w2,'R_frontarm':-32*w,'L_arm':-22*w,'R_arm':-22*w2,'spine':8*w,'neck':-6-6*w,'jaw':20+8*w,'L_Knee':-16*w,'R_Knee':-16*w2}; J={find(ga,a_):v for a_,v in T_.items()}; return lambda n,q:Q((1,0,0),rad(J[n]))@q if n in J else None
        ML.append(beast(f'm{i}','crawler',at,tu,.0155*sc,ff,ph))
# ---------- materials
def tree(n): m=bpy.data.materials.new(n); m.use_nodes=True; T=m.node_tree; return m,T,T.nodes['Principled BSDF']
def img(T,path,sc,col,vec):
    t=T.nodes.new('ShaderNodeTexImage'); t.image=bpy.data.images.load(path,check_existing=True); t.image.colorspace_settings.name='sRGB' if col else 'Non-Color'; t.projection='BOX'; t.projection_blend=.3; mp=T.nodes.new('ShaderNodeVectorMath'); mp.operation='SCALE'; mp.inputs['Scale'].default_value=1/sc; T.links.new(vec,mp.inputs[0]); T.links.new(mp.outputs[0],t.inputs[0]); return t.outputs[0]
def glow(n,col,k,alpha=False):
    m=bpy.data.materials.new(n); m.use_nodes=True; T=m.node_tree; T.nodes.clear(); o=T.nodes.new('ShaderNodeOutputMaterial'); e=T.nodes.new('ShaderNodeEmission'); e.inputs[0].default_value=(*col,1); e.inputs[1].default_value=k
    if alpha: at=T.nodes.new('ShaderNodeAttribute'); at.attribute_name='a'; tr=T.nodes.new('ShaderNodeBsdfTransparent'); mx=T.nodes.new('ShaderNodeMixShader'); T.links.new(at.outputs['Fac'],mx.inputs[0]); T.links.new(tr.outputs[0],mx.inputs[1]); T.links.new(e.outputs[0],mx.inputs[2]); T.links.new(mx.outputs[0],o.inputs[0])
    else: T.links.new(e.outputs[0],o.inputs[0])
    m['e']=1; return m
def meshobj(n,v,f,mat,smooth=False):
    me=bpy.data.meshes.new(n); me.from_pydata([tuple(p) for p in v],[],[tuple(q) for q in f]); me.materials.append(mat); o=bpy.data.objects.new(n,me); C.objects.link(o)
    if smooth: me.polygons.foreach_set('use_smooth',[True]*len(me.polygons))
    return o

# asphalt close to the camera: a scanned road over the model's own, with its cracks and stains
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

def rockmat(n,tex,sc,dark=1,sat=.6):
    m,T,P=tree(n); L=T.links.new; N=T.nodes.new; po=N('ShaderNodeNewGeometry').outputs['Position']; pa=lambda k_:f'{A}/tex/{tex}_{k_}.jpg'; h=N('ShaderNodeHueSaturation'); h.inputs['Saturation'].default_value=sat; h.inputs['Value'].default_value=dark; L(img(T,pa('diff'),sc,1,po),h.inputs['Color']); L(h.outputs[0],P.inputs['Base Color']); L(img(T,pa('rough'),sc,0,po),P.inputs['Roughness']); b=N('ShaderNodeBump'); b.inputs['Strength'].default_value=.7; b.inputs['Distance'].default_value=.02; L(img(T,pa('disp'),sc,0,po),b.inputs['Height']); L(b.outputs[0],P.inputs['Normal']); return m
def putm(n,x,y,sc,sink=.05,rot=None):
    L=lib(n)
    if not L: return
    o=bpy.data.objects.new(n,rnd.choice(L)); C.objects.link(o); o.location=(x,y,gz(x,y)-sink*sc); o.rotation_euler=rot or (rnd.uniform(-.5,.5),rnd.uniform(-.5,.5),rnd.uniform(0,6.3)); o.scale=(sc*rnd.uniform(.8,1.25),)*3; return o
conc=rockmat('concrete','aerial_rocks_02',5,1.0,.25)
for i in range(330):      # broken stone and grit on the road
    r=2.4+26*rnd.random()**1.2; an=rnd.uniform(0,6.283); x,y=r*math.cos(an),r*math.sin(an)+6
    if abs(x)<1.0 and y<9 and rnd.random()<.8: continue
    o=putm(rnd.choice(['rock_07','rock_09']),x,y,rnd.choice([.05,.07,.09,.12,.2,.34]) if abs(x)<7 else rnd.uniform(.1,.6),.1)
    if o and rnd.random()<.7: o.data=o.data.copy() if 0 else o.data
trees=lib('tree_small_02') or lib('island_tree_01')
if os.path.exists(f'{A}/models/tree_small_02/tree_small_02.gltf'):
    l=load(f'{A}/models/tree_small_02/tree_small_02.gltf','tree0'); [setattr(o,'hide_render',True) for o in l['mesh']]
    for x,y in[(8.5,14),(-14.8,12),(9.2,25),(-15.4,24),(9.8,37),(-16,38),(10.4,50),(-16.6,52),(11,-14),(-22,-9),(21,-22),(-31,-18)]:
        z=gz(x,y); a_=rnd.uniform(0,6.3); s_=rnd.uniform(1.2,1.7)
        for o in l['mesh']: q=bpy.data.objects.new('tr',o.data); C.objects.link(q); q.matrix_world=M.Translation((x,y,z))@M.Rotation(a_,4,'Z')@M.Scale(s_,4)@o.matrix_world
CARP=os.environ.get('CARP','')
if CARP and os.path.exists(CARP):
    l=load(CARP,'car0'); bb=[o.matrix_world@V(b) for o in l['mesh'] for b in o.bound_box]; ln_=max(p.x for p in bb)-min(p.x for p in bb); lw=max(p.y for p in bb)-min(p.y for p in bb); mz=min(p.z for p in bb); print('CAR size',ln_,lw,mz); ks=4.6/max(ln_,lw); l['root'].scale=(ks,)*3; CXY=(4.9,10.5); ha=rad(-14); fd=V((math.sin(ha),-math.cos(ha),0)); z1=gsoft(CXY[0]+fd.x*1.4,CXY[1]+fd.y*1.4,.4); z2=gsoft(CXY[0]-fd.x*1.4,CXY[1]-fd.y*1.4,.4); l['root'].rotation_mode='QUATERNION'; l['root'].rotation_quaternion=yaw(math.degrees(ha))@Q((1,0,0),math.atan2(z1-z2,2.8))@(Q() if lw>ln_ else yaw(90)); l['root'].location=(*CXY,(z1+z2)/2-mz*ks)
if os.path.exists(A+'/bike.glb'):
    l=load(A+'/bike.glb','bike'); l['root'].scale=(.0063,)*3; l['root'].location=(-6.6,2.2,gsoft(-6.6,2.2,.4)); l['root'].rotation_euler=(0,rad(-9),rad(28))
# ---------- his sword: long, one edge, dark steel, a thin cold-blue line in it
def blademesh(L=1.08,w=.030,th=.0065,curve=.045):
    v=[];f=[];n=40
    for i in range(n):
        u=i/(n-1); y=.13+L*u; cx=curve*(u*u-.25*u)*1.3; ww=w*(1-.28*u)*(1 if u<.955 else max(.02,(1-u)/.045)); t_=th*(1-.35*u); sh=-ww*.25; v+=[(cx-ww/2,y+(0 if u<.955 else -.0),0),(cx+sh*.2,y,t_/2),(cx+ww/2,y,t_*.36),(cx+ww/2,y,-t_*.36),(cx+sh*.2,y,-t_/2)]
    for i in range(n-1):
        for j in range(5): f.append((i*5+j,i*5+(j+1)%5,i*5+5+(j+1)%5,i*5+5+j))
    f.append((0,1,2,3,4)); return v,f
if HERO:
    stl,T,P=tree('blade'); P.inputs['Base Color'].default_value=(.20,.205,.22,1); P.inputs['Metallic'].default_value=1; tc=T.nodes.new('ShaderNodeTexCoord'); nt=T.nodes.new('ShaderNodeTexNoise'); nt.inputs['Scale'].default_value=30; nt.inputs['Detail'].default_value=5; mp_=T.nodes.new('ShaderNodeMapping'); mp_.inputs['Scale'].default_value=(4,.35,1); T.links.new(tc.outputs['Object'],mp_.inputs[0]); T.links.new(mp_.outputs[0],nt.inputs[0]); mr=T.nodes.new('ShaderNodeMapRange'); mr.inputs[3].default_value=.10; mr.inputs[4].default_value=.34; T.links.new(nt.outputs[0],mr.inputs[0]); T.links.new(mr.outputs[0],P.inputs['Roughness'])
    uvn=T.nodes.new('ShaderNodeAttribute'); uvn.attribute_name='ln'; em=T.nodes.new('ShaderNodeMath'); em.operation='MULTIPLY'; T.links.new(uvn.outputs['Fac'],em.inputs[0]); em.inputs[1].default_value=14; P.inputs['Emission Color'].default_value=(.10,.35,1,1); T.links.new(em.outputs[0],P.inputs['Emission Strength'])
    v,f=blademesh(); bl=meshobj('blade',v,f,stl); he=empty('sword'); bl.parent=he; bl.modifiers.new('b','BEVEL').width=.0006
    # the line: a hair-thin inlay on both faces
    lv=[];lf=[]
    for sgn in(1,-1):
        for i in range(60): u=i/59*.86+.03; y=.13+1.08*u; cx=.045*(u*u-.25*u)*1.3+.0035+math.sin(u*37)*.0010+math.sin(u*91)*.0006; hw=.0009*(1-.6*u); z_=.0036*(1-.35*u)*sgn; b0=len(lv); lv+=[(cx-hw,y,z_),(cx+hw,y,z_)]; lf+=[(b0,b0+1,b0-1,b0-2)] if i else []
    li=meshobj('line',lv,lf,glow('line',(.12,.38,1),5)); li.parent=he
    gm,T,P=tree('guard'); P.inputs['Base Color'].default_value=(.03,.03,.034,1); P.inputs['Metallic'].default_value=1; P.inputs['Roughness'].default_value=.32; gr,T,P=tree('grip'); P.inputs['Base Color'].default_value=(.010,.010,.013,1); P.inputs['Roughness'].default_value=.7; wv=T.nodes.new('ShaderNodeTexWave'); wv.inputs['Scale'].default_value=28; wv.bands_direction='DIAGONAL'; tc=T.nodes.new('ShaderNodeTexCoord'); T.links.new(tc.outputs['Object'],wv.inputs[0]); b_=T.nodes.new('ShaderNodeBump'); b_.inputs['Distance'].default_value=.002; T.links.new(wv.outputs[0],b_.inputs['Height']); T.links.new(b_.outputs[0],P.inputs['Normal'])
    for r_,d_,y_,m_,sx in((.034,.007,.125,gm,1.25),(.0145,.27,-.02,gr,1.25),(.0165,.022,-.158,gm,1.25),(.016,.018,.108,gm,1.25)): bpy.ops.mesh.primitive_cylinder_add(vertices=40,radius=r_,depth=d_); o=bpy.context.object; o.rotation_euler=(rad(90),0,0); o.scale=(sx,1,1); o.location=(0,y_,0); o.data.materials.append(m_); o.parent=he; o.data.polygons.foreach_set('use_smooth',[True]*len(o.data.polygons)); b_=o.modifiers.new('b','BEVEL'); b_.width=.0015; b_.segments=2
    he.parent=k; SM=[]; he.rotation_mode='QUATERNION'
    for i,(g0,y,x) in enumerate(path): z=x.cross(y); R_=M((x,y,z)).transposed().to_quaternion(); he.location=g0; he.rotation_quaternion=R_; he.keyframe_insert('location',frame=i-1); he.keyframe_insert('rotation_quaternion',frame=i-1); SM.append((g0,R_))
    trail=meshobj('trail',[(0,0,0)]*3,[(0,1,2)],glow('trail',(.30,.16,1),9,True))
    def tm(t): i=(t*FPS)+1; i=min(max(i,0),len(SM)-1.001); a_=int(i); u=i-a_; p=SM[a_][0].lerp(SM[a_+1][0],u); q=SM[a_][1].slerp(SM[a_+1][1],u); b=hat(t); return b+HY@(p+q@V((0,.50,0))),b+HY@(p+q@V((0,1.21,0)))
    def dotrail(t):
        span={'E':.17,'G':.80}.get(SHOT,0); v=[];f=[];al=[]; n=34; rows=18; rr_=np.random.default_rng(3).uniform(.15,1,rows)
        if span:
            for i in range(n):
                u=i/(n-1); p,q=tm(max(0,t-span*u)); e=(1-u)**1.7
                for j in range(rows): w_=j/(rows-1); v.append(p.lerp(q,w_)); al.append(e*(w_**1.6)*.46*rr_[j]*(1-.6*(j==rows-1)))
            f=[(i*rows+j,i*rows+j+1,i*rows+rows+j+1,i*rows+rows+j) for i in range(n-1) for j in range(rows-1)]
        me=bpy.data.meshes.new('tr'); me.from_pydata([tuple(p) for p in v],[],f); me.materials.append(trail.data.materials[0]); a_=me.attributes.new('a','FLOAT','POINT'); [setattr(a_.data[i],'value',x) for i,x in enumerate(al)]; old=trail.data; trail.data=me; bpy.data.meshes.remove(old)
# ---------- the monsters' skins
def tint(objs,val,sat,col=None,wet=0):
    for o in objs:
        for sl in o.material_slots:
            m=sl.material
            if not m or not m.use_nodes or m.get('t'): continue
            m['t']=1; T=m.node_tree; P=next((n for n in T.nodes if n.type=='BSDF_PRINCIPLED'),None)
            if not P: continue
            for l in [l for l in T.links if l.to_socket==P.inputs['Base Color']]:
                src=l.from_socket; hs=T.nodes.new('ShaderNodeHueSaturation'); hs.inputs['Saturation'].default_value=sat; hs.inputs['Value'].default_value=val; T.links.new(src,hs.inputs['Color']); mx=T.nodes.new('ShaderNodeMix'); mx.data_type='RGBA'; mx.blend_type='MULTIPLY'; mx.inputs[0].default_value=1; mx.inputs[7].default_value=(*(col or (1,1,1)),1); T.links.new(hs.outputs[0],mx.inputs[6]); T.links.new(mx.outputs[2],P.inputs['Base Color'])
            P.inputs['Coat Weight'].default_value=wet*.5; P.inputs['Coat Roughness'].default_value=.24
            for l in [l for l in T.links if l.to_socket==P.inputs['Metallic']]: T.links.remove(l)
            P.inputs['Metallic'].default_value=0; P.inputs['Subsurface Weight'].default_value=.06; P.inputs['Subsurface Scale'].default_value=.02
def veins(objs,scale,thick,k_,col=(.42,.10,1)):
    for o in objs:
        for sl in o.material_slots:
            m=sl.material
            if not m or not m.use_nodes or m.get('v'): continue
            m['v']=1; T=m.node_tree; P=next((n for n in T.nodes if n.type=='BSDF_PRINCIPLED'),None)
            if not P: continue
            N=T.nodes.new; tc=N('ShaderNodeTexCoord'); ns=N('ShaderNodeTexNoise'); ns.inputs['Scale'].default_value=6; ns.inputs['Detail'].default_value=5; T.links.new(tc.outputs['Generated'],ns.inputs['Vector']); mx=N('ShaderNodeVectorMath'); mx.operation='MULTIPLY_ADD'; T.links.new(ns.outputs['Color'],mx.inputs[0]); mx.inputs[1].default_value=(.16,)*3; T.links.new(tc.outputs['Generated'],mx.inputs[2]); vo=N('ShaderNodeTexVoronoi'); vo.feature='DISTANCE_TO_EDGE'; vo.inputs['Scale'].default_value=scale; T.links.new(mx.outputs[0],vo.inputs['Vector']); a1=N('ShaderNodeMapRange'); T.links.new(vo.outputs[0],a1.inputs[0]); a1.inputs[1].default_value=thick; a1.inputs[2].default_value=0; n2=N('ShaderNodeTexNoise'); n2.inputs['Scale'].default_value=3.6; T.links.new(tc.outputs['Generated'],n2.inputs['Vector']); a2=N('ShaderNodeMapRange'); T.links.new(n2.outputs[0],a2.inputs[0]); a2.inputs[1].default_value=.50; a2.inputs[2].default_value=.66; k2=N('ShaderNodeMath'); k2.operation='MULTIPLY'; T.links.new(a1.outputs[0],k2.inputs[0]); T.links.new(a2.outputs[0],k2.inputs[1]); k3=N('ShaderNodeMath'); k3.operation='MULTIPLY'; T.links.new(k2.outputs[0],k3.inputs[0]); k3.inputs[1].default_value=k_
            for l in list(T.links):
                if l.to_socket in(P.inputs['Emission Color'],P.inputs['Emission Strength']): T.links.remove(l)
            P.inputs['Emission Color'].default_value=(*col,1); T.links.new(k3.outputs[0],P.inputs['Emission Strength'])
if BOSS: tint(G['mesh'],1.55,1.05,(1,.95,.97),.4); veins(G['mesh'],13,.0075,3.2)
for (nm,*_),g_ in zip(MON,ML): tint(g_['mesh'],.42 if nm=='crawler' else .85,.5 if nm=='crawler' else 1.0,(.80,.78,1.0) if nm=='crawler' else (1,.92,.92),.6)
# ---------- sparks, embers, dust, stones
def streaks(n,mat): return meshobj(n,[(0,0,0)]*3,[(0,1,2)],mat)
emb=streaks('embers',glow('embers',(1,1,1),1)); spk=streaks('sparks',glow('sparks',(1,.66,.36),34))
def setstreaks(o,P0,D,r):      # six-sided slivers along D
    n=len(P0)
    if n==0: P0=np.zeros((1,3))-99; D=np.ones((1,3))*.01; r=np.array([.001]); n=1
    L=np.linalg.norm(D,axis=1,keepdims=True)+1e-9; d=D/L; u=np.cross(d,[.3,.5,.81]); u/=np.linalg.norm(u,axis=1,keepdims=True)+1e-9; w=np.cross(d,u); r=r[:,None]; v=np.stack([P0-D/2,P0+u*r,P0+w*r,P0-u*r,P0-w*r,P0+D/2],1).reshape(-1,3); b=np.array([(0,2,1),(0,3,2),(0,4,3),(0,1,4),(5,1,2),(5,2,3),(5,3,4),(5,4,1)]); f=(b[None]+np.arange(n)[:,None,None]*6).reshape(-1,3); me=bpy.data.meshes.new('s'); me.from_pydata(v.tolist(),[],f.tolist()); me.materials.append(o.data.materials[0]); old=o.data; o.data=me; bpy.data.meshes.remove(old)
rg=np.random.default_rng(3); 
HIT=dict(E=[(.93,(.15,3.7,1.35),150),(1.62,(-1.1,4.4,1.3),160),(2.58,(.6,4.9,1.4),160)],D=[(.62,(2.4,24,.1),0),(1.22,(1.9,20,.1),0)],B=[],G=[]).get(SHOT,[]); hv=[(rg.normal([0,1.2,2.2],[3.4,3.0,2.2],(n,3)),rg.uniform(.2,.75,n)) for _,_,n in HIT]
def sparks(t):
    P0=[];D_=[]
    for (t0,p,n),(v,lf) in zip(HIT,hv):
        u=t-t0
        if u<0 or n==0: continue
        k_=lf>u; q=np.array(p)+v*u+np.array([0,0,-4.9])*u*u; vv=v+np.array([0,0,-9.8])*u; P0.append(q[k_]); D_.append(vv[k_]*.012)
    if SHOT=='B':       # the tip scratches the road
        r2=np.random.default_rng(int(t*FPS)+7)
        for b in range(9):
            tb=t-b/FPS*.9
            if tb<0: continue
            r3=np.random.default_rng(int(round(tb*FPS))+900); n=26; pt=np.array(tm(tb)[1]); pt[2]=.012; v=r3.normal([.1,-1.6,1.1],[.8,.9,.7],(n,3)); u=t-tb; q=pt+v*u+np.array([0,0,-4.9])*u*u; ok=(q[:,2]>0)&(r3.uniform(.05,.32,n)>u); P0.append(q[ok]); D_.append((v+np.array([0,0,-9.8])*u)[ok]*.022)
    P0=np.concatenate(P0) if P0 else np.zeros((0,3)); D_=np.concatenate(D_) if D_ else np.zeros((0,3)); setstreaks(spk,P0,D_,np.full(len(P0),.00032 if SHOT=='B' else .0011))
# dust in the sunlight, and what flies off a monster when the blade goes through
mo,T,P=tree('mote'); P.inputs['Base Color'].default_value=(.8,.76,.7,1); emb.data.materials[0]=mo; NE=700; e0=rg.uniform([-9,-9,0],[9,16,6],(NE,3)); ev=rg.normal([.35,-.2,.05],[.25,.25,.12],(NE,3)); eph=rg.uniform(0,6.3,(NE,3)); er=rg.uniform(.0008,.0022,NE)
def embers(t):
    q=e0+ev*t+np.sin(eph+t*np.array([1.1,.9,1.3]))*.12; q[:,2]=np.mod(q[:,2],6); D_=np.tile([.003,0,.001],(NE,1)); setstreaks(emb,q,D_,er)
ich,T,P=tree('ichor'); P.inputs['Base Color'].default_value=(.030,.006,.05,1); P.inputs['Roughness'].default_value=.08; P.inputs['Coat Weight'].default_value=1; icho=streaks('ichor',ich); iv=[(rg.normal([.2,1.5,1.6],[2.2,1.7,1.5],(170,3)),rg.uniform(.004,.020,170)) for _ in HIT]
def ichor(t):
    P0=[];D_=[];R_=[]
    for (t0,p,n),(v,r_) in zip(HIT,iv):
        u=t-t0
        if u<0 or SHOT!='E': continue
        q=np.array(p)+np.array([0,.5,.1])+v*u+np.array([0,0,-4.9])*u*u; ok=q[:,2]>.0; vv=v+np.array([0,0,-9.8])*u; P0.append(q[ok]); D_.append(vv[ok]*.012+r_[ok,None]*.5); R_.append(r_[ok])
    if P0: setstreaks(icho,np.concatenate(P0),np.concatenate(D_),np.concatenate(R_))
    else: setstreaks(icho,np.zeros((0,3)),np.zeros((0,3)),np.zeros(0))
dust,T,P=tree('dust'); T.nodes.clear(); N=T.nodes.new; o_=N('ShaderNodeOutputMaterial'); df=N('ShaderNodeBsdfDiffuse'); df.inputs[0].default_value=(.50,.47,.43,1); tl=N('ShaderNodeBsdfTranslucent'); tl.inputs[0].default_value=(.62,.58,.52,1); a1=N('ShaderNodeAddShader'); T.links.new(df.outputs[0],a1.inputs[0]); T.links.new(tl.outputs[0],a1.inputs[1]); tr=N('ShaderNodeBsdfTransparent'); mx=N('ShaderNodeMixShader'); uvn=N('ShaderNodeTexCoord'); oi=N('ShaderNodeObjectInfo'); nt=N('ShaderNodeTexNoise'); nt.noise_dimensions='4D'; nt.inputs['Scale'].default_value=2.6; nt.inputs['Detail'].default_value=9; nt.inputs['Roughness'].default_value=.62; T.links.new(uvn.outputs['UV'],nt.inputs['Vector']); mw=N('ShaderNodeMath'); mw.operation='MULTIPLY'; mw.inputs[1].default_value=90; T.links.new(oi.outputs['Random'],mw.inputs[0]); T.links.new(mw.outputs[0],nt.inputs['W']); vd=N('ShaderNodeVectorMath'); vd.operation='DISTANCE'; vd.inputs[1].default_value=(.5,.5,0); T.links.new(uvn.outputs['UV'],vd.inputs[0]); r1=N('ShaderNodeMapRange'); T.links.new(vd.outputs['Value'],r1.inputs[0]); r1.inputs[1].default_value=.5; r1.inputs[2].default_value=.05; r1.interpolation_type='SMOOTHSTEP'; r2=N('ShaderNodeMapRange'); T.links.new(nt.outputs[0],r2.inputs[0]); r2.inputs[1].default_value=.36; r2.inputs[2].default_value=.72; m1=N('ShaderNodeMath'); m1.operation='MULTIPLY'; T.links.new(r1.outputs[0],m1.inputs[0]); T.links.new(r2.outputs[0],m1.inputs[1]); m2=N('ShaderNodeMath'); m2.operation='MULTIPLY'; T.links.new(m1.outputs[0],m2.inputs[0]); T.links.new(oi.outputs['Alpha'],m2.inputs[1]); T.links.new(m2.outputs[0],mx.inputs[0]); T.links.new(tr.outputs[0],mx.inputs[1]); T.links.new(a1.outputs[0],mx.inputs[2]); T.links.new(mx.outputs[0],o_.inputs[0])

DU=[]
for i in range({'D':60,'E':34,'F':26,'G':16,'B':6,'A':10}.get(SHOT,0)):
    me=bpy.data.meshes.new('d'); me.from_pydata([(-1,-1,0),(1,-1,0),(1,1,0),(-1,1,0)],[],[(0,1,2,3)]); uv=me.uv_layers.new(); [setattr(uv.data[j],'uv',u) for j,u in enumerate([(0,0),(1,0),(1,1),(0,1)])]; me.materials.append(dust); o=bpy.data.objects.new('d',me); C.objects.link(o); o.visible_shadow=False; DU.append((o,rnd.uniform(0,6.28),rnd.uniform(.5,1.2),rnd.uniform(0,6),rnd.random()))
STEP=dict(D=[(.02,(2.9,27,0)),(.62,(2.4,23.6,0)),(1.22,(1.9,20.4,0)),(1.82,(1.5,18,0))],E=[(.93,(.2,4,0)),(1.62,(-1.2,4.6,0)),(2.58,(.6,5,0))]).get(SHOT)
def dusts(t,camp):
    for i,(o,an,sp,ro,u) in enumerate(DU):
        if STEP:
            t0,p0=STEP[i%len(STEP)]; q=max(0,t-t0); big=1 if SHOT=='D' else .42; r=(.6+5*sp*(1-math.exp(-q*2.4)))*big; p=V((p0[0]+math.cos(an)*r,p0[1]+math.sin(an)*r,(.15+u*1.7*(1-math.exp(-q*2)))*big+.1)); sz=(.35+2.3*(1-math.exp(-q*2.4)))*big; al=0 if t<t0 else .50*math.exp(-q*1.1)
        else: p=V((math.cos(an)*(3+8*sp)+t*.6,9+math.sin(an)*7*sp,.3+u*.6)); sz=1.4+u*1.6; al=.13
        o.location=p; o.rotation_euler=((camp-p).to_track_quat('Z','Y')@Q((0,0,1),ro+t*.25)).to_euler(); o.scale=(sz,)*3; o.color=(1,1,1,al)
# smoke far off over the roofs
for x,y,h_,w_ in((-150,420,170,30),(210,520,220,36),(60,900,260,60)):
    for i in range(16):
        u=i/15; me=bpy.data.meshes.new('d'); me.from_pydata([(-1,-1,0),(1,-1,0),(1,1,0),(-1,1,0)],[],[(0,1,2,3)]); uv=me.uv_layers.new(); [setattr(uv.data[j],'uv',q) for j,q in enumerate([(0,0),(1,0),(1,1),(0,1)])]; me.materials.append(dust); o=bpy.data.objects.new('far',me); C.objects.link(o); o.visible_shadow=False; o.location=(x+u*u*90+rnd.uniform(-6,6),y,h_*u+10); o.rotation_euler=(rad(90),rnd.uniform(-3,3),0); s_=w_*(.35+u*1.1); o.scale=(s_,s_,s_); o.color=(1,1,1,.62*(1-u*.7))
# ---------- sky and sun
SKY=os.environ.get('SKY','kloofendal_43d_clear_puresky'); w=bpy.data.worlds.new('w'); S.world=w; w.use_nodes=True; T=w.node_tree; bg=T.nodes['Background']; en=T.nodes.new('ShaderNodeTexEnvironment'); en.image=bpy.data.images.load(f'{A}/hdr/{SKY}.hdr'); im=en.image; iw,ih=im.size; px=np.empty(iw*ih*4,np.float32); im.pixels.foreach_get(px); lum=px.reshape(ih,iw,4)[:,:,:3].sum(2); j,i=np.unravel_index(np.argmax(lum),lum.shape); u=(i+.5)/iw; el=((j+.5)/ih-.5)*180; print('SUN in sky u',u,'elevation',el,'max',lum.max(),'median',np.median(lum[ih//2:]))
SAZ=float(os.environ.get('SAZ',dict(A=112,B=232,C=138,D=108,E=118,F=112,G=122)[SHOT])); SE=el if el>12 else 40; want=math.pi/2-rad(SAZ); ang=math.pi*2*(.5-u); mp=T.nodes.new('ShaderNodeMapping'); tc=T.nodes.new('ShaderNodeTexCoord'); T.links.new(tc.outputs['Generated'],mp.inputs[0]); T.links.new(mp.outputs[0],en.inputs[0]); mp.inputs['Rotation'].default_value=(0,0,ang-want); cl=T.nodes.new('ShaderNodeVectorMath'); cl.operation='MINIMUM'; cl.inputs[1].default_value=(14,14,14); T.links.new(en.outputs[0],cl.inputs[0]); T.links.new(cl.outputs[0],bg.inputs[0]); bg.inputs[1].default_value=float(os.environ.get('SKYK','1.0'))
sd=V((math.cos(want)*math.cos(rad(SE)),math.sin(want)*math.cos(rad(SE)),math.sin(rad(SE)))); su=bpy.data.objects.new('sun',bpy.data.lights.new('sun','SUN')); C.objects.link(su); su.data.energy=float(os.environ.get('SUNK','8')); su.data.color=(1,.91,.78); su.data.angle=rad(.6); su.rotation_euler=sd.to_track_quat('Z','Y').to_euler()
def air(n,b0,b1,d,col=(.72,.82,1)):
    m=bpy.data.materials.new(n); m.use_nodes=True; T=m.node_tree; T.nodes.clear(); o=T.nodes.new('ShaderNodeOutputMaterial'); vs=T.nodes.new('ShaderNodeVolumeScatter'); vs.inputs[0].default_value=(*col,1); vs.inputs['Density'].default_value=d; vs.inputs['Anisotropy'].default_value=.35; T.links.new(vs.outputs[0],o.inputs['Volume']); q=[(a_,b,c_) for a_ in(b0[0],b1[0]) for b in(b0[1],b1[1]) for c_ in(b0[2],b1[2])]; return meshobj(n,q,[(0,1,3,2),(4,6,7,5),(0,4,5,1),(2,3,7,6),(0,2,6,4),(1,5,7,3)],m)
air('haze',(-1400,-900,-30),(1400,1900,260),.00028*float(os.environ.get('FOG','1')))
# ---------- the camera
cam=bpy.data.objects.new('cam',bpy.data.cameras.new('cam')); C.objects.link(cam); S.camera=cam; cd=cam.data; cd.clip_end=6000; cd.clip_start=.03; cd.sensor_width=36; cd.dof.aperture_blades=9
def sh(t,k_,f=9): return V((NZ.noise(V((t*f,1,0))),NZ.noise(V((t*f,5,0))),NZ.noise(V((t*f,9,0)))))*k_
def view(t):     # place, look at, lens, shake, focus distance, f-number
    if SHOT=='A': p=V((kf(t,(0,-9),(3.4,-2.0)),kf(t,(0,-30),(3.4,-7.2)),kf(t,(0,15),(3.4,1.35)))); return p,V((0,kf(t,(0,16),(3.4,10)),kf(t,(0,2),(3.4,2.5)))),26,sh(t,.04,1.4),None,8
    if SHOT=='B': y=-3.0+t*1.32; p=V((kf(t,(0,1.15),(2.6,.42)),y+kf(t,(0,3.0),(2.3,1.95)),kf(t,(0,.28),(2.1,1.50)))); l=V((kf(t,(0,-.15),(2.6,0)),y,kf(t,(0,.55),(2.1,1.655)))); return p,l,46,sh(t,.035,3),(l-p).length,2.2
    if SHOT=='C': p=V((kf(t,(0,.34),(2.4,.12)),kf(t,(0,1.05),(2.4,.74)),1.70)); return p,V((0,.02,1.742)),46,sh(t,.007,1.6),(p-V((0,.085,1.74))).length,1.8
    if SHOT=='D': p=V((2.5-t*.35,-5.2-t*.25,1.05)); return p,V((.7,16,kf(t,(0,3.4),(2.4,5.2)))),30,sh(t,.05+.35*sum(math.exp(-(t-h[0])*6) for h in STEP if t>=h[0]),11),None,8
    if SHOT=='E': an=rad(-66+t*24); c_=V((0,3.5,1.25)); return c_+V((math.sin(an)*4.6,-math.cos(an)*4.6,-.35+t*.12)),c_+V((0,.2,.05)),27,sh(t,.05+.2*sum(math.exp(-(t-h[0])*7) for h in HIT if t>=h[0]),12),None,8
    if SHOT=='F': p=V((2.3-t*.4,2.6+t*.9,4.0)); return p,V((.05,9.9,8.75-.35*ease((t-.6)*3))),36,sh(t,.03+.20*ease((t-.7)*5),14),(p-V((0,9.3,8.7))).length,5.6
    p=V((-5.0+t*.45,1.6+t*.35,2.0+t*.3)); return p,V((-.1,8.4,5.9+t*.35)),26,sh(t,.03,3),None,8
for i,t in enumerate(TS):
    p,l,ln,sk,fo,fn=view(t); cam.location=p+sk*.4; cam.rotation_mode='QUATERNION'; q=(l+sk*2*((l-p).length/6)-cam.location).to_track_quat('-Z','Y')@Q((0,0,1),rad(sk.x*3)); cam.rotation_quaternion=q; cam.keyframe_insert('location',frame=i-1); cam.keyframe_insert('rotation_quaternion',frame=i-1)
# a soft reflector for his face, as on a film set
fl=bpy.data.objects.new('fill',bpy.data.lights.new('fill','AREA')); C.objects.link(fl); fl.data.size=1.6; fl.data.color=(1,.96,.9); fl.data.energy={'C':16,'B':26}.get(SHOT,0); fl.visible_camera=False
# ---------- render
R=S.render; R.engine='CYCLES'; cy=S.cycles; cy.device='CPU'; cy.samples=SPP; cy.use_adaptive_sampling=True; cy.adaptive_threshold=.02; cy.use_denoising=True; cy.denoiser='OPENIMAGEDENOISE'; cy.max_bounces=7; cy.diffuse_bounces=3; cy.glossy_bounces=3; cy.transmission_bounces=2; cy.volume_bounces=0; cy.transparent_max_bounces=24; cy.sample_clamp_indirect=4; cy.sample_clamp_direct=40; cy.caustics_reflective=cy.caustics_refractive=False; cy.use_light_tree=True
R.use_motion_blur=True; R.motion_blur_shutter=.5; R.resolution_x=W; R.resolution_y=H; R.use_persistent_data=True; R.image_settings.file_format='OPEN_EXR'; R.image_settings.color_mode='RGB'; R.image_settings.exr_codec='DWAA'; S.view_settings.view_transform='Standard'
os.makedirs(O,exist_ok=True)
import time

for f in FRAMES:
    t0=time.time(); t=f/FPS; S.frame_set(f); p,l,ln,sk,fo,fn=view(t); cd.lens=ln; cd.dof.use_dof=fo is not None; cd.dof.focus_distance=fo or 10; cd.dof.aperture_fstop=fn
    embers(t+4); sparks(t); ichor(t); dusts(t,cam.location.copy())
    if HERO: dotrail(t)
    fl.location=cam.location+V((-.9,-.1,-.5)); fl.rotation_euler=(fl.location-V((l.x,l.y,1.6))).to_track_quat('Z','Y').to_euler()
    R.filepath=f'{O}/{SHOT}_{f:04d}.exr'; bpy.ops.render.render(write_still=True); print('DONE',SHOT,f,round(time.time()-t0,1),'s',flush=True)
