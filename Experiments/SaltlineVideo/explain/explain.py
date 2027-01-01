# The video's explaining pictures, path traced: blender -b --python explain.py -- SCREENS OUT PART first,count,step W H SPP ; parts: X1 (heat), X2 (the front gives up), X3 (a world comes together), X4 (storage), X5 (two phones, one road), X6 (along the twenty minutes), X7 (the name), X8 (the next game's name)
import bpy,sys,os,math,glob,random,time,numpy as np
from mathutils import Vector as V,Quaternion as Q,noise as NZ
T3=(8.07,10.9,12.35); D3=14.67; PRE=68/30; T4=(362/30,584/30); D4=26.87; T5=(2.51,3.22,4.01); D5=5.13; D6=8.54          # cut 8: the moments inside the new scenes, from the voice and the music
A,O,PART,FR,W,H,SPP=sys.argv[sys.argv.index('--')+1:]; W,H,SPP=int(W),int(H),int(SPP); FPS=30; NF=int(dict(X1=3.7,X2=4.4,X3=8.2,X4=9.0,X5=7.2,X6=6.4,X7=4.0,X8=7.4,X9=4.6,X10=6.0,X13=4.6,X12=8.2,X14=7.5,Y0=5.2,Y1=14.0,Y2=19.2,Y3=D3,Y4=D4,Y5=D5,Y6=D6,TH=8.01/30,V1=4.8,V2=7.8,V3=4.8,V4=6.0,B1=3.6,B2=4.8,B3=5.8,B4=5.6,B5=6.4,B6=7.2,LA=1,LB=1,LC=1,K1A=1.3,K1B=1.3,K1C=2.4,K2=4.8,K3=5.8,K4=5.6,K5=6.4,K6=7.2,K0=5.0,K7=4.5,K8=7.8,K9A=3.0,K9B=3.4)[PART]*FPS); a,c,s=map(int,FR.split(',')); FRAMES=[f for f in range(a,NF,s)][:c]
bpy.ops.wm.read_factory_settings(use_empty=True); S=bpy.context.scene; C=S.collection; rad=math.radians; rnd=random.Random(4); rg=np.random.default_rng(4)
SC=sorted(glob.glob(A+'/*.jpg')); BLUE=(.10,.42,1.0); HOT=(1,.16,.03)
def ease(x): x=min(1,max(0,x)); return x*x*(3-2*x)
def kf(t,*K):
    if t<=K[0][0]: return K[0][1]
    for (t0,v0),(t1,v1) in zip(K,K[1:]):
        if t<=t1: return v0+(v1-v0)*ease((t-t0)/(t1-t0))
    return K[-1][1]
def lerp3(a,b,u): return tuple(x+(y-x)*u for x,y in zip(a,b))
def mat(n,col=(.5,.5,.5),rough=.4,metal=0,em=None,k=0,alpha=1,coat=0):
    m=bpy.data.materials.new(n); m.use_nodes=True; P=m.node_tree.nodes['Principled BSDF']; P.inputs['Base Color'].default_value=(*col,1); P.inputs['Roughness'].default_value=rough; P.inputs['Metallic'].default_value=metal; P.inputs['Alpha'].default_value=alpha; P.inputs['Coat Weight'].default_value=coat; P.inputs['Coat Roughness'].default_value=.03
    if em: P.inputs['Emission Color'].default_value=(*em,1); P.inputs['Emission Strength'].default_value=k
    return m
def P_(m): return m.node_tree.nodes['Principled BSDF']
def rrect(w,h,r,n=14):
    p=[]
    for cx,cy,a0 in((w/2-r,h/2-r,0),(-w/2+r,h/2-r,90),(-w/2+r,-h/2+r,180),(w/2-r,-h/2+r,270)): p+=[(cx+r*math.cos(rad(a0+90*i/n)),cy+r*math.sin(rad(a0+90*i/n))) for i in range(n+1)]
    return p
def slab(n,w,h,d,r,m,bev=0,parent=None,z=0,holes=()):      # rounded plate in XY, thickness along Z, its middle at z
    me=bpy.data.curves.new(n,'CURVE'); me.dimensions='2D'; me.fill_mode='BOTH'
    for ww,hh,rr in((w-2*bev,h-2*bev,r-bev),)+tuple(holes): sp=me.splines.new('POLY'); P=rrect(ww,hh,rr); sp.points.add(len(P)-1); sp.use_cyclic_u=True; [setattr(q,'co',(*p,0,1)) for q,p in zip(sp.points,P)]
    me.extrude=max(0,d/2-bev); me.bevel_depth=bev; me.bevel_resolution=4; o=bpy.data.objects.new(n,me); C.objects.link(o); me.materials.append(m); o.parent=parent; o.location.z=z; return o
def scrmesh(n,w,h,r,m,parent,z):       # the glass that shows a picture: UV over the whole plate
    P=rrect(w,h,r); me=bpy.data.meshes.new(n); me.from_pydata([(*p,0) for p in P],[],[tuple(range(len(P)))]); uv=me.uv_layers.new(); [setattr(uv.data[l.index],'uv',(P[l.vertex_index][0]/w+.5,P[l.vertex_index][1]/h+.5)) for l in me.loops]; me.materials.append(m); o=bpy.data.objects.new(n,me); C.objects.link(o); o.parent=parent; o.location.z=z; return o
def screenmat(n):
    m=mat(n,(.002,.002,.003),.06,0,(1,1,1),0,coat=0); T=m.node_tree; t=T.nodes.new('ShaderNodeTexImage'); t.image=bpy.data.images.load(SC[0]); T.links.new(t.outputs[0],P_(m).inputs['Emission Color']); return m,t
def glowscreen(t,m,k=1.6):       # cut 9: after the film's start no screen shows the game; a screen is a soft light and nothing else
    n=256; im=bpy.data.images.get('glow') or bpy.data.images.new('glow',n,n//2); yy,xx=np.mgrid[0:n//2,0:n]; r_=np.hypot((xx-n/2)/(n/2),(yy-n/4)/(n/4)*.85); c_=np.exp(-(r_*1.9)**2)[...,None]; a_=np.array([.004,.022,.13]); px=np.concatenate([a_+(np.array([.80,.92,1.0])-a_)*c_,np.ones((n//2,n,1))],2)
    im.pixels.foreach_set(px.astype(np.float32).ravel()); im.update(); t.image=im; P_(m).inputs['Emission Strength'].default_value=k
def setimg(t,i):
    im=bpy.data.images.load(SC[int(i)%len(SC)],check_existing=True); old=t.image; t.image=im
    if old!=im and old.users==0: bpy.data.images.remove(old)
def obj(n,d,p=None): o=bpy.data.objects.new(n,d); C.objects.link(o); o.parent=p; return o
def light(n,kind,col,e,size=1,loc=(0,0,0),at=(0,0,0),sy=None,p=None):
    l=bpy.data.lights.new(n,kind); l.color=col; l.energy=e; o=obj(n,l,p); o.location=loc
    if kind=='AREA': l.size=size; l.shape='RECTANGLE' if sy else 'DISK'; l.size_y=sy or size; o.rotation_euler=(V(loc)-V(at)).to_track_quat('Z','Y').to_euler()
    else: l.shadow_soft_size=size
    return o
# a phone, 1 unit = 1 cm, lying in XY, its screen toward +Z, long side along X
def phone(clear=False):
    e=obj('phone',None); ti=mat('titanium',(.32,.31,.30),.34,1); w,h,d=16.3,7.8,.88; L,HH,R=w,h,1.25; frame=slab('frame',w,h,d,R,ti,.12,e,0,((w-.62,h-.62,R-.3),)); gl=mat('front',(.003,.003,.004),.05,coat=1); slab('front',w-.5,h-.5,.06,R-.22,gl,.02,e,d/2-.04)
    m,t=screenmat('screen'); scrmesh('screen',w-.86,h-.86,R-.4,m,e,d/2+.004); il=slab('island',1.95,.62,.012,.3,mat('isl',(.001,)*3,.2),0,e,d/2+.008); il.rotation_euler=(0,0,rad(90)); il.location.x=-w/2+1.15
    bk=mat('back',(.045,.047,.052),.24,coat=.6)
    if clear:
        T=bk.node_tree; mx=T.nodes.new('ShaderNodeMixShader'); tr=T.nodes.new('ShaderNodeBsdfTransparent'); tr.inputs[0].default_value=(.62,.64,.7,1); mx.inputs[0].default_value=.30; T.links.new(tr.outputs[0],mx.inputs[1]); T.links.new(P_(bk).outputs[0],mx.inputs[2]); T.links.new(mx.outputs[0],T.nodes['Material Output'].inputs[0])
    slab('back',w-.5,h-.5,.05,R-.22,bk,.015,e,-d/2+.04); bump=slab('bump',3.9,7.0,.24,.9,mat('bump',(.05,.052,.057),.3,0,coat=.5),.07,e,-d/2-.08); bump.location.x=-w/2+2.35
    for x,y in((-w/2+1.55,1.9),(-w/2+1.55,-1.9),(-w/2+3.2,0)):
        for r,dz,mm in((.98,.13,ti),(.84,.17,mat('lens',(.002,.003,.006),.03,coat=1))): bpy.ops.mesh.primitive_cylinder_add(vertices=64,radius=r,depth=.2,location=(x,y,-d/2-.12-dz)); q=bpy.context.object; q.data.materials.append(mm); q.parent=e; b=q.modifiers.new('b','BEVEL'); b.width=.04; b.segments=3
    return e,m,t
def stand(e,loc,yawd,tilt=0,roll=0): e.rotation_mode='QUATERNION'; e.rotation_quaternion=Q((0,0,1),rad(yawd))@Q((1,0,0),rad(90+tilt))@Q((0,0,1),rad(roll)); e.location=loc       # standing on its long side, the screen toward -Y
fl=mat('floor',(.006,.007,.009),.17,0,coat=0); bpy.ops.mesh.primitive_plane_add(size=900,location=(0,0,0)); bpy.context.object.data.materials.append(fl); nt=fl.node_tree; n1=nt.nodes.new('ShaderNodeTexNoise'); n1.inputs['Scale'].default_value=60; n1.inputs['Detail'].default_value=6; tc=nt.nodes.new('ShaderNodeTexCoord'); nt.links.new(tc.outputs['Object'],n1.inputs[0]); mr=nt.nodes.new('ShaderNodeMapRange'); mr.inputs[3].default_value=.10; mr.inputs[4].default_value=.30; nt.links.new(n1.outputs[0],mr.inputs[0]); nt.links.new(mr.outputs[0],P_(fl).inputs['Roughness'])
w=bpy.data.worlds.new('w'); S.world=w; w.use_nodes=True; w.node_tree.nodes['Background'].inputs[0].default_value=(.10,.16,.30,1); w.node_tree.nodes['Background'].inputs[1].default_value=.035
def meshset(o,v,f,cols=None):
    me=bpy.data.meshes.new('m'); nv=len(v); nf=len(f); k=f.shape[1]; me.vertices.add(nv); me.vertices.foreach_set('co',v.astype(np.float32).ravel()); me.loops.add(nf*k); me.loops.foreach_set('vertex_index',f.astype(np.int32).ravel()); me.polygons.add(nf); me.polygons.foreach_set('loop_start',np.arange(nf,dtype=np.int32)*k); me.update()
    if cols is not None: a=me.attributes.new('c','FLOAT_COLOR','FACE'); a.data.foreach_set('color',cols.astype(np.float32).ravel())
    me.materials.append(o.data.materials[0]); old=o.data; o.data=me; bpy.data.meshes.remove(old)
def dots(n,strength):
    m=bpy.data.materials.new(n); m.use_nodes=True; T=m.node_tree; T.nodes.clear(); o=T.nodes.new('ShaderNodeOutputMaterial'); e=T.nodes.new('ShaderNodeEmission'); e.inputs[1].default_value=strength; at=T.nodes.new('ShaderNodeAttribute'); at.attribute_name='c'; T.links.new(at.outputs['Color'],e.inputs[0]); T.links.new(e.outputs[0],o.inputs[0]); me=bpy.data.meshes.new(n); me.from_pydata([(0,0,-9),(1,0,-9),(0,1,-9)],[],[(0,1,2)]); me.materials.append(m); return obj(n,me),e
CORN=np.array([[-1,0,-1],[1,0,-1],[1,0,1],[-1,0,1]],float)
def quads(o,p,sz,col,turn=None):
    v=(p[:,None,:]+CORN[None]*sz[:,None,None]); meshset(o,v.reshape(-1,3),np.arange(len(p)*4).reshape(-1,4),np.concatenate([col,np.ones((len(col),1))],1))
cam=obj('cam',bpy.data.cameras.new('cam')); S.camera=cam; cam.data.clip_start=.5; cam.data.clip_end=3000; cam.data.sensor_width=36
def look(p,at,lens,fo=None,fn=2.0): cam.location=p; cam.rotation_euler=(V(at)-V(p)).to_track_quat('-Z','Y').to_euler(); cam.data.lens=lens; cam.data.dof.use_dof=fo is not None; cam.data.dof.focus_distance=fo or 10; cam.data.dof.aperture_fstop=fn/100*1 if 0 else fn
S.unit_settings.scale_length=.01
def smokecards(n):
    d=bpy.data.materials.new('smoke'); d.use_nodes=True; T=d.node_tree; T.nodes.clear(); N=T.nodes.new; o_=N('ShaderNodeOutputMaterial'); df=N('ShaderNodeBsdfTranslucent'); df.inputs[0].default_value=(.8,.8,.8,1); d2=N('ShaderNodeBsdfDiffuse'); d2.inputs[0].default_value=(.7,.7,.7,1); a1=N('ShaderNodeAddShader'); T.links.new(df.outputs[0],a1.inputs[0]); T.links.new(d2.outputs[0],a1.inputs[1]); tr=N('ShaderNodeBsdfTransparent'); mx=N('ShaderNodeMixShader'); uv=N('ShaderNodeTexCoord'); oi=N('ShaderNodeObjectInfo'); nt=N('ShaderNodeTexNoise'); nt.noise_dimensions='4D'; nt.inputs['Scale'].default_value=2.2; nt.inputs['Detail'].default_value=8; nt.inputs['Distortion'].default_value=1.2; T.links.new(uv.outputs['UV'],nt.inputs['Vector']); mw=N('ShaderNodeMath'); mw.operation='MULTIPLY'; mw.inputs[1].default_value=70; T.links.new(oi.outputs['Random'],mw.inputs[0]); T.links.new(mw.outputs[0],nt.inputs['W']); vd=N('ShaderNodeVectorMath'); vd.operation='DISTANCE'; vd.inputs[1].default_value=(.5,.5,0); T.links.new(uv.outputs['UV'],vd.inputs[0]); r1=N('ShaderNodeMapRange'); r1.interpolation_type='SMOOTHSTEP'; T.links.new(vd.outputs['Value'],r1.inputs[0]); r1.inputs[1].default_value=.5; r1.inputs[2].default_value=.02; r2=N('ShaderNodeMapRange'); T.links.new(nt.outputs[0],r2.inputs[0]); r2.inputs[1].default_value=.42; r2.inputs[2].default_value=.75; m1=N('ShaderNodeMath'); m1.operation='MULTIPLY'; T.links.new(r1.outputs[0],m1.inputs[0]); T.links.new(r2.outputs[0],m1.inputs[1]); m2=N('ShaderNodeMath'); m2.operation='MULTIPLY'; T.links.new(m1.outputs[0],m2.inputs[0]); T.links.new(oi.outputs['Alpha'],m2.inputs[1]); T.links.new(m2.outputs[0],mx.inputs[0]); T.links.new(tr.outputs[0],mx.inputs[1]); T.links.new(a1.outputs[0],mx.inputs[2]); T.links.new(mx.outputs[0],o_.inputs[0]); R=[]
    for i in range(n):
        me=bpy.data.meshes.new('d'); me.from_pydata([(-1,-1,0),(1,-1,0),(1,1,0),(-1,1,0)],[],[(0,1,2,3)]); u=me.uv_layers.new(); [setattr(u.data[j],'uv',x) for j,x in enumerate([(0,0),(1,0),(1,1),(0,1)])]; me.materials.append(d); o=obj('d',me); o.visible_shadow=False; R.append((o,rnd.uniform(-1,1),rnd.uniform(-1,1),rnd.random(),rnd.uniform(0,6.3)))
    return R
def smoke(R,t,x,y,z,spread,k,rise=9,life=2.2,size=5):
    for o,a,b,ph,ro in R: u=((t/life+ph)%1); p=V((x+a*spread*(.4+u)+math.sin(u*5+ro)*1.2,y+b*1.2,z+u*rise)); o.location=p; o.rotation_euler=((cam.location-p).to_track_quat('Z','Y')@Q((0,0,1),ro+u*1.2)).to_euler(); o.scale=(size*(.35+u*.9),)*3; o.color=(1,1,1,k*math.sin(math.pi*u)**.8)
def handshake(t,k,f=3): return V((NZ.noise(V((t*f,1,0))),NZ.noise(V((t*f,5,0))),NZ.noise(V((t*f,9,0)))))*k
if PART=='X1':        # through the back: the chip goes from calm to white hot
    e,m,t0=phone(True); stand(e,(0,0,4.4),180+0); key=light('key','AREA',(.55,.7,1),9000,30,(-34,-26,30),(0,0,4),8); light('rim','AREA',(.6,.75,1),14000,36,(30,34,20),(0,0,4),10); light('rim2','AREA',(.6,.75,1),9000,30,(-34,30,14),(0,0,4),6)
    ins=obj('ins',None,e); bd=mat('board',(.012,.03,.028),.4); T=bd.node_tree; br=T.nodes.new('ShaderNodeTexVoronoi'); br.feature='DISTANCE_TO_EDGE'; br.feature='F1'; br.distance='CHEBYCHEV'; br.inputs['Scale'].default_value=.9; br.inputs['Randomness'].default_value=.85; tc=T.nodes.new('ShaderNodeTexCoord'); T.links.new(tc.outputs['Object'],br.inputs[0]); r=T.nodes.new('ShaderNodeMapRange'); r.inputs[1].default_value=.0; r.inputs[2].default_value=1; sn=T.nodes.new('ShaderNodeMath'); sn.operation='PINGPONG'; sn.inputs[1].default_value=.085; T.links.new(br.outputs[0],sn.inputs[0]); gt=T.nodes.new('ShaderNodeMath'); gt.operation='GREATER_THAN'; gt.inputs[1].default_value=.066; T.links.new(sn.outputs[0],gt.inputs[0]); T.links.new(gt.outputs[0],r.inputs[0]); ln=T.nodes.new('ShaderNodeVectorMath'); ln.operation='LENGTH'; T.links.new(tc.outputs['Object'],ln.inputs[0]); r2=T.nodes.new('ShaderNodeMapRange'); T.links.new(ln.outputs['Value'],r2.inputs[0]); r2.inputs[2].default_value=.5; q=T.nodes.new('ShaderNodeMath'); q.operation='MULTIPLY'; T.links.new(r.outputs[0],q.inputs[0]); T.links.new(r2.outputs[0],q.inputs[1]); q2=T.nodes.new('ShaderNodeMath'); q2.operation='MULTIPLY'; q2.inputs[1].default_value=6; T.links.new(q.outputs[0],q2.inputs[0]); P_(bd).inputs['Emission Color'].default_value=(1,.2,.04,1); T.links.new(q2.outputs[0],P_(bd).inputs['Emission Strength'])
    CX=1.2; b=slab('board',9.6,6.6,.06,.5,bd,0,ins,-.12); b.location.x=CX+1.2; slab('bat',5.2,3.0,.2,.3,mat('bat',(.03,.03,.032),.5),.04,ins,-.2).location=(5.4,-1.6,-.2)
    for i in range(46):
        x,y=rnd.uniform(-3,6),rnd.uniform(-3,3)
        if abs(x-CX)<1.7 and abs(y)<1.7 or (x>2.7 and y<0): continue
        bpy.ops.mesh.primitive_cube_add(size=1,location=(x,y,-.19)); q=bpy.context.object; q.scale=(rnd.uniform(.12,.7),rnd.uniform(.12,.5),.1); q.data.materials.append(mat('c',(.03,.032,.036) if rnd.random()<.6 else (.4,.33,.2),.35,rnd.random()<.4)); q.parent=ins
    ch=mat('chip',(.05,.05,.055),.3,.6,HOT,0); cp=slab('chip',2.5,2.5,.18,.18,ch,.03,ins,-.24); cp.location.x=CX; rim=mat('chiprim',(.5,.42,.25),.3,1); slab('chiprim',3.0,3.0,.1,.22,rim,.02,ins,-.18,((2.6,2.6,.16),)).location.x=CX; cl=light('chl','POINT',HOT,0,.5,p=ins); cl.location=(CX,0,-1.6); gl=light('glow','POINT',HOT,0,1.2,p=e); gl.location=(CX,0,-3.2); sm=smokecards(26)
    def step(f,t):
        h=ease(t/3.1); col=lerp3((1,.10,.01),(1,.52,.20),ease((t-1.6)/1.6)); P_(ch).inputs['Emission Color'].default_value=(*col,1); P_(ch).inputs['Emission Strength'].default_value=.15+h**2*26*(1+.08*math.sin(t*31)); r2.inputs[1].default_value=.6+h*7; r2.inputs[2].default_value=.2; cl.data.energy=h**1.6*2600; gl.data.energy=h**2*5200; setimg(t0,f); P_(m).inputs['Emission Strength'].default_value=1.2
        p=V((-9+t*1.6,-25+t*2.4,8.2-t*.35))+handshake(t,.25+h*.5,4); look(p,(-1.0,0,4.3),46,(p-V((-1.2,-.5,4.4))).length,5.6); smoke(sm,t+1,-CX,-1.3,5.0,1.6,.30*h,11,2.1,3.6)
if PART=='X2':        # the front: the picture sticks, then dies
    e,m,t0=phone(); stand(e,(0,0,4.6),-16,-4); kl=light('key','AREA',(.6,.74,1),7000,30,(-30,-24,34),(0,0,4),8); r1=light('rim','AREA',(1,.22,.05),20000,40,(26,30,18),(0,0,4),10); r3=light('rim2','AREA',(1,.22,.05),12000,30,(-34,26,10),(0,0,4),6); un=light('under','AREA',(1,.2,.04),2500,14,(0,6,1),(0,0,4)); sm=smokecards(30); stick=[]; k=0; rr=random.Random(2)
    while len(stick)<NF+9: hold=1 if len(stick)<18 else rr.choice([1,2,7,9,12]); stick+=[k]*hold; k+=2 if hold<3 else hold*2-3
    def step(f,t):
        setimg(t0,stick[f]); fl=1 if t<2.75 else (0 if int(t*17)%3 else .7) if t<3.25 else 0; P_(m).inputs['Emission Strength'].default_value=1.5*fl; hh=1+.15*math.sin(t*23); r1.data.energy=20000*hh*(1 if t<3.3 else .35); r3.data.energy=12000*hh*(1 if t<3.3 else .35); un.data.energy=2500*hh*(1 if t<3.3 else .3)
        p=V((3-t*1.3,-24+t*1.1,7.0-t*.2))+handshake(t,.45 if t<3.2 else .1,6); look(p,(0,0,4.7),40,(p-V((0,0,4.6))).length,5.6); smoke(sm,t+2,0,1.6,7.2,7,.36,10,2.3,5)
if PART=='X3':        # lights fly in from everywhere, become a world, and the world goes into the phone
    e,m,t0=phone(); PH=V((0,0,4.7)); stand(e,PH,0,0); light('key','AREA',(.5,.68,1),6500,34,(-34,-20,36),(0,0,4),8); light('rim','AREA',(.35,.6,1),16000,40,(30,32,20),(0,0,4),10); light('rim2','AREA',(.35,.6,1),11000,30,(-36,28,10),(0,0,4),6)
    im=bpy.data.images.load(SC[0]); iw,ih=im.size; px=np.empty(iw*ih*4,np.float32); im.pixels.foreach_get(px); px=px.reshape(ih,iw,4)[...,:3]; NX,NY=232,107; ys=(np.arange(NY)+.5)/NY; xs=(np.arange(NX)+.5)/NX; X,Y=np.meshgrid(xs,ys); cc=px[(Y*ih).astype(int),(X*iw).astype(int)].reshape(-1,3)**2.2; cc=np.clip((cc-.18)*1.0+.18,0,1)*1.0+.004; n=len(cc); u,v=X.ravel()-.5,Y.ravel()
    lum=cc.mean(1); dep=np.where(v<.42,(v/.42)**1.6*13,13+np.clip((v-.42)*8,0,7))-lum*2.0+np.where(np.abs(u)>.2,-(np.abs(u)-.2)*16*np.clip(1-np.abs(v-.4)*2,0,1),0)
    BIG=np.stack([u*46*(1+dep*.018),dep-6,3.0+v*21*(1+dep*.012)],1); SM=np.stack([u*15.44,np.full(n,-.48),PH.z+(v-.5)*6.94],1); a0=rg.uniform(0,6.283,n); r0=rg.uniform(20,75,n); h0=rg.uniform(-4,44,n); FAR=np.stack([np.cos(a0)*r0,np.sin(a0)*r0*.8+12,h0],1); d0=rg.uniform(0,1.0,n)*.9+np.abs(u)*1.3; d1=rg.uniform(0,.35,n)+(1-v)*.25; do,de=dots('dots',2.2); wl=light('wl','AREA',(.6,.8,1),0,30,(0,-2,20),(0,0,0),14)
    E=lambda x:(lambda q:q*q*q*(q*(q*6-15)+10))(np.clip(x,0,1))
    def pos(t):
        A1=E((t-.15-d0)/1.75)[:,None]; sw=(1-A1[:,0])*2.4+.0; ca,sa=np.cos(sw),np.sin(sw); F=FAR.copy(); F[:,0],F[:,1]=FAR[:,0]*ca-FAR[:,1]*sa,FAR[:,0]*sa+FAR[:,1]*ca; p=F*(1-A1)+BIG*A1; p[:,2]+=np.sin(t*1.4+u*6)*.18*A1[:,0]; B=E((t-4.35-d1)/1.05)[:,None]; arc=np.sin(B[:,0]*math.pi)*2.5; q=p*(1-B)+SM*B; q[:,2]+=arc*(v-.2); return q,A1[:,0],B[:,0]
    def step(f,t):
        p,a,b=pos(t); sz=(.030+.066*a)*(1-b)+.034*b; tw=1+(1-a)*1.6*np.maximum(0,np.sin(t*9+a0*5)); start=np.array([.25,.55,1.0])*(.25+lum[:,None]*1.2); col=(start*(1-a[:,None])*1.7+cc*a[:,None])*tw[:,None]; on=ease((t-5.55)/.35)
        if on>=1: p=p[:1]*0-90; sz=sz[:1]; col=col[:1]
        quads(do,p,sz,col); de.inputs[1].default_value=2.4*(1-on*.6); wl.data.energy=9000*ease((t-1.2)/1.6)*(1-ease((t-4.5)/.9)); setimg(t0,max(0,(t-5.7)*30)); P_(m).inputs['Emission Strength'].default_value=1.7*on
        c=V((kf(t,(0,-14),(4.3,7),(5.7,-3),(8.2,-9)),kf(t,(0,-62),(4.2,-47),(5.7,-27),(8.2,-23.5)),kf(t,(0,18),(4.2,12),(5.7,7.4),(8.2,7.0))))+handshake(t,.2,1.5); look(c,(0,0,kf(t,(0,12),(4.2,11.5),(5.6,4.8))),34,(c-V((0,-3 if t<4.4 else 0,8 if t<4.4 else 4.7))).length,8)
if PART=='X4':        # the phone is full; its games move to a locked place of your own, and flow back only as you play
    e,m,t0=phone(); stand(e,(-15,0,8.75),12,0,90); light('key','AREA',(.55,.7,1),12000,36,(-30,-30,44),(0,0,8),9); light('rim','AREA',(.35,.6,1),26000,50,(20,40,30),(0,0,8),12); light('rim2','AREA',(.35,.6,1),12000,30,(-48,26,16),(-14,0,8),6)
    G=[]; ty=[(.9,.22,.12),(.1,.35,.95),(.95,.6,.08),(.12,.7,.35),(.55,.16,.9),(.9,.12,.4),(.08,.65,.8),(.85,.85,.9)]; M4=[mat('g%d'%i,c,.28,coat=.8,em=c,k=.35) for i,c in enumerate(ty)]; pic=[]
    for i in range(5): mm,tt=screenmat('pic%d'%i); setimg(tt,i*23+5); P_(mm).inputs['Emission Strength'].default_value=1.1; pic.append(mm)
    NXg,NYg=4,8; ew=6.6/NXg; eq=e.rotation_quaternion@Q((0,0,1),rad(-90))
    for j in range(NYg):
        for i in range(NXg): q=slab('game',ew*.88,ew*.88,.5,.36,M4[rnd.randrange(8)],.09); f_=scrmesh('p',ew*.74,ew*.74,.26,rnd.choice(pic),q,.262) if rnd.random()<.55 else None; G.append((q,V(((i-(NXg-1)/2)*ew,(j-(NYg-1)/2)*ew*1.12-.2,.75)),rnd.random(),V((rnd.random(),rnd.random(),rnd.random())).normalized()))
    st=mat('steel',(.42,.44,.48),.24,1); dk=mat('dark',(.02,.022,.028),.4,.8); VP=V((16,2,11.5)); vr=obj('vault',None); vr.location=VP; vr.rotation_euler=(rad(90),0,rad(-14))
    def cyl(r,d,m_,z,p,n=96,bv=.12): bpy.ops.mesh.primitive_cylinder_add(vertices=n,radius=r,depth=d); q=bpy.context.object; q.data.materials.append(m_); q.parent=p; q.location=(0,0,z); b=q.modifiers.new('b','BEVEL'); b.width=bv; b.segments=4; [setattr(x,'use_smooth',True) for x in q.data.polygons]; return q
    def tor(r,rr_,m_,z,p): bpy.ops.mesh.primitive_torus_add(major_radius=r,minor_radius=rr_,major_segments=128,minor_segments=24); q=bpy.context.object; q.data.materials.append(m_); q.parent=p; q.location=(0,0,z); [setattr(x,'use_smooth',True) for x in q.data.polygons]; return q
    tor(9.3,.95,st,0,vr); tor(8.1,.30,dk,.3,vr); ringm=mat('ring',(.02,.02,.02),.3,0,BLUE,8); tor(8.55,.10,ringm,.9,vr); cyl(8.2,.4,mat('in',(.01,.012,.02),.5,0,BLUE,.10),-5.5,vr); inl=light('inl','POINT',BLUE,9000,1.5,p=vr); inl.location=(0,0,-2.5)
    bpy.ops.mesh.primitive_cylinder_add(vertices=96,radius=8.3,depth=5.6,end_fill_type='NOTHING',location=(0,0,-2.8)); q=bpy.context.object; q.parent=vr; q.data.materials.append(dk)
    for i in range(20): a_=i/20*6.283; q=cyl(.32,.5,st,.75,vr,24,.05); q.location=(math.cos(a_)*9.3,math.sin(a_)*9.3,.85)
    dr=obj('door',None,vr); cyl(7.9,1.0,st,0,dr); tor(6.6,.16,dk,.52,dr); tor(4.6,.10,ringm,.55,dr); wh=obj('wheel',None,dr)
    for i in range(8): a_=i/8*6.283; q=cyl(.42,3.0,st,.4,dr,24,.06); q.rotation_euler=(0,rad(90),a_); q.location=(math.cos(a_)*6.4,math.sin(a_)*6.4,.45)
    lk=mat('lock',(.9,.95,1),.2,0,(.35,.7,1),4.5); slab('lb',3.0,2.4,.6,.35,lk,.1,wh,.9).location=(0,-.7,.9); bpy.ops.mesh.primitive_torus_add(major_radius=1.0,minor_radius=.22,major_segments=48,minor_segments=16); q=bpy.context.object; q.data.materials.append(lk); q.parent=wh; q.location=(0,.75,.9); q.scale=(1,1.25,1)
    do,de=dots('dots',5); n=1500; fa=rg.uniform(0,1,n); fb=rg.normal(0,1,(n,2)); redl=light('red','AREA',HOT,0,16,(-15,12,9),(-15,0,9))
    def step(f,t):
        full=ease((t-.1)/.8); rq=e.rotation_quaternion@Q((0,0,1),rad(-90)); 
        for (q,h_,r_,ax) in G:
            jj=(h_.y+7)/14; t1=2.3+(1-jj)*1.35+r_*.4; u=ease((t-t1)/1.25); u=max(0,min(1,u)); born=ease((t-.05-jj*.75-r_*.15)/.3); h2=h_.copy(); h2.y+=(1-born)*3; p0=V(e.location)+rq@h2; p1=VP+V((-1.0,-5+u*8,0))+V((r_-.5,0,ax.x-.5))*3; mid=(p0+p1)/2+V((0,-9,9+r_*5)); p=p0*(1-u)**2+mid*2*u*(1-u)+p1*u*u; q.location=p; q.rotation_mode='QUATERNION'; q.rotation_quaternion=Q(ax,math.sin(u*math.pi)*2.4)@rq; k_=born*(1-.75*max(0,u-.75)*4*.25); q.scale=(max(.001,k_*(1 if u<.98 else .001)),)*3
        cl=ease((t-5.0)/.9); dr.location=(kf(t,(5.0,0),(5.9,0)),0,kf(t,(4.8,9.5),(5.8,.55))); dr.location.x=(1-cl)*13.5; wh.rotation_euler=(0,0,rad(kf(t,(5.8,110),(6.4,0)))); inl.data.energy=9000*(1-cl)+1500; P_(ringm).inputs['Emission Strength'].default_value=4+14*ease((t-6.2)/.3)*(1-.5*ease((t-6.6)/.8)); redl.data.energy=26000*full*(1-ease((t-2.4)/1.2))*(1+.25*math.sin(t*13))
        ro=kf(t,(5.9,90),(6.7,0)); stand(e,(-15+2.0*(1-ro/90),0,8.75-1.2*(1-ro/90)),12,0,ro) if t>5.8 else None
        on=ease((t-6.7)/.5); setimg(t0,(t-6.6)*30+30 if t>6.6 else 0); P_(m).inputs['Emission Strength'].default_value=1.6*on
        k_=ease((t-6.3)/.7); u=(fa+t*.42)%1; vis=u<k_*1.2; p0=np.array([VP.x-7.5,-1.5,VP.z]); p1=np.array([-12.0,-1.2,8.8]); md=(p0+p1)/2+np.array([0,-3,6.5]); P=p0*((1-u)**2)[:,None]+md*(2*u*(1-u))[:,None]+p1*(u*u)[:,None]; w_=(.25+.9*np.sin(u*math.pi))*.42; P[:,1]+=fb[:,0]*w_; P[:,2]+=fb[:,1]*w_; P[~vis]=-90; quads(do,P,np.full(n,.055),np.tile([[.15,.5,1.0]],(n,1))*(.5+fa[:,None]*1.6))
        c=V((kf(t,(0,-17),(2.2,-12),(4.6,1),(9,2)),kf(t,(0,-34),(2.2,-40),(4.6,-58),(9,-54)),kf(t,(0,9),(4.6,14),(9,13))))+handshake(t,.2,1.5); look(c,(kf(t,(0,-15),(2.2,-13),(4.6,.6)),0,kf(t,(0,8.6),(4.6,10.2))),38,None)
def text3(t,size,depth,m,bev=.03,p=None,al='CENTER',fn='InterDisplay-Black.otf'):
    c_=bpy.data.curves.new('t','FONT'); c_.body=t; c_.font=bpy.data.fonts.load(A+'/'+fn,check_existing=True); c_.size=size; c_.extrude=depth/2; c_.bevel_depth=bev; c_.bevel_resolution=3; c_.align_x=al; c_.align_y='BOTTOM_BASELINE'; c_.materials.append(m); o=obj('t',c_,p); o.rotation_euler=(rad(90),0,0); return o
def emi(n,col,k): m=mat(n,(.01,.01,.012),.25,0,col,k); return m
if PART=='X5':        # two of the same phone, the same road; what each takes from the chip stands behind it as a column of light
    eL,mL,tL=phone(); eR,mR,tR=phone(); PL,PR=V((-11.2,0,4.5)),V((11.2,0,4.5)); stand(eL,PL,-15,-3); stand(eR,PR,15,-3)
    light('key','AREA',(.75,.82,1),9000,40,(0,-40,34),(0,0,5),10); rL=light('rimL','AREA',HOT,0,30,(-22,24,16),(-11,0,5),12); rR=light('rimR','AREA',BLUE,0,30,(22,24,16),(11,0,5),12); uL=light('uL','AREA',HOT,0,12,(-11,5,.6),(-11,0,5)); uR=light('uR','AREA',BLUE,0,12,(11,5,.6),(11,0,5)); sm=smokecards(26)
    gl=mat('tube',(.6,.7,.8),.04,0,alpha=.13,coat=1); HH=26.0; cols=[]
    for x,col,v,lab in((-11.2,(1,.24,.05),60,'44–60 %'),(11.2,(.10,.42,1.0),23,'21–23 %')):
        cx_=x*1.92
        bpy.ops.mesh.primitive_cylinder_add(vertices=96,radius=1.9,depth=HH,location=(cx_,9,HH/2)); q=bpy.context.object; q.data.materials.append(gl); [setattr(f_,'use_smooth',True) for f_ in q.data.polygons]
        bpy.ops.mesh.primitive_torus_add(major_radius=2.0,minor_radius=.10,location=(cx_,9,HH)); bpy.context.object.data.materials.append(mat('cap',(.5,.52,.56),.2,1))
        em=emi('fill',col,0); [None]; bpy.ops.mesh.primitive_cylinder_add(vertices=96,radius=1.62,depth=1,location=(cx_,9,.5)); q=bpy.context.object; q.data.materials.append(em); [setattr(f_,'use_smooth',True) for f_ in q.data.polygons]
        tm=emi('num',tuple(.35+.65*c for c in col),0); tx=text3(lab,3.9,.35,tm,.05); tx.location=(x,3,11.6); tx.data.space_character=1.07; t2=emi('sm',(.8,.85,.95),0); ty=text3("of the chip's power",1.05,.05,t2,.0,fn='InterDisplay-SemiBold.otf'); ty.location=(x,3,10.0); t3=emi('nm',tuple(.5+.5*c for c in col),0); tz=text3('NORMAL WAY' if x<0 else 'HALLOW',1.5,.12,t3,.02,fn='InterDisplay-Bold.otf'); tz.location=(x,3,15.7); lt=light('cl','POINT',col,0,2,(cx_,5,6)); cols.append((q,em,v,tm,t2,t3,lt))
    stick=[]; k=0; rr=random.Random(5)
    while len(stick)<NF+9: hold=1 if rr.random()<.93 else rr.choice([3,4]); stick+=[k]*hold; k+=hold
    def step(f,t):
        a1=ease((t-.5)/1.5); a2=ease((t-2.9)/1.3); setimg(tL,stick[f]+20); setimg(tR,f+20); P_(mL).inputs['Emission Strength'].default_value=1.5; P_(mR).inputs['Emission Strength'].default_value=1.5
        for (q,em,v,tm,t2,t3,lt),u,t0 in((cols[0],a1,.3),(cols[1],a2,2.75)):
            wb=1+.02*math.sin(t*9)*(v>30); h=max(.02,HH*v/100*u*wb); q.scale=(1,1,h); q.location.z=h/2+.02; P_(em).inputs['Emission Strength'].default_value=5.5*u; b=ease((t-t0-.6)/.4); P_(tm).inputs['Emission Strength'].default_value=1.5*b; P_(t2).inputs['Emission Strength'].default_value=1.0*b; P_(t3).inputs['Emission Strength'].default_value=1.4*ease((t-t0)/.3); lt.data.energy=9000*u*(v/40)
        rL.data.energy=26000*a1*(1+.1*math.sin(t*21)); uL.data.energy=2200*a1; rR.data.energy=18000*ease((t-2.6)/.8); uR.data.energy=1500*a2; smoke(sm,t+2,-13.5,4.5,7.0,5,.20*a1,9,2.3,4.2)
        c=V((kf(t,(0,-20),(1.9,-12.5),(3.1,12.5),(4.4,14),(5.7,0)),kf(t,(0,-27),(1.9,-35),(3.1,-35),(4.4,-36),(5.9,-60),(7.2,-57)),kf(t,(0,4.2),(1.9,9),(4.4,9),(5.9,12.5)))); l=(kf(t,(0,-12.5),(2.0,-14.2),(3.2,14.2),(4.4,14.0),(5.7,0)),2,kf(t,(0,5),(1.9,9.6),(4.4,9.6),(5.9,11.4))); look(c+handshake(t,.25,2),l,34,None)
if PART=='X6':        # along the twenty minutes that were measured on the phone: height is frames a second
    import json; D=json.load(open(A+'/data.json')); SX=150/1200.; Z=lambda v:(v-60)*.34+1.0; TT=1200.
    light('key','AREA',(.5,.62,1),30000,80,(60,-60,60),(70,0,8),30)
    def line(key,y,col,k_,r):
        P=[(q[0]*SX,y,Z(q[1])) for q in D[key]]; c_=bpy.data.curves.new(key,'CURVE'); c_.dimensions='3D'; sp=c_.splines.new('POLY'); sp.points.add(len(P)-1); [setattr(q,'co',(*p,1)) for q,p in zip(sp.points,P)]; c_.bevel_depth=r; c_.bevel_resolution=4; c_.bevel_factor_mapping_end='RESOLUTION'; c_.materials.append(emi(key,col,k_)); return obj(key,c_),P
    lo,Po=line('off',4.2,(1,.22,.04),9,.16); ln,Pn=line('on',-3.0,(.12,.45,1),10,.22)
    def cur(name,col,a_):       # a thin curtain of light under each line
        m=bpy.data.materials.new(name); m.use_nodes=True; T=m.node_tree; T.nodes.clear(); o=T.nodes.new('ShaderNodeOutputMaterial'); e=T.nodes.new('ShaderNodeEmission'); e.inputs[0].default_value=(*col,1); e.inputs[1].default_value=1.3; tr=T.nodes.new('ShaderNodeBsdfTransparent'); mx=T.nodes.new('ShaderNodeMixShader'); at=T.nodes.new('ShaderNodeAttribute'); at.attribute_name='a'; ml=T.nodes.new('ShaderNodeMath'); ml.operation='MULTIPLY'; ml.inputs[1].default_value=a_; T.links.new(at.outputs['Fac'],ml.inputs[0]); T.links.new(ml.outputs[0],mx.inputs[0]); T.links.new(tr.outputs[0],mx.inputs[1]); T.links.new(e.outputs[0],mx.inputs[2]); T.links.new(mx.outputs[0],o.inputs[0]); me=bpy.data.meshes.new(name); me.from_pydata([(0,0,-9),(1,0,-9),(0,1,-9)],[],[(0,1,2)]); me.materials.append(m); q=obj(name,me); q.visible_shadow=False; return q
    co_,cn_=cur('co',(1,.22,.04),.34),cur('cn',(.12,.45,1),.34)
    def curt(o,P,n):
        v=[];f=[];al=[]
        for i,(x,y,z) in enumerate(P[:n]): v+=[(x,y,z),(x,y,z-7 if z-7>0 else .02)]; al+=[1,0]; f+=[(2*i-2,2*i-1,2*i+1,2*i)] if i else []
        if n<2: return
        me=bpy.data.meshes.new('c'); me.from_pydata(v,[],f); me.materials.append(o.data.materials[0]); a_=me.attributes.new('a','FLOAT','POINT'); a_.data.foreach_set('value',al); old=o.data; o.data=me; bpy.data.meshes.remove(old)
    gm=emi('grid',(.4,.5,.7),.35); tmw=emi('tw',(.8,.87,1),1.5)
    nums=[]
    for v in(60,90,120):
        bpy.ops.mesh.primitive_cube_add(size=1,location=(75,8,Z(v))); q=bpy.context.object; q.scale=(150,.03,.05); q.data.materials.append(gm)
        for x in(0,30,60,90,120): o=text3(str(v),2.4,.04,tmw,0,fn='InterDisplay-Bold.otf'); o.location=(x+5,8,Z(v)+.35); nums.append(o)
    for m_ in(0,5,10,15,20): bpy.ops.mesh.primitive_cube_add(size=1,location=(m_*7.5,0,.03)); q=bpy.context.object; q.scale=(.07,22,.03); q.data.materials.append(gm); o=text3('%d min'%m_,4.2,.04,tmw,0,al='LEFT',fn='InterDisplay-Bold.otf'); o.rotation_euler=(0,0,0); o.location=(m_*7.5+.8,-13.5,.06)
    hb=emi('hb',(.5,.75,1),30); ho=emi('ho',(1,.5,.2),30); bs=[]
    for m_ in(hb,ho): bpy.ops.mesh.primitive_uv_sphere_add(radius=.42,segments=32,ring_count=16); q=bpy.context.object; q.data.materials.append(m_); bs.append(q)
    pl=[light('pb','POINT',(.12,.45,1),5000,1),light('po','POINT',(1,.22,.04),5000,1)]
    LA=text3('HALLOW',3.0,.10,emi('la',(.35,.65,1),2.4),.02,al='LEFT'); LB=text3('NORMAL WAY',2.4,.10,emi('lb',(1,.42,.18),2.4),.02,al='LEFT')
    def step(f,t):
        g=min(1,max(0,(t-.15)/4.6)); g=g*g*(3-2*g)*.35+g*.65; n=max(2,int(g*(len(Pn)-1))+1)
        for c_,P,b,l_ in((ln,Pn,bs[0],pl[0]),(lo,Po,bs[1],pl[1])): i=min(len(P)-1,g*(len(P)-1)); j=int(i); u=i-j; a_=V(P[j]); b_=V(P[min(j+1,len(P)-1)]); h=a_+(b_-a_)*u; c_.data.bevel_factor_end=max(.0005,i/(len(P)-1)); b.location=h; l_.location=h+V((0,-1.5,0))
        LA.location=V(bs[0].location)+V((1.6,-1,1.2)); LB.location=V(bs[1].location)+V((1.6,-6,-4.2)); LB.location.z=max(3,min(LB.location.z,14)); curt(cn_,Pn,n); curt(co_,Po,n); hx=g*150; e_=ease((t-4.55)/1.5)
        for o in nums: k_=ease((hx-o.location.x-4)/7); o.scale=(max(.001,k_),)*3; o.hide_render=k_<=.002      # a number comes once the line has passed it: never under a name
        c=V((hx-17+kf(t,(0,-4),(1.5,0)),-33+t*1.2,20+1.2*math.sin(t*1.1)))*(1-e_)+V((82,-172,46))*e_; l=V((hx+3,1,14.6))*(1-e_)+V((82,2,12.5))*e_; look(c+handshake(t,.35,1.8),l,30,None)
if PART in('X7','X8'):
    NM='HALLOW' if PART=='X7' else 'SHADOWFALL'
if PART=='X7':        # the name, in dark metal, and one light that finds it
    tt=mat('tt',(.24,.25,.27),.24,1); T=tt.node_tree; nz=T.nodes.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value=3; nz.inputs['Detail'].default_value=8; mp=T.nodes.new('ShaderNodeMapping'); mp.inputs['Scale'].default_value=(.4,9,9); tc=T.nodes.new('ShaderNodeTexCoord'); T.links.new(tc.outputs['Object'],mp.inputs[0]); T.links.new(mp.outputs[0],nz.inputs[0]); mr=T.nodes.new('ShaderNodeMapRange'); mr.inputs[3].default_value=.16; mr.inputs[4].default_value=.38; T.links.new(nz.outputs[0],mr.inputs[0]); T.links.new(mr.outputs[0],P_(tt).inputs['Roughness'])
    o=text3(NM,9.4,2.4,tt,.16); o.data.space_character=1.12; o.location=(0,0,.05); bk=emi('bk',(.10,.42,1.0),0); o2=text3(NM,9.4,.10,bk,.24); o2.data.space_character=1.12; o2.location=(0,1.45,.05)
    sw=light('sw','AREA',(.9,.95,1),52000,4,(0,-16,14),(0,0,4),26); r1=light('r1','AREA',(.25,.5,1),0,60,(0,30,22),(0,0,4),10); tp=light('tp','AREA',(.6,.75,1),0,50,(0,-4,34),(0,0,3),8)
    ky7=light('ky7','AREA',(.8,.88,1),0,30,(-20,-44,22),(0,0,4),6)
    def step(f,t):
        x=kf(t,(0,-52),(2.3,30)); sw.location=(x,-15,13); sw.rotation_euler=(V((x,-15,13))-V((x*.75,0,4))).to_track_quat('Z','Y').to_euler(); k=ease((t-1.5)/1.0); r1.data.energy=60000*k; tp.data.energy=3500*k; ky7.data.energy=26000*ease((t-2.2)/.9); P_(bk).inputs['Emission Strength'].default_value=9*k
        c=V((kf(t,(0,-19),(4,0)),kf(t,(0,-28),(4,-42)),kf(t,(0,1.6),(4,4.4)))); look(c+handshake(t,.15,1.2),(kf(t,(0,-10),(3.2,0)),0,kf(t,(0,3.4),(4,3.7))),32,None)
if PART=='X8':        # the next game's name: broken stone, something violet alive inside it
    import bmesh
    st=mat('st',(.16,.155,.16),.72); T=st.node_tree; N=T.nodes.new; tc=N('ShaderNodeTexCoord'); n1=N('ShaderNodeTexNoise'); n1.inputs['Scale'].default_value=.55; n1.inputs['Detail'].default_value=12; n1.inputs['Roughness'].default_value=.62; T.links.new(tc.outputs['Object'],n1.inputs[0]); cr=N('ShaderNodeMapRange'); cr.inputs[1].default_value=.3; cr.inputs[2].default_value=.72; cr.inputs[3].default_value=.12; cr.inputs[4].default_value=.46; T.links.new(n1.outputs[0],cr.inputs[0]); T.links.new(cr.outputs[0],P_(st).inputs['Base Color']); ns=N('ShaderNodeTexNoise'); ns.inputs['Scale'].default_value=.6; ns.inputs['Detail'].default_value=6; T.links.new(tc.outputs['Object'],ns.inputs[0]); va=N('ShaderNodeVectorMath'); va.operation='MULTIPLY_ADD'; T.links.new(ns.outputs['Color'],va.inputs[0]); va.inputs[1].default_value=(1.7,)*3; T.links.new(tc.outputs['Object'],va.inputs[2]); vo=N('ShaderNodeTexVoronoi'); vo.feature='DISTANCE_TO_EDGE'; vo.inputs['Scale'].default_value=.30; T.links.new(va.outputs[0],vo.inputs['Vector']); ck=N('ShaderNodeMapRange'); ck.inputs[1].default_value=.020; ck.inputs[2].default_value=.002; T.links.new(vo.outputs[0],ck.inputs[0]); pw=N('ShaderNodeMath'); pw.operation='MULTIPLY'; pw.inputs[1].default_value=0; T.links.new(ck.outputs[0],pw.inputs[0]); P_(st).inputs['Emission Color'].default_value=(.34,.10,1,1); T.links.new(pw.outputs[0],P_(st).inputs['Emission Strength']); sb=N('ShaderNodeMath'); sb.operation='MULTIPLY_ADD'; T.links.new(ck.outputs[0],sb.inputs[0]); sb.inputs[1].default_value=-1.6; T.links.new(n1.outputs[0],sb.inputs[2]); bp_=N('ShaderNodeBump'); bp_.inputs['Distance'].default_value=.5; bp_.inputs['Strength'].default_value=.9; T.links.new(sb.outputs[0],bp_.inputs['Height']); T.links.new(bp_.outputs[0],P_(st).inputs['Normal'])
    rt=obj('rt',None); o=text3(NM,8.0,2.6,st,.10,rt); o.data.space_character=1.04; o.location=(0,0,3.2); o0=text3('PROJECT',1.7,.3,emi('pj',(.75,.8,.95),1.6),.02,rt,fn='InterDisplay-SemiBold.otf'); o0.data.space_character=2.4; o0.location=(0,-.5,10.6)
    ky=light('ky','AREA',(.86,.90,1),90000,20,(-30,-38,30),(0,0,6),12); r1=light('r1','AREA',(.42,.16,1),0,70,(0,34,20),(0,0,6),14); lo_=light('lo','AREA',(1,.55,.30),9000,20,(38,-18,6),(0,0,6)); sm=smokecards(16); do,de=dots('dots',5); n=420; e0=rg.uniform([-40,-22,0],[40,18,26],(n,3)); ev=rg.normal([1.2,-.4,2.0],[1.0,.8,.9],(n,3)); ph=rg.uniform(0,6.28,(n,3)); ch=[]
    for i in range(90): bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1,radius=1); q=bpy.context.object; q.data=q.data.copy(); [setattr(v_,'co',v_.co*rnd.uniform(.55,1.25)) for v_ in q.data.vertices]; q.data.materials.append(st); x_=rnd.uniform(-26,26); ch.append((q,V((x_,rnd.uniform(-1.5,1.5),rnd.uniform(3.5,9))),V((rnd.uniform(-9,9)+x_*.25,rnd.uniform(-20,-2),rnd.uniform(-2,15))),rnd.uniform(.08,.42),V((rnd.random(),rnd.random(),rnd.random())).normalized(),rnd.uniform(2,11)))
    def step(f,t):
        s_=kf(t,(0,3.6),(.24,1.0)) if t<.24 else 1; rt.scale=(s_,)*3; rt.location=(0,-26*(s_-1)/2.6,0); im_=max(0,t-.24); pw.inputs[1].default_value=7*ease(im_/.5)*(1+.35*math.exp(-im_*2)+.10*math.sin(t*5)); r1.data.energy=26000*ease(im_/.6)
        for q,p0,v_,r_,ax,w_ in ch: u=im_; q.location=p0+v_*u+V((0,0,-16*u*u)); q.location.z=max(r_*.5,q.location.z) if u<9 else 0; q.scale=(r_ if u>0 else .0001,)*3; q.rotation_mode='QUATERNION'; q.rotation_quaternion=Q(ax,w_*min(u,1.2))
        p=e0+ev*t+np.sin(ph+t*1.3)*.8; p[:,2]=np.mod(p[:,2],26); quads(do,p,np.full(n,.040),np.tile([[.55,.38,1.0]],(n,1))*(.4+.9*np.abs(np.sin(ph[:,:1]+t*2))))
        smoke(sm,t+1.5,0,7,0,30,.22*ease(im_/.4),8,3.4,9)
        c=V((kf(t,(0,3),(7.4,-3)),-40-t*.7,6.0)); look(c+handshake(t,.12+2.2*math.exp(-im_*7)*(t>=.24),9 if im_<.6 else 1.4),(0,0,7.0),32,None)
if PART=='X9':        # the game fills the picture; then the camera goes back and it was a phone all along
    e,m,t0=phone(); stand(e,(0,0,5.2),0,0); light('key','AREA',(.7,.8,1),9000,34,(-32,-30,34),(0,0,5),10); r1=light('rim','AREA',(.35,.6,1),22000,46,(28,32,22),(0,0,5),12); light('rim2','AREA',(1,.62,.35),9000,30,(-36,26,12),(0,0,5),6); do,de=dots('dots',5); n=260; e0=rg.uniform([-34,-26,0],[34,20,24],(n,3)); ev=rg.normal([.5,-.3,.25],[.4,.3,.3],(n,3))
    def step(f,t):
        setimg(t0,f+60); P_(m).inputs['Emission Strength'].default_value=1.0+.5*ease((t-.8)/1.2); stand(e,(0,0,5.2),kf(t,(.8,0),(4.6,-17)),kf(t,(.8,0),(4.6,-4)))
        u=max(0,(t-.75)/3.85); u=(1-(1-u)**2.6)*ease(u*2.2+.0) if u>0 else 0; d=15.4+(47-15.4)*u; a_=rad(-24*u); c=V((math.sin(a_)*d,-math.cos(a_)*d,5.2+3.6*u)); quads(do,e0+ev*t,np.full(n,.022),np.tile([[.6,.75,1.0]],(n,1))*(.2+.5*rg.random((n,1))*0+.3)); look(c+handshake(t,.10*u,1.4),(0,0,5.2+.1*u),50,(c-V((0,0,5.2))).length,5.6)
if PART=='X10':       # the game's own car, the one that drives on the phone, breaks out of the glass
    e,m,t0=phone(); stand(e,(0,0,4.02),0,0); HERE=os.path.dirname(os.path.abspath(__file__)); BK=os.path.join(HERE,'..','..','SaltlineBake'); FA,FB=sorted(glob.glob(A+'/front/*.jpg')),sorted(glob.glob(A+'/road/*.jpg'))
    def setp(L_,i):
        im=bpy.data.images.load(L_[max(0,min(len(L_)-1,int(i)))],check_existing=True); old=t0.image; t0.image=im
        if old!=im and old.users==0: bpy.data.images.remove(old)
    def mix_(nt,fac,a_,b_,kind='RGBA'):
        n=nt.nodes.new('ShaderNodeMix'); n.data_type=kind; q=(0,6,7,2) if kind=='RGBA' else (0,4,5,1); [nt.links.new(s_,n.inputs[i_]) for s_,i_ in zip((fac,a_,b_),q)]; return n.outputs[q[3]]
    PC=os.path.join(BK,'parts','p40_car.py'); ns=dict(bpy=bpy,os=os,sys=sys,math=math,time=time,Vector=V,scn=S,S={'car':{'pos':[0,0,0],'yaw':-math.pi/2}},DAY=True,HERO=False,LOOK=True,AREA_RUN=False,ASSETS='',OUT=O,SEC='',mark=lambda k_:print('STEP',k_,flush=True),mix=mix_,img=lambda p_,c_:bpy.data.images.load(p_,check_existing=True),scan_nodes=None,__file__=os.path.join(BK,'bake.py')); S.unit_settings.scale_length=1.0; exec(compile(open(PC).read(),PC,'exec'),ns); S.unit_settings.scale_length=.01; rig=ns['rig']; cars=ns['car_objs']; KS=3.1; rig.scale=(.946*KS,)*3; rig.rotation_mode='XYZ'
    PL=-.42       # what is still behind the glass is not seen
    for mm in {q for o in cars if o.type=='MESH' for q in o.data.materials if q and q.use_nodes}:
        T=mm.node_tree; ou=[n for n in T.nodes if n.type=='OUTPUT_MATERIAL'][0]
        if not ou.inputs['Surface'].links: continue
        was=ou.inputs['Surface'].links[0].from_socket; ge=T.nodes.new('ShaderNodeNewGeometry'); sx=T.nodes.new('ShaderNodeSeparateXYZ'); T.links.new(ge.outputs['Position'],sx.inputs[0]); gt=T.nodes.new('ShaderNodeMath'); gt.operation='GREATER_THAN'; gt.inputs[1].default_value=PL; T.links.new(sx.outputs[1],gt.inputs[0]); tr=T.nodes.new('ShaderNodeBsdfTransparent'); mx=T.nodes.new('ShaderNodeMixShader'); T.links.new(gt.outputs[0],mx.inputs[0]); T.links.new(was,mx.inputs[1]); T.links.new(tr.outputs[0],mx.inputs[2]); T.links.new(mx.outputs[0],ou.inputs['Surface'])
    import re; WH=[o for o in cars if re.match(r'^Wheel(Front|Rear)[LR](\.\d+)?$',o.name)]; W0={o.name:o.rotation_euler.copy() for o in WH}; print('WHEELS',list(W0),flush=True)
    key=light('key','AREA',(.92,.96,1),17000,9,(-9,-16,24),(0,-9,1),46); s1=light('s1','AREA',(.45,.66,1),15000,3,(-26,-14,8),(0,-10,2),34); s2=light('s2','AREA',(1,.82,.62),9000,3,(27,-8,9),(0,-10,2),30); rm=light('rim','AREA',(.4,.62,1),30000,50,(0,34,24),(0,-4,3),14); fr=light('fr','AREA',(.8,.9,1),2600,16,(6,-44,14),(0,-10,2),6)
    por=light('por','AREA',(.75,.9,1),0,14.5,(0,-.75,4.0),(0,-20,2.5),6.4); por.visible_camera=False; por.visible_glossy=False; fl_=light('flash','POINT',(.8,.92,1),0,1.2,(0,-3,3.2)); hl=[]
    for x_ in(-.68,.68): h=light('hl','SPOT',(1,.96,.88),0,.12); h.data.spot_size=rad(62); h.data.spot_blend=.7; h.parent=rig; h.location=(x_,-2.42,.60); h.rotation_euler=(rad(-84),0,0); h.scale=(1/(.946*KS),)*3; hl.append(h)
    # the glass: small sharp pieces, each still carrying its bit of the picture
    im=bpy.data.images.load(FA[32]); iw,ih=im.size; px=np.empty(iw*ih*4,np.float32); im.pixels.foreach_get(px); px=px.reshape(ih,iw,4)[...,:3]**2.2; nx,ny=52,24; gx=np.linspace(-7.72,7.72,nx+1); gz=np.linspace(-3.47,3.47,ny+1); GX,GZ=np.meshgrid(gx,gz); j=rg.uniform(-.13,.13,(2,)+GX.shape); j[:,0]=j[:,-1]=0; j[:,:,0]=j[:,:,-1]=0; GX=GX+j[0]; GZ=GZ+j[1]; I=lambda a_,b_:np.stack([GX[a_,b_],np.zeros(np.shape(GX[a_,b_])),GZ[a_,b_]],-1)
    a_,b_=np.meshgrid(np.arange(ny),np.arange(nx),indexing='ij'); a_,b_=a_.ravel(),b_.ravel(); fl0=rg.random(len(a_))<.5; q00,q01,q10,q11=I(a_,b_),I(a_,b_+1),I(a_+1,b_),I(a_+1,b_+1); T1=np.where(fl0[:,None,None],np.stack([q00,q01,q11],1),np.stack([q00,q01,q10],1)); T2=np.where(fl0[:,None,None],np.stack([q00,q11,q10],1),np.stack([q01,q11,q10],1)); TR=np.concatenate([T1,T2]); ce=TR.mean(1); lo=TR-ce[:,None]; ns_=len(ce); ccol=px[np.clip(((ce[:,2]/6.94+.5)*ih).astype(int),0,ih-1),np.clip(((ce[:,0]/15.44+.5)*iw).astype(int),0,iw-1)]
    d_=ce-np.array([0,0,-1.3]); r_=np.linalg.norm(d_,axis=1); dl=r_*.035+rg.uniform(0,.05,ns_); im_=np.exp(-r_/4.2); vel=np.stack([d_[:,0]*rg.uniform(1.0,2.6,ns_)+rg.normal(0,1.6,ns_),-(3+30*im_*rg.uniform(.35,1.25,ns_)),d_[:,2]*rg.uniform(.8,2.2,ns_)+rg.uniform(1,7.5,ns_)*(.3+im_)],1); axn=rg.normal(0,1,(ns_,3)); axn/=np.linalg.norm(axn,axis=1)[:,None]; wsp=rg.uniform(2,13,ns_)
    gm=mat('shard',(.02,.025,.03),.05,.25,coat=1); T=gm.node_tree; at=T.nodes.new('ShaderNodeAttribute'); at.attribute_name='c'; T.links.new(at.outputs['Color'],P_(gm).inputs['Emission Color']); P_(gm).inputs['Emission Strength'].default_value=1; me=bpy.data.meshes.new('sh'); me.from_pydata([(0,0,-9),(1,0,-9),(0,1,-9)],[],[(0,1,2)]); me.materials.append(gm); sh=obj('shards',me); sm=smokecards(20); do,de=dots('dots',7); n=520; e0=rg.normal([0,-1.2,2.8],[2.2,.4,1.4],(n,3)); ev=np.stack([rg.normal(0,8,n),-rg.uniform(2,30,n),rg.uniform(-1,11,n)],1)
    TB=1.0; TE=2.7
    def pose(t):
        u_=max(0,t-TB); k_=1-(1-min(1,u_/TE))**2.3; s_=19.6*k_; y=6.55-s_; th=-ease((u_-.95)/1.5)*rad(13); x=-2.4*ease((u_-.8)/1.7); q=u_-.22; z=.58 if q<0 else max(0,.58+3.0*q-3.95*q*q); la=.945; w_=max(0,q-la); z+=.0; pi=0 if q<0 else rad(-3.2*math.sin(min(1,q/la)*math.pi*.9)+4.2*ease((q-.45)/.5)*math.exp(-w_*5)*math.cos(w_*11)); ro=rad(-2.6)*ease((u_-1.05)/.4)*(1-ease((u_-2.0)/.8)); return x,y,z,th,pi,ro,s_
    def step(f,t):
        setp(FA,f) if t<TB+.03 else setp(FB,(t-TB)*30); P_(m).inputs['Emission Strength'].default_value=1.12+(2.0*math.exp(-(t-TB)*5) if t>=TB else .5*ease((t-.6)/.4)*(1+.3*math.sin(t*90)))
        dt=.25/FPS
        for fr,tt in((0,t-dt),(2,t+dt)):
            x,y,z,th,pi,ro,s_=pose(tt); rig.location=(x,y,z); rig.rotation_euler=(pi,ro,th); rig.keyframe_insert('location',frame=fr); rig.keyframe_insert('rotation_euler',frame=fr)
            for o in WH: b0=W0[o.name]; st_=rad(-15)*ease((tt-TB-.8)/.5)*(1-.45*ease((tt-TB-2.0)/.8)) if 'Front' in o.name else 0; o.rotation_euler=(b0.x-(s_+tt*0)/1.0,b0.y,b0.z+st_); o.keyframe_insert('rotation_euler',frame=fr)
            c=V((kf(tt,(0,.0),(1.0,.6),(2.4,9.5),(4.0,15.5),(6.0,12.5)),kf(tt,(0,-27),(1.0,-20.5),(2.3,-27),(4.0,-29),(6.0,-32)),kf(tt,(0,5.2),(1.0,3.6),(2.4,2.0),(4.0,2.3),(6.0,3.4)))); l=V((kf(tt,(0,0),(1.2,0),(3.0,-1.3),(6,.3)),kf(tt,(0,0),(1.1,-1),(2.8,-10.5),(6,-9)),kf(tt,(0,4),(1.0,3.3),(2.6,2.0),(6,2.3)))); sk=.10+1.7*math.exp(-max(0,tt-TB)*5)*(tt>=TB)+.9*math.exp(-max(0,tt-TB-1.17)*7)*(tt>=TB+1.17); look(c+handshake(tt,sk,11 if sk>.3 else 1.5),l,34,(c-V((x,y-2.5,1.6))).length if tt>1.25 else (c-V((0,0,4))).length,5.6); cam.keyframe_insert('location',frame=fr); cam.keyframe_insert('rotation_euler',frame=fr)
        for o in [rig,cam]+WH:
            for fc in o.animation_data.action.fcurves:
                for kp in fc.keyframe_points: kp.interpolation='LINEAR'
        S.frame_set(1); u_=t-TB; x,y,z,th,pi,ro,s_=pose(t); on=ease((u_-.05)/.25); por.data.energy=5200*on*(.35+.65*math.exp(-max(0,u_-.2)*.8)); fl_.data.energy=20000*math.exp(-max(0,u_)*9)*(u_>=0)
        for h in hl: h.data.energy=9000*ease((u_-.22)/.12)
        tau=np.maximum(0,u_-dl); 
        if u_<-.12: p_=ce*0+np.array([0,0,-50.]); R3=lo*0
        else:
            dr=(1-np.exp(-tau*.55))/.55; p_=ce+np.array([0,-.47,4.02])+vel*dr[:,None]; p_[:,2]-=6.5*tau**2; hit=p_[:,2]<.04; p_[:,2]=np.maximum(p_[:,2],.04); an=wsp*np.minimum(tau,.9)*np.where(hit,.9,1.0); c_,s2_=np.cos(an)[:,None,None],np.sin(an)[:,None,None]; K_=axn[:,None,:]; R3=lo*c_+np.cross(np.broadcast_to(K_,lo.shape),lo)*s2_+K_*(lo*K_).sum(-1,keepdims=True)*(1-c_); R3[hit]=np.stack([lo[hit][...,0],lo[hit][...,2],lo[hit][...,1]],-1)
        cl=ccol*(1.35*np.exp(-tau*1.5)+.03)[:,None]*(1 if u_>-.12 else 0); meshset(sh,(p_[:,None]+R3).reshape(-1,3),np.arange(ns_*3).reshape(-1,3),np.concatenate([cl,np.ones((ns_,1))],1))
        q=max(0,u_); p=e0+ev*(1-math.exp(-q*.8))/.8; p[:,2]=np.maximum(.05,p[:,2]-4.5*q*q); quads(do,p if u_>0 else p*0-90,np.full(n,.030),np.tile([[1,.86,.62]],(n,1))*math.exp(-q*1.1)*1.6); smoke(sm,t+1,x*.4,min(-.8,y*.45),.6,6,.09*ease(u_/.35)*(1-.5*ease((u_-2.5)/2)),2.6,2.6,5)
    S.render.use_motion_blur=True; S.render.motion_blur_shutter=1.0
if PART=='X13':       # no console, no PC, no cloud: one after the other they go into the phone
    e,m,t0=phone(); stand(e,(0,-3,4.02),0,0); dk=mat('dk',(.018,.019,.022),.32,.5,coat=.5); wt=mat('wt',(.42,.43,.45),.35,0,coat=.6); gls=mat('gls',(.01,.012,.016),.04,0,coat=1,alpha=.16); bl=emi_=None
    def em(n_,c_,k_): return mat(n_,(.01,.01,.012),.3,0,c_,k_)
    def box(p_,s_,mm,par,bv=.12): bpy.ops.mesh.primitive_cube_add(size=1); q=bpy.context.object; q.scale=s_; bpy.ops.object.transform_apply(location=False,rotation=False,scale=True); q.location=p_; q.parent=par; q.data.materials.append(mm); b=q.modifiers.new('b','BEVEL'); b.width=bv; b.segments=4; return q
    def ring(p_,r0,mm,par): bpy.ops.mesh.primitive_torus_add(major_radius=r0,minor_radius=.09,major_segments=72,minor_segments=12); q=bpy.context.object; q.location=p_; q.rotation_euler=(rad(90),0,0); q.data.materials.append(mm); q.parent=par; return q
    pc=obj('pc',None); w_,h_,d_=5.4,12.6,12.0
    for p_,s_ in(((0,0,h_/2-.2),(w_,d_,.4)),((0,0,-h_/2+.2),(w_,d_,.4)),((0,d_/2-.2,0),(w_,.4,h_)),((-w_/2+.15,0,0),(.3,d_,h_)),((w_/2-.15,0,0),(.3,d_,h_))): box(p_,s_,dk,pc)
    box((0,-d_/2+.1,0),(w_-.3,.16,h_-.6),gls,pc,.05); RG=[(1,.12,.5),(.45,.2,1),(.1,.7,1)]
    for i in range(3): z_=3.9-i*3.9; ring((0,-d_/2+.7,z_),1.65,em('rg%d'%i,RG[i],9),pc); ring((0,-d_/2+.75,z_),.55,em('rh%d'%i,RG[i],4),pc); [setattr(box((0,-d_/2+1.0,z_),(2.9,.08,.42),dk,pc,.02),'rotation_euler',(0,rad(k_*36),0)) for k_ in range(5)]
    co=obj('con',None); box((-.95,0,0),(1.5,8.2,10.6),wt,co,.55); box((.95,0,0),(1.5,8.2,10.6),wt,co,.55); box((0,.1,0),(1.2,7.6,10.0),dk,co,.1); box((0,-3.98,0),(.14,.1,8.6),em('cl',(.2,.55,1),9),co,.02); [box((-.95,-4.12,z_),(.9,.06,.09),dk,co,.01) for z_ in np.linspace(-4,4,16)]
    rk=obj('rk',None); box((0,0,0),(9,7,19),dk,rk,.2); leds=[]
    for i in range(15):
        z_=-8.6+i*1.23; box((0,-3.55,z_),(8.2,.12,1.02),mat('rk%d'%i,(.028,.03,.034),.4,.6),rk,.04)
        for k_ in range(9): leds.append(box((-3.6+k_*.42,-3.66,z_),(.16,.05,.16),em('ld%d_%d'%(i,k_),(.1,.45,1) if rnd.random()<.75 else (.2,1,.5),7),rk,.01))
    TH=[(co,V((13.5,3.5,5.3)),rad(-24),.62),(pc,V((-14.0,3.0,6.3)),rad(26),1.28),(rk,V((.5,17,9.5)),0,1.92)]
    key=light('key','AREA',(.85,.92,1),70000,34,(-24,-34,36),(0,2,5),10); light('k3','AREA',(.7,.8,1),30000,20,(26,-30,20),(6,3,6),8); light('rim','AREA',(.35,.6,1),42000,60,(0,44,26),(0,4,6),14); light('s2','AREA',(1,.75,.5),12000,26,(38,-6,12),(8,2,5),6); gl=light('gl','AREA',(.55,.8,1),0,15,(0,-3.7,4),(0,-20,3),6.5); gl.visible_camera=False; do,de=dots('dots',7); n=900; ph=rg.random((3,n)); of=rg.normal(0,1,(3,n,3))*np.array([2.6,3,4.6])
    def step(f,t):
        setimg(t0,max(0,(t-2.2)*30)); on=ease((t-2.25)/.22); pu=sum(math.exp(-max(0,t-tb-.55)*6)*(t>=tb+.55) for _,_,_,tb in TH); P_(m).inputs['Emission Strength'].default_value=1.55*on+.0; gl.data.energy=5200*pu+2200*on; P=[];C_=[]
        for i,(o,p0,yw,tb) in enumerate(TH):
            u=min(1,max(0,(t-tb)/.55)); k=u*u*u; s_=max(.0005,1-k)**1.15; tg=V((0,-3.4,4.0)); o.location=p0.lerp(tg,k)+V((0,0,2.2*math.sin(u*math.pi)*(1-k))); o.scale=(s_*(1-.35*math.sin(u*math.pi)),s_,s_*(1+.25*math.sin(u*math.pi))); o.rotation_euler=(0,u*u*rad(150)*(1 if i%2 else -1),yw+k*rad(200)); o.location.z=max(o.location.z,p0.z*s_)
            uu=np.clip((t-tb-ph[i]*.35)/.55,0,1); kk=(uu**2.2)[:,None]; a0=np.array(p0)+of[i]; p=a0*(1-kk)+np.array(tg)*kk; p[:,2]+=np.sin(uu*math.pi)*3*(ph[i]-.3); vis=(uu>0)&(uu<1); P.append(np.where(vis[:,None],p,-90)); C_.append(np.tile([[.35,.7,1.0]],(n,1))*(.6+1.4*ph[i][:,None]))
        quads(do,np.concatenate(P),np.full(3*n,.05),np.concatenate(C_)); c=V((kf(t,(0,-8),(2.4,2),(4.6,5)),kf(t,(0,-40),(2.3,-33),(3.1,-24),(4.6,-20.5)),kf(t,(0,6.4),(2.3,5.8),(4.6,5.0)))); look(c+handshake(t,.12+.5*pu,8 if pu>.2 else 1.4),(0,0 if t<2.3 else -2,kf(t,(0,7.0),(2.3,6.0),(3.1,4.2))),kf(t,(0,30),(4.6,33)),(c-V((0,-3,4))).length,8)
if PART=='X12':       # what comes next: a giant city, then a world of mountains and temples, each growing out of the phone
    e,m,t0=phone(); e.location=(0,0,.45); T=m.node_tree; [T.links.remove(l) for l in list(P_(m).inputs['Emission Color'].links)]; P_(m).inputs['Emission Color'].default_value=(.10,.35,1,1); ZB=.90
    key=light('key','AREA',(.45,.62,1),9000,30,(-26,-20,30),(0,0,3),10); rm=light('rim','AREA',(.35,.55,1),26000,46,(10,36,20),(0,0,3),12); s2=light('s2','AREA',(1,.5,.25),9000,24,(34,4,10),(0,0,3),6)
    # ---- the city
    bm_=mat('bld',(.030,.036,.050),.28,.3,coat=.6); T=bm_.node_tree; N=T.nodes.new; L_=T.links.new; g_=N('ShaderNodeNewGeometry'); at=N('ShaderNodeTexCoord'); oi=N('ShaderNodeObjectInfo')
    def M_(op,a_,b_=None):
        q=N('ShaderNodeMath'); q.operation=op
        for i_,v_ in enumerate((a_,b_)):
            if v_ is None: continue
            if isinstance(v_,(int,float)): q.inputs[i_].default_value=v_
            else: L_(v_,q.inputs[i_])
        return q.outputs[0]
    sp=N('ShaderNodeSeparateXYZ'); L_(at.outputs['Object'],sp.inputs[0]); nn=N('ShaderNodeSeparateXYZ'); L_(g_.outputs['Normal'],nn.inputs[0]); h_=M_('ADD',M_('MULTIPLY',sp.outputs[0],M_('ABSOLUTE',nn.outputs[1])),M_('MULTIPLY',sp.outputs[1],M_('ABSOLUTE',nn.outputs[0]))); fu,fv=M_('MULTIPLY',h_,14.0),M_('MULTIPLY',sp.outputs[2],9.0); cu,cv=M_('FRACT',fu),M_('FRACT',fv); win=M_('MULTIPLY',M_('MULTIPLY',M_('GREATER_THAN',cu,.28),M_('GREATER_THAN',cv,.38)),M_('LESS_THAN',M_('ABSOLUTE',nn.outputs[2]),.5))
    cb=N('ShaderNodeCombineXYZ'); L_(M_('FLOOR',fu),cb.inputs[0]); L_(M_('FLOOR',fv),cb.inputs[1]); L_(M_('MULTIPLY',oi.outputs['Random'],91.0),cb.inputs[2]); wn=N('ShaderNodeTexWhiteNoise'); L_(cb.outputs[0],wn.inputs[0]); lit=M_('GREATER_THAN',wn.outputs['Value'],.52); cr=N('ShaderNodeValToRGB'); L_(oi.outputs['Random'],cr.inputs[0]); cr.color_ramp.elements[0].color=(1,.62,.25,1); cr.color_ramp.elements[1].color=(.45,.75,1,1); q_=cr.color_ramp.elements.new(.62); q_.color=(1,.78,.5,1); L_(cr.outputs[0],P_(bm_).inputs['Emission Color']); L_(M_('MULTIPLY',M_('MULTIPLY',win,lit),M_('ADD',1.2,M_('MULTIPLY',wn.outputs['Value'],3.2))),P_(bm_).inputs['Emission Strength'])
    cty=obj('city',None); cty.location=(0,0,ZB); gr=mat('ground',(.012,.013,.016),.35,coat=.4); slab('gnd',15.0,6.5,.06,.75,gr,.01,cty,.03); BL=[]; r2=random.Random(11)
    for ix in range(26):
        for iy in range(11):
            if ix%4==3 or iy%4==3: continue
            x=-7.15+ix*.572; y=-2.86+iy*.572; dd=math.hypot((x-1.0)/6.4,(y-.5)/3.2); bh=.35+4.9*max(0,1-dd)**1.5*r2.uniform(.45,1.15)+r2.uniform(0,.8); w1,w2=r2.uniform(.36,.50),r2.uniform(.36,.50); V_=[];F_=[]
            for zz,k_ in ((0,1),(bh*.72,1),(bh*.72,.76),(bh,.76)): V_+=[(-w1/2*k_,-w2/2*k_,zz),(w1/2*k_,-w2/2*k_,zz),(w1/2*k_,w2/2*k_,zz),(-w1/2*k_,w2/2*k_,zz)]
            for k_ in range(3): F_+=[(4*k_+i,4*k_+(i+1)%4,4*k_+4+(i+1)%4,4*k_+4+i) for i in range(4)]
            F_.append((12,13,14,15)); me=bpy.data.meshes.new('b'); me.from_pydata(V_,[],F_); me.materials.append(bm_); o=obj('b',me,cty); o.location=(x,y,.06); BL.append((o,.12+dd*.75+r2.uniform(0,.25),bh))
            if bh>3.6: bpy.ops.mesh.primitive_uv_sphere_add(radius=.045,segments=10,ring_count=6); q=bpy.context.object; q.data.materials.append(mat('bc%d_%d'%(ix,iy),(.1,0,0),.4,0,(1,.05,.03),40)); q.parent=o; q.location=(0,0,bh+.05)
    XS=[-7.15+(i*4+3)*.572 for i in range(6)]; YS=[-2.86+(i*4+3)*.572 for i in range(2)]+[-3.1,3.1]; nT=620; tl=rg.integers(0,len(XS)+len(YS),nT); tp=rg.random(nT); ts=rg.uniform(.8,1.7,nT)*np.where(rg.random(nT)<.5,1,-1); tr_,te=dots('traffic',6)
    # ---- the mountains
    mt=obj('mts',None); mt.location=(0,0,ZB); GX,GY=230,104; xs=np.linspace(-7.5,7.5,GX); ys=np.linspace(-3.22,3.22,GY); X,Y=np.meshgrid(xs,ys)
    def rid(x,y,s): v=0;a_=1;f=s; o_=0
    Hm=np.zeros_like(X)
    for j in range(GY):
        for i in range(GX):
            p=V((X[j,i]*.42+3.1,Y[j,i]*.42+7.7,.5)); v=0;a_=.62;f=1.0
            for _ in range(6): v+=a_*(1-abs(NZ.noise(p*f)))**2.6; f*=2.07; a_*=.46
            Hm[j,i]=v
    Hm=(Hm-Hm.min())/(Hm.max()-Hm.min()); env=np.clip(1-np.abs(X)/8.6,0,1)**.5*(.30+.70*np.clip((Y+2.6)/4.0,0,1)); pk=np.exp(-((X-2.9)**2/3.0+(Y-1.7)**2/1.5))*2.6+np.exp(-((X+4.3)**2/2.2+(Y-1.9)**2/1.2))*1.9+np.exp(-((X+.4)**2/5+(Y-2.7)**2/.8))*1.5; Z=(Hm**1.5*2.3*env+pk*(.35+.9*Hm)); tx,ty=-1.5,-.55; d_=np.hypot(X-tx,(Y-ty)*1.1); fl_=np.clip((d_-.95)/.9,0,1); fl_=fl_*fl_*(3-2*fl_); TZ=1.55; Z=Z*fl_+TZ*(1-fl_); ed=np.minimum(7.5-np.abs(X),3.22-np.abs(Y)); Z=Z*np.clip(ed/.25,0,1)**.5
    me=bpy.data.meshes.new('mt'); me.from_pydata([(float(a_),float(b_),float(c_)) for a_,b_,c_ in zip(X.ravel(),Y.ravel(),Z.ravel())],[],[(j*GX+i,j*GX+i+1,(j+1)*GX+i+1,(j+1)*GX+i) for j in range(GY-1) for i in range(GX-1)]); me.polygons.foreach_set('use_smooth',[True]*len(me.polygons)); rk=mat('rock',(.05,.05,.055),.8); T=rk.node_tree; g2=T.nodes.new('ShaderNodeNewGeometry'); s3=T.nodes.new('ShaderNodeSeparateXYZ'); T.links.new(g2.outputs['Normal'],s3.inputs[0]); n4=T.nodes.new('ShaderNodeTexNoise'); n4.inputs['Scale'].default_value=2.4; n4.inputs['Detail'].default_value=10; tc=T.nodes.new('ShaderNodeTexCoord'); T.links.new(tc.outputs['Object'],n4.inputs[0]); ad=T.nodes.new('ShaderNodeMath'); ad.operation='MULTIPLY'; T.links.new(s3.outputs[2],ad.inputs[0]); T.links.new(n4.outputs[0],ad.inputs[1]); c2=T.nodes.new('ShaderNodeValToRGB'); T.links.new(ad.outputs[0],c2.inputs[0]); c2.color_ramp.elements[0].position=.24; c2.color_ramp.elements[0].color=(.030,.027,.026,1); c2.color_ramp.elements[1].position=.46; c2.color_ramp.elements[1].color=(.05,.085,.03,1); T.links.new(c2.outputs[0],P_(rk).inputs['Base Color']); bp=T.nodes.new('ShaderNodeBump'); bp.inputs['Strength'].default_value=.5; bp.inputs['Distance'].default_value=.1; T.links.new(n4.outputs[0],bp.inputs['Height']); T.links.new(bp.outputs[0],P_(rk).inputs['Normal']); me.materials.append(rk); obj('mt',me,mt)
    te_=obj('temple',None,mt); te_.location=(tx,ty,TZ); red=mat('red',(.20,.018,.012),.45); rf=mat('roof',(.020,.030,.034),.3,.2,coat=.4); gld=mat('gold',(.75,.42,.10),.25,1); wn_=mat('lamp',(.1,.05,.02),.4,0,(1,.45,.12),14); stn=mat('stone',(.16,.15,.14),.7)
    def bx(p_,s_,mm,par): bpy.ops.mesh.primitive_cube_add(size=1); q=bpy.context.object; q.scale=s_; q.location=p_; q.parent=par; q.data.materials.append(mm); return q
    bx((0,0,.05),(1.5,1.3,.12),stn,te_); bx((0,0,.14),(1.25,1.08,.10),stn,te_); z=.18; w=.86
    for tier in range(5):
        h=.36-.03*tier; bx((0,0,z+h/2),(w,w*.86,h),red,te_)
        for sx in(-1,1): [bx((sx*w*.5*f_,-w*.43-.012,z+h/2),(.05,.03,h),gld,te_) for f_ in(.98,.36)]
        bx((0,-w*.43-.008,z+h*.48),(w*.26,.02,h*.72),wn_,te_); [bx((sx*w*.335,-w*.43-.008,z+h*.55),(w*.16,.02,h*.45),wn_,te_) for sx in(-1,1)]; [bx((sx*(w*.5+.006),0,z+h*.55),(.02,w*.4,h*.45),wn_,te_) for sx in(-1,1)]
        n_=20; V_=[];F_=[]; R0,R1,rh=w*.92,w*.40,.26-.02*tier
        for lv in range(7):
            u=lv/6; r_=R0+(R1-R0)*u; zz=rh*(u**1.7)
            for i in range(n_*4): s_=i//n_; f_=(i%n_)/n_*2-1; a_,b_={0:(f_,-1),1:(1,f_),2:(-f_,1),3:(-1,-f_)}[s_]; V_.append((a_*r_,b_*r_*.88,zz+.16*(abs(f_)**5)*(1-u)**2))
        for lv in range(6): F_+=[(lv*n_*4+i,lv*n_*4+(i+1)%(n_*4),(lv+1)*n_*4+(i+1)%(n_*4),(lv+1)*n_*4+i) for i in range(n_*4)]
        me=bpy.data.meshes.new('rf'); me.from_pydata(V_,[],F_); me.materials.append(rf); me.polygons.foreach_set('use_smooth',[True]*len(me.polygons)); q=obj('rf',me,te_); q.location=(0,0,z+h-.01); so=q.modifiers.new('s','SOLIDIFY'); so.thickness=.03; z+=h+rh*.86; w*=.80
    bpy.ops.mesh.primitive_cone_add(vertices=16,radius1=.05,radius2=.005,depth=.7); q=bpy.context.object; q.parent=te_; q.location=(0,0,z+.3); q.data.materials.append(gld); tl_=light('tl','POINT',(1,.45,.14),260,.3,p=te_); tl_.location=(0,-1.1,.5)
    sun=mat('sun',(0,0,0),1,0,(1,.20,.05),5); bpy.ops.mesh.primitive_circle_add(vertices=128,radius=3.3,fill_type='NGON'); sd=bpy.context.object; sd.data.materials.append(sun); sd.rotation_euler=(rad(90),0,0); sd.parent=mt; sd.location=(-.6,3.6,3.7); sd.visible_shadow=False; sd.visible_diffuse=False
    sm=smokecards(34); em_,ee=dots('embers',8); nE=460; E0=rg.uniform([-8,-3.4,0],[8,3.4,7],(nE,3)); EV=np.stack([rg.normal(.5,.4,nE),rg.normal(0,.3,nE),rg.uniform(.3,1.3,nE)],1)
    # lanterns up the stair to the temple
    LN=[]; 
    for i in range(12):
        u=i/11; x=tx+.25+math.sin(u*5)*.5*(u)+u*.4; y=ty-.9-u*1.7; k_=np.argmin((X-x)**2+(Y-y)**2); zz=float(Z.ravel()[k_]); [LN.append((x+s_*.16,y,zz+.10)) for s_ in(-1,1)]
    LN=np.array(LN); TS=3.75
    def step(f,t):
        ci=t<TS+.22; a_=1-ease((t-TS+.22)/.4); b_=t-TS-.05; [setattr(o,'hide_render',not ci) for o in [cty]+list(cty.children_recursive)]; [setattr(o,'hide_render',ci) for o in [mt]+list(mt.children_recursive)]; tr_.hide_render=not ci; em_.hide_render=ci
        P_(m).inputs['Emission Color'].default_value=(.10,.35,1,1) if ci else (1,.28,.06,1); P_(m).inputs['Emission Strength'].default_value=2.2+16*math.exp(-t*3.2)+22*math.exp(-abs(t-TS-.2)*8)
        if ci:
            for o,d_,bh in BL: u=max(0,(t-d_)/.95); s_=0 if u<=0 else 1-math.exp(-u*5)*math.cos(u*7.5); o.scale=(1,1,max(.001,s_*a_))
            on=ease((t-1.0)/.8)*a_; pos=np.zeros((nT,3)); p_=(tp+ts*t*.085)%1
            for i,xx in enumerate(XS): k_=tl==i; pos[k_]=np.stack([np.full(k_.sum(),xx)+np.sign(ts[k_])*.07,-3.1+6.2*p_[k_],np.full(k_.sum(),ZB+.12)],1)
            for i,yy in enumerate(YS): k_=tl==len(XS)+i; pos[k_]=np.stack([-7.3+14.6*p_[k_],np.full(k_.sum(),yy)-np.sign(ts[k_])*.07,np.full(k_.sum(),ZB+.12)],1)
            quads(tr_,pos if on>.02 else pos*0-90,np.full(nT,.026),np.where((ts>0)[:,None],[[1,.86,.6]],[[1,.06,.03]])*on); smoke(sm,t+1,0,1,ZB,9,.05,1.5,5,3)
            key.data.energy=9000; key.data.color=(.45,.62,1); rm.data.color=(.35,.55,1); rm.data.energy=26000; s2.data.energy=9000
            c=V((kf(t,(0,-11.5),(3.9,1.5)),kf(t,(0,-8.6),(3.9,-14.8)),kf(t,(0,2.3),(3.9,5.4)))); l=V((kf(t,(0,.6),(3.9,.5)),.2,kf(t,(0,2.6),(3.9,2.7)))); ln=30
        else:
            u=max(0,b_/1.25); s_=max(.002,1-math.exp(-u*4.6)*math.cos(u*4)); mt.scale=(1,1,s_); sd.scale=(ease((b_-.35)/.9),)*3; P_(sun).inputs['Emission Strength'].default_value=5*ease((b_-.35)/.9); p=E0+EV*b_+np.sin(E0*3+t*1.4)*.12; p[:,2]=np.mod(p[:,2],7)+ZB; tw=(.4+.6*np.abs(np.sin(E0[:,:1]*9+t*3))); ld=ease((b_-.9)/.5)
            quads(em_,np.concatenate([p,(LN*np.array([1,1,s_])+np.array([0,0,ZB])) if ld>.02 else LN*0-90]),np.concatenate([np.full(nE,.017),np.full(len(LN),.040)]),np.concatenate([np.tile([[1,.42,.12]],(nE,1))*tw,np.tile([[1,.5,.16]],(len(LN),1))*1.6*ld])); smoke(sm,t*.5+1,0,1.2,ZB+.35,9.5,.34*ease((b_-.5)/1.0),1.6,5,3.0)
            key.data.color=(1,.62,.40); key.data.energy=5200; rm.data.color=(1,.35,.14); rm.data.energy=52000; s2.data.energy=12000
            c=V((kf(b_,(0,3.6),(4.3,-3.4)),kf(b_,(0,-9.8),(4.3,-13.6)),kf(b_,(0,2.2),(4.3,3.6)))); l=V((kf(b_,(0,-1.0),(4.3,-.5)),0,kf(b_,(0,2.9),(4.3,3.2)))); ln=30
        look(c+handshake(t,.05+.5*math.exp(-max(0,t-TS-.2)*6)*(t>TS+.2),1.6),l,ln,(c-V((l[0],-.6,2.5))).length,8)
if PART=='X14':       # the app itself: its name, the game's own start screen, a tap, the count, the drive (the screens were made by the game's own code, in the simulator)
    e,m,t0=phone(); stand(e,(0,0,4.02),0,-3); UI={k:A+'/ui/%s.jpg'%k for k in('splash','title','count','hud')}
    def show(pth):
        im=bpy.data.images.load(pth,check_existing=True); old=t0.image; t0.image=im
        if old!=im and old.users==0: bpy.data.images.remove(old)
    light('key','AREA',(.75,.85,1),9000,34,(-30,-30,34),(0,0,4),10); light('rim','AREA',(.35,.6,1),24000,46,(26,32,22),(0,0,4),12); light('rim2','AREA',(1,.62,.35),3200,30,(-36,26,12),(0,0,4),6); gl=light('gl','AREA',(.55,.8,1),0,15,(0,-.7,4),(0,-20,3),6.5); gl.visible_camera=False
    rm_=mat('tap',(0,0,0),.3,0,(1,1,1),0); bpy.ops.mesh.primitive_torus_add(major_radius=1,minor_radius=.07,major_segments=64,minor_segments=8); ring=bpy.context.object; ring.data.materials.append(rm_); ring.parent=e; ring.location=(-4.79,-.62,.46)
    bpy.ops.mesh.primitive_cylinder_add(vertices=48,radius=1,depth=.004); dot=bpy.context.object; dot.data.materials.append(rm_); dot.parent=e; dot.location=(-4.79,-.62,.455)
    do,de=dots('dots',6); n=900; a0=rg.uniform(0,6.283,n); r0=rg.uniform(14,60,n); FAR=np.stack([np.cos(a0)*r0,np.abs(np.sin(a0))*r0*.8+6,rg.uniform(0,30,n)],1); TG=np.stack([rg.uniform(-7.5,7.5,n),np.full(n,.5),4.02+rg.uniform(-3.3,3.3,n)],1); dl=rg.uniform(0,.9,n); CUT=(1.5,3.3,4.4); TAP=2.7
    def step(f,t):
        if t<CUT[0]: show(UI['splash'])
        elif t<CUT[1]: show(UI['title'])
        elif t<CUT[2]: show(UI['count'])
        else: setimg(t0,(t-CUT[2])*30+30)
        dip=min(1,min(abs(t-c_) for c_ in CUT)/.09); P_(m).inputs['Emission Strength'].default_value=1.4*dip*ease(t/.45)
        u=(t-TAP)/.55; on=0<u<1; ring.scale=((.25+1.9*u) if on else .001,)*3; dot.scale=((.42*(1-u)) if on else .001,)*3; P_(rm_).inputs['Emission Strength'].default_value=9*(1-u)**1.5 if on else 0
        gl.data.energy=sum(4200*math.exp(-(t-c_)*5) for c_ in CUT if t>=c_)+900*ease(t/.5)
        uu=np.clip((t-CUT[2]+.9-dl)/1.0,0,1); k=(uu*uu*(3-2*uu))[:,None]; p=FAR*(1-k)+TG*k; vis=(uu>0)&(uu<1); quads(do,np.where(vis[:,None],p,-90.),np.full(n,.05),np.tile([[.38,.75,1.1]],(n,1)))
        c=V((kf(t,(0,-8.5),(3.3,-2.8),(7.5,9.0)),kf(t,(0,-24.5),(3.3,-26),(7.5,-29)),kf(t,(0,5.6),(7.5,4.9)))); look(c+handshake(t,.08,1.3),(kf(t,(0,-1.2),(3.3,-.4),(7.5,0)),0,3.55),kf(t,(0,44),(7.5,40)),(c-V((0,0,4))).length,5.6)
def only(lt,objs):          # this light falls on these things and on nothing else
    try: c_=bpy.data.collections.new('ll'); [c_.objects.link(o) for o in objs]; lt.light_linking.receiver_collection=c_
    except Exception as e_: print('NO LIGHT LINKING',e_,flush=True)
def bright(m,k):       # a lit word is not there at all before its light comes on
    P_(m).inputs['Emission Strength'].default_value=max(0,k)
    for o in C.objects:
        if o.type=='FONT' and o.data.materials and o.data.materials[0]==m: o.hide_render=k<=.004
def wall(x,y,z,w_,yaw,k):       # a huge screen that plays the game, standing behind everything
    m=mat('wall',(.002,)*3,.3,0,(1,1,1),k); T=m.node_tree; ti_=T.nodes.new('ShaderNodeTexImage'); ti_.image=bpy.data.images.load(SC[0],check_existing=True); T.links.new(ti_.outputs[0],P_(m).inputs['Emission Color']); o=scrmesh('wall',w_,w_*.45,.8,m,None,0); o.rotation_euler=(rad(90),0,rad(yaw)); o.location=(x,y,z); return ti_
def screens(t,img):
    for q in t: setimg(q,img)
if PART=='Y0':        # along the metal of the phone, over its edge, and there is the game
    e,m,t0=phone(); stand(e,(0,0,4.6),0,-4); light('key','AREA',(.8,.88,1),6500,26,(-24,-26,26),(0,0,5),7); light('rim','AREA',(1,.72,.48),9000,30,(30,22,16),(0,0,5),5); light('rim2','AREA',(.4,.6,1),11000,34,(-30,24,20),(0,0,5),7); st=light('st','AREA',(1,1,1),5200,1.6,(-20,-3,16),(0,0,8),1.2,None); gl=light('gl','AREA',(.6,.8,1),900,15,(0,-.8,4.6),(0,-20,3),6.5); gl.visible_camera=False
    def step(f,t):
        setimg(t0,f+40); P_(m).inputs['Emission Strength'].default_value=1.35*ease(t/.3); st.location.x=-22+44*ease(t/3.2); st.rotation_euler=(V(st.location)-V((st.location.x*.45,0,8))).to_track_quat('Z','Y').to_euler()
        c=V((kf(t,(0,-11.6),(2.1,2.5),(5.2,4.6)),kf(t,(0,-4.2),(2.1,-8.5),(5.2,-24)),kf(t,(0,9.8),(2.1,10.6),(5.2,5.6)))); l=V((kf(t,(0,-4.5),(2.1,.6),(5.2,0)),0,kf(t,(0,7.9),(2.1,6.6),(5.2,4.5)))); look(c+handshake(t,.05,1.2),l,kf(t,(0,46),(5.2,42)),(c-l).length,kf(t,(0,3.2),(5.2,6)))
if PART=='Y1':        # one travelling shot past three results: the frames, the share of the chip, the heat
    import json; D=json.load(open(A+'/data.json'))['on']
    e,m,t0=phone(); stand(e,(0,0,4.6),10,-3); XB,XC=78.,128.
    glowscreen(t0,m,0); bg=mat('bg',(0,0,0),1,0,(.08,.24,.70),1); T=bg.node_tree; tc=T.nodes.new('ShaderNodeTexCoord'); sx_=T.nodes.new('ShaderNodeSeparateXYZ'); T.links.new(tc.outputs['UV'],sx_.inputs[0]); mr=T.nodes.new('ShaderNodeMapRange'); mr.inputs[1].default_value=0; mr.inputs[2].default_value=.8; mr.inputs[3].default_value=1; mr.inputs[4].default_value=0; pw=T.nodes.new('ShaderNodeMath'); pw.operation='POWER'; pw.inputs[1].default_value=2.4; bk_=T.nodes.new('ShaderNodeMath'); bk_.operation='MULTIPLY'; bk_.inputs[1].default_value=.55
    T.links.new(sx_.outputs['Y'],mr.inputs[0]); T.links.new(mr.outputs[0],pw.inputs[0]); T.links.new(pw.outputs[0],bk_.inputs[0]); T.links.new(bk_.outputs[0],P_(bg).inputs['Emission Strength']); bpy.ops.mesh.primitive_plane_add(size=1,location=(60,430,58)); so_=bpy.context.object; so_.scale=(2400,120,1); so_.rotation_euler=(rad(90),0,0); so_.data.materials.append(bg)
    light('key','AREA',(.75,.84,1),8000,34,(-14,-36,32),(0,0,5),10); light('rim','AREA',BLUE,16000,30,(-24,22,18),(0,0,5),8); gl=light('gl','AREA',(.6,.8,1),700,15,(0,-.8,4.6),(0,-20,3),6.5); gl.visible_camera=False; gl.visible_glossy=False
    # the line: 20 measured minutes laid out from the phone's edge to the right; height is frames a second
    X0,X1_=9.,62.; Z=lambda v:1.2+(v-60)*.17; T0,T1_=D[0][0],D[-1][0]; P=[(X0+(q[0]-T0)/(T1_-T0)*(X1_-X0),4.0,Z(q[1])) for q in D]
    def tube(nm,r,k):
        c_=bpy.data.curves.new(nm,'CURVE'); c_.dimensions='3D'; sp=c_.splines.new('POLY'); sp.points.add(len(P)-1); [setattr(q,'co',(*p,1)) for q,p in zip(sp.points,P)]; c_.bevel_depth=r; c_.bevel_resolution=5; c_.bevel_factor_mapping_end='SPLINE'; c_.materials.append(emi(nm,(.16,.52,1.0),k)); return obj(nm,c_),c_
    _,cv=tube('line',.15,9.0); gm=emi('grid',(.35,.5,.8),.30)
    for v in(60,90,120): bpy.ops.mesh.primitive_cube_add(size=1,location=((X0+X1_)/2,5.4,Z(v))); q=bpy.context.object; q.scale=(X1_-X0,.03,.05); q.data.materials.append(gm); a_=text3(str(v),1.1,.03,emi('gt%d'%v,(.7,.82,1),.75),0,fn='InterDisplay-SemiBold.otf'); a_.location=(X0+1.6,5.3,Z(v)+.25)
    head=light('head','POINT',(.3,.6,1),0,.5,(0,2.4,10)); sparks,se=dots('sp',7.0); NS=240; so=rg.normal(0,1,(NS,3))*[.4,.35,.5]; sl=rg.uniform(0,1,NS)
    n1=emi('n1',(.72,.87,1),0); a_=text3('120',9.0,.9,n1,.05,fn='InterDisplay-Bold.otf'); a_.location=(43,-1.5,2.3); n1b=emi('n1b',(.75,.85,1),0); b_=text3('frames per second  ·  119.6 measured average',1.12,.03,n1b,0,fn='InterDisplay-SemiBold.otf'); b_.location=(43,-1.8,.55)
    # the bar: a tall column of glass; the light stops below a quarter
    HH=30.; g_=mat('tube',(.6,.7,.8),.03,0,alpha=.12,coat=1); bpy.ops.mesh.primitive_cylinder_add(vertices=128,radius=3.0,depth=HH,location=(XB,4,HH/2)); q=bpy.context.object; q.data.materials.append(g_); [setattr(f_,'use_smooth',True) for f_ in q.data.polygons]
    me_=mat('steel',(.5,.52,.56),.16,1)
    for z_ in(.12,HH): bpy.ops.mesh.primitive_torus_add(major_radius=3.12,minor_radius=.16,major_segments=128,location=(XB,4,z_)); bpy.context.object.data.materials.append(me_)
    fm=emi('fill',(.10,.42,1.0),0); bpy.ops.mesh.primitive_cylinder_add(vertices=128,radius=2.6,depth=1,location=(XB,4,.5)); fil=bpy.context.object; fil.data.materials.append(fm); [setattr(f_,'use_smooth',True) for f_ in fil.data.polygons]; bpy.ops.mesh.primitive_torus_add(major_radius=2.62,minor_radius=.10,major_segments=128,location=(XB,4,.5)); top=bpy.context.object; tpm=emi('top',(.6,.88,1),0); top.data.materials.append(tpm)
    qm=emi('qm',(.8,.88,1),0)
    for k_ in range(1,20):
        big=k_%5==0; bpy.ops.mesh.primitive_cube_add(size=1,location=(XB-3.3-(.75 if big else .4),1.5,HH*k_/20)); q=bpy.context.object; q.scale=(1.5 if big else .8,.05,.07); q.data.materials.append(qm)
        if big: a_=text3('%d %%'%(k_*5),1.0,.03,qm,0,al='RIGHT',fn='InterDisplay-SemiBold.otf'); a_.location=(XB-5.2,1.5,HH*k_/20-.35)
    n2=emi('n2',(.72,.87,1),0); a_=text3('21–23 %',4.3,.45,n2,.03,al='LEFT',fn='InterDisplay-Bold.otf'); a_.location=(XB+5.0,1,5.4); n2b=emi('n2b',(.75,.85,1),0); b_=text3("of the phone's graphics power",1.12,.03,n2b,0,al='LEFT',fn='InterDisplay-SemiBold.otf'); b_.location=(XB+5.2,1,3.4); bl=light('bl','POINT',(.2,.5,1),0,2,(XB,-1.5,4))
    # the heat: the same phone from behind, its chip goes from warm to calm
    e2,m2,t2=phone(True); stand(e2,(XC,0,5.0),180+12,0); glowscreen(t2,m2,1.0); hm=emi('chip',(1,.3,.05),0); ch=slab('chip',1.9,1.9,.16,.2,hm,.03,e2,-.12); ch.location.x=1.2; hl=light('hl','POINT',(1,.35,.08),0,.7,(XC-1.2,-1.6,5.0)); hb=light('hb','AREA',(1,.4,.1),0,20,(XC,14,14),(XC,0,5),12); light('hk','AREA',(.8,.88,1),5200,30,(XC-20,-30,28),(XC,0,5),8); sm=smokecards(18)
    n3=emi('n3',(.72,.87,1),0); a_=text3('Cooled down',2.6,.3,n3,.02,al='LEFT',fn='InterDisplay-Bold.otf'); a_.location=(XC+10.6,-1,5.2); n3b=emi('n3b',(.75,.85,1),0); b_=text3('while it was running',1.12,.03,n3b,0,al='LEFT',fn='InterDisplay-SemiBold.otf'); b_.location=(XC+10.8,-1,3.5)
    LA,LB,LC=2.8,6.6,10.4         # the three moments (seconds)
    def step(f,t):
        P_(m).inputs['Emission Strength'].default_value=1.1*ease(t/.4)
        u=ease((t-LA+.4)/2.7); cv.bevel_factor_end=max(.0001,u); i=u*(len(P)-1); j=int(min(i,len(P)-2)); h=V(P[j]).lerp(V(P[j+1]),i-j); on=(0<u<1); head.location=h+V((0,-1.8,.3)); head.data.energy=2600 if on else 0
        ag=(t*1.7+sl)%1; back=(ag*9)[:,None]*np.array([[-1,0,0]]); pp=np.array(h)[None]+back+so*(.3+ag[:,None]*1.8); pp[:,2]=np.maximum(pp[:,2],.1); quads(sparks,np.where(on and u>.03,pp,-90.),.05*(1-ag)+.012,np.tile([[.35,.72,1.1]],(NS,1)))
        bright(n1,1.15*ease((t-LA-1.0)/.35)*(1+.8*math.exp(-max(0,t-LA-1.0)*4))); bright(n1b,1.0*ease((t-LA-1.5)/.5))
        a2=ease((t-LB)/1.5); hh=max(.02,HH*.22*a2*(1+.02*math.sin(t*7)*(a2>.98))); fil.scale=(1,1,hh); fil.location.z=hh/2+.05; top.location.z=hh+.05; P_(fm).inputs['Emission Strength'].default_value=1.5*ease((t-LB)/.3); P_(tpm).inputs['Emission Strength'].default_value=9*ease((t-LB)/.3); P_(qm).inputs['Emission Strength'].default_value=.85*ease((t-LB+.9)/.6); bl.data.energy=9000*a2; bl.location.z=hh*.6+1
        bright(n2,1.15*ease((t-LB-1.2)/.35)*(1+.8*math.exp(-max(0,t-LB-1.2)*4))); bright(n2b,1.0*ease((t-LB-1.6)/.5))
        w_=1-ease((t-LC-.3)/2.0); col=lerp3((.10,.42,1.0),(1,.26,.04),w_); P_(hm).inputs['Emission Color'].default_value=(*col,1); P_(hm).inputs['Emission Strength'].default_value=4+16*w_; hl.data.color=hb.data.color=col; hl.data.energy=1500+5200*w_; hb.data.energy=9000+15000*w_; smoke(sm,t+3,XC-1,-.6,6.5,4,.15*w_,9,2.4,3.4)
        bright(n3,1.15*ease((t-LC-1.1)/.35)*(1+.8*math.exp(-max(0,t-LC-1.1)*4))); bright(n3b,1.0*ease((t-LC-1.5)/.5))
        cx=kf(t,(0,-8),(LA-.4,4),(LA+2.3,42),(LB-.7,46),(LB+.7,XB+3),(LC-.9,XB+7),(LC+.5,XC+3),(14.0,XC+8)); cy_=kf(t,(0,-21),(LA-.4,-28),(LA+2.3,-37),(LB-.7,-36),(LB+.7,-45),(LC-.9,-41),(LC+.5,-36),(14.0,-33)); cz=kf(t,(0,2.2),(LA-.4,5),(LA+2.3,6.5),(LB-.7,6),(LB+.7,9),(LC-.9,14),(LC+.5,7),(14.0,6))
        l=V((kf(t,(0,1),(LA-.4,8),(LA+2.3,42),(LB-.7,48),(LB+.7,XB+4),(LC-.9,XB+5),(LC+.5,XC+5.5),(14.0,XC+7)),0,kf(t,(0,4.8),(LA-.4,5.4),(LA+2.3,6.0),(LB-.7,6),(LB+.7,10.5),(LC-.9,12),(LC+.5,5.6),(14.0,5.2)))); c=V((cx,cy_,cz)); look(c+handshake(t,.12,1.5),l,34,(c-l).length,3.2)
if PART=='Y2':        # the phone is buried under its games; they leave for a locked place of your own; a thin stream comes back, and the game runs
    e,m,t0=phone(); FLAT=Q((0,0,1),rad(-14)); UP=Q((1,0,0),rad(87)); e.rotation_mode='QUATERNION'; SP=V((0,34,25)); NX,NY,NZ_=14,7,7; CE=1.06
    light('key','AREA',(.75,.85,1),12000,40,(-30,-34,40),(0,0,6),10); light('rim','AREA',(1,.6,.32),16000,36,(36,26,22),(0,0,6),8); rb=light('rb','AREA',BLUE,14000,40,(-34,30,24),(0,0,6),10); vl=light('vl','POINT',(.3,.6,1),0,5,tuple(SP)); gl=light('gl','AREA',(.6,.8,1),0,15,(0,-.8,5.0),(0,-20,4),6.5); gl.visible_camera=False; gl.visible_glossy=False
    # one block: dark glass with a lit panel in each side; its colour comes from the object
    bm=mat('block',(.012,.016,.026),.12,.2,coat=1); pm=bpy.data.materials.new('panel'); pm.use_nodes=True; T=pm.node_tree; em_=T.nodes.new('ShaderNodeEmission'); oi=T.nodes.new('ShaderNodeObjectInfo'); T.links.new(oi.outputs['Color'],em_.inputs[0]); T.links.new(oi.outputs['Alpha'],em_.inputs[1]); T.links.new(em_.outputs[0],T.nodes['Material Output'].inputs[0])
    import bmesh; b=bmesh.new(); bmesh.ops.create_cube(b,size=1.0); bmesh.ops.bevel(b,geom=b.edges[:],offset=.07,segments=2,affect='EDGES'); 
    for ax in range(3):
        for sg in(-1,1):
            i,j=[k for k in range(3) if k!=ax]
            for (a0,b0,a1,b1) in((-.30,-.30,.30,-.24),(-.30,.24,.30,.30),(-.30,-.24,-.24,.24),(.24,-.24,.30,.24),(-.13,-.13,.13,.13)):
                vs=[]
                for x_,y_ in((a0,b0),(a1,b0),(a1,b1),(a0,b1)): v_=[0,0,0]; v_[ax]=sg*.506; v_[i]=x_; v_[j]=y_; vs.append(b.verts.new(v_))
                b.faces.new(vs).material_index=1
    bme=bpy.data.meshes.new('block'); b.to_mesh(bme); bme.materials.append(bm); bme.materials.append(pm)
    HOME=np.array([((i-(NX-1)/2)*CE,(j-(NY-1)/2)*CE,1.15+k*CE) for k in range(NZ_) for j in range(NY) for i in range(NX)]); N=len(HOME); ca,sa=math.cos(rad(-14)),math.sin(rad(-14)); HOME[:,:2]=HOME[:,:2]@np.array([[ca,sa],[-sa,ca]])
    g=np.stack(np.meshgrid(*[np.arange(-9,10)]*3,indexing='ij'),-1).reshape(-1,3)*1.3; o_=np.argsort((g**2).sum(1)+rg.uniform(0,.01,len(g)))[:N]; SLOT=g[o_]; order=np.argsort(-HOME[:,2]*2.2+rg.uniform(0,5,N)); dl=np.empty(N); dl[order]=np.linspace(0,1,N); SLOT=SLOT[np.argsort((SLOT**2).sum(1))]; tg=np.empty((N,3)); tg[order]=SLOT          # first to leave = middle of the ball
    PAL=[(.12,.45,1),(.25,.7,1),(.7,.88,1),(1,.55,.22),(.2,.55,1)]; cols=[PAL[k] for k in rg.choice(5,N,p=[.36,.24,.14,.12,.14])]; B=[]; ax_=[V(rg.normal(0,1,3)).normalized() for _ in range(N)]
    for i in range(N): o=obj('b',bme); o.scale=(1.0,)*3; o.color=(*cols[i],1.6); o.rotation_mode='QUATERNION'; B.append(o)
    SW=rg.normal(0,1,(N,3))*[7,4,4]; ph=rg.uniform(0,6.28,N)
    NF_=54; FL=[]
    for i in range(NF_): o=obj('fl',bme); o.color=(.3,.72,1,4.5); o.rotation_mode='QUATERNION'; FL.append(o)
    # the lock: three rings of dark metal with a line of light, that turn into one
    rm=mat('ring',(.16,.17,.19),.18,1); rl=emi('rl',(.25,.62,1),0); RG=[]
    for r_,a0 in((13.6,(75,20,0)),(14.8,(-60,48,0)),(16.0,(30,-78,0))):
        h_=obj('rg',None); bpy.ops.mesh.primitive_torus_add(major_radius=r_,minor_radius=.62,major_segments=200,minor_segments=24); q=bpy.context.object; q.data.materials.append(rm); q.parent=h_; [setattr(f_,'use_smooth',True) for f_ in q.data.polygons]
        bpy.ops.mesh.primitive_torus_add(major_radius=r_-.40,minor_radius=.09,major_segments=200,minor_segments=8); q=bpy.context.object; q.data.materials.append(rl); q.parent=h_; h_.location=SP; RG.append((h_,a0))
    lm=emi('lm',(.75,.88,1),0); a_=text3('Your private cloud space',3.0,.2,lm,.02,fn='InterDisplay-Bold.otf'); a_.location=(0,17,4.6); a_.data.space_character=1.04
    # the phone's storage, a strip of light on the floor before it
    trk=mat('trk',(.05,.055,.06),.2,.6); q=slab('trk',16.6,.9,.14,.45,trk,.03,None,.08); q.location.y=-8.5; q.location.x=0; sf=emi('sf',(1,.25,.05),2.6); bpy.ops.mesh.primitive_cube_add(size=1,location=(0,-8.5,.2)); sb=bpy.context.object; sb.data.materials.append(sf); st=emi('st',(.75,.85,1),.9); a_=text3('iPhone storage',.95,.02,st,0,al='LEFT',fn='InterDisplay-SemiBold.otf'); a_.location=(-8.2,-7.7,.75)
    L0,LK,ST,EN=2.3,9.4,11.0,15.2       # they leave; the lock shuts; the stream begins; into the screen
    glowscreen(t0,m,0)
    def step(f,t):
        rot=.22*t; cr,sr=math.cos(rot),math.sin(rot); R3=np.array([[cr,sr,0],[-sr,cr,0],[0,0,1]]); S_=tg@R3+np.array(SP); u=np.clip((t-L0-dl*4.3)/2.3,0,1); us=u*u*(3-2*u); k=us[:,None]
        mid=HOME*.35+S_*.65+np.array([0,-14,10])+SW; p=(1-k)**2*HOME+2*k*(1-k)*mid+k**2*S_; p[:,0]+=np.sin(us*6.28+ph)*2.2*np.sin(math.pi*us); shake=.03*np.clip(t-L0+1.4,0,1)*(u<=0)
        qz=Q((0,0,1),rad(-14)); qr=Q((0,0,1),rot)
        for i,o in enumerate(B):
            o.location=(p[i,0]+math.sin(t*31+ph[i])*shake[i],p[i,1],p[i,2]+abs(math.sin(t*27+ph[i]*2))*shake[i]); w_=float(us[i]); o.rotation_quaternion=qz.slerp(qr,w_)@Q(ax_[i],math.sin(math.pi*w_)*2.6); fl_=1+2.2*math.sin(math.pi*w_)+1.6*math.exp(-abs(t-LK-.15)*5)*(w_>=1); o.color=(*cols[i],1.5*fl_)
        r2=ease((t-10.2)/1.5); e.rotation_quaternion=FLAT.slerp(UP,r2); e.location=(0,0,.5+4.3*r2)
        P_(m).inputs['Emission Strength'].default_value=1.7*ease((t-ST-.5)/.6)+5.5*ease((t-16.4)/2.0); gl.data.energy=900*ease((t-ST-.5)/.6)
        full=1-np.mean(u>0); L_=16.0*(.06+.94*full); sb.scale=(L_,.6,.12); sb.location.x=-8+L_/2; P_(sf).inputs['Emission Color'].default_value=(*lerp3((.10,.45,1),(1,.22,.04),ease(full*1.4)),1)
        sc_=ease((t-7.2)/1.3); lk=ease((t-7.6)/(LK-7.6))
        for h_,a0 in RG: h_.scale=((.001+sc_*(1.7-.7*lk)),)*3; g2=1-lk; h_.rotation_euler=(rad(a0[0]*g2*2.4+84+4*math.sin(t)),rad(a0[1]*g2*2.4+5*math.sin(t*.7)),0)
        P_(rl).inputs['Emission Strength'].default_value=2.2*sc_+16*math.exp(-max(0,t-LK)*3.2)*(t>=LK); vl.data.energy=60000*ease((t-4)/4)+260000*math.exp(-max(0,t-LK)*4)*(t>=LK); bright(lm,1.15*ease((t-LK-.1)/.5)*(1-ease((t-ST-.2)/.5)))
        for i,o in enumerate(FL):
            v=((t-ST)/2.6-i/NF_); 
            if t<ST or v<0: o.location=(0,0,-60); continue
            v%=1; a_=V(SP)+V((math.sin(i*2.4)*3,-11,-9)); b_=V((math.sin(i*1.7)*9,2,30)) ; c_=V((math.sin(i*3.1)*3.4,-.4,8.6)); q_=(1-v)**2*a_+2*v*(1-v)*b_+v*v*c_; o.location=q_; o.scale=(.95*(1-v)**.6+.16,)*3; o.rotation_quaternion=Q(ax_[i],t*3+i)
        c=V((kf(t,(0,-13),(L0,-9),(6.2,8),(LK,5),(ST+1.2,5),(EN,1.0),(18.4,0)),kf(t,(0,-25),(L0,-31),(6.2,-40),(LK,-22),(ST+1.2,-46),(EN,-40),(18.4,-13.9)),kf(t,(0,8.5),(L0,9.5),(6.2,13),(LK,17),(ST+1.2,11),(EN,6.2),(18.4,4.8)))); l=V((0,kf(t,(0,0),(L0,0),(6.2,14),(LK,20),(ST+1.2,12),(EN,0)),kf(t,(0,4.6),(L0,5.4),(6.2,17),(LK,22),(ST+1.2,16),(EN,4.8)))); look(c+handshake(t,.14 if t<EN else .14*(1-ease((t-EN)/2.5)),1.4),l,kf(t,(0,36),(6.2,30),(ST+1.2,30),(EN,36),(18.4,40)),(c-l).length,kf(t,(0,3.2),(6.2,4),(18.4,8)))
def box(n,sx,sy,sz,loc,m,bev=.5):
    bpy.ops.mesh.primitive_cube_add(size=1,location=loc); q=bpy.context.object; q.name=n; q.scale=(sx,sy,sz); bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
    if bev: b=q.modifiers.new('b','BEVEL'); b.width=bev; b.segments=3
    q.data.materials.append(m); return q
if PART=='Y3':        # what it costs: big machines pour a game into the phone; then its chip burns, its battery empties, its frames fall
    e,m,t0=phone(True); stand(e,(0,0,5.0),180+10,0); P_(m).inputs['Emission Strength'].default_value=.5
    hm=emi('chip',(.10,.42,1.0),3); ch=slab('chip',1.9,1.9,.16,.2,hm,.03,e,-.12); ch.location.x=1.2
    hl=light('hl','POINT',(.2,.5,1),800,.7,(-1.2,-1.6,5.0)); hb=light('hb','AREA',(1,.3,.06),0,24,(0,16,16),(0,0,5),14)
    key=light('key','AREA',(.75,.85,1),7000,30,(-22,-34,30),(0,0,5),9); rim=light('rim','AREA',BLUE,12000,34,(-30,30,20),(0,0,5),8); red=light('red','AREA',(1,.10,.04),0,40,(30,-30,44),(24,0,5),16); bk=light('bk','AREA',(.5,.65,1),90000,60,(-10,10,90),(-10,60,10),30)
    sm=smokecards(22); dk=mat('machine',(.05,.055,.065),.28,.9,coat=.5); stp=emi('strip',(.55,.8,1),0); mk=light('mk','AREA',(.5,.7,1),0,120,(-20,120,120),(-10,60,10),60); ml=light('ml','AREA',(.35,.55,1),0,80,(-140,40,50),(-20,60,20),50)
    for n_,sx,sy,sz,x,y in(('console',34,24,6,-30,46),('tower',18,40,44,24,58),('rack',22,26,70,-70,72),('tower2',16,36,40,62,80)): box(n_,sx,sy,sz,(x,y,sz/2+.05),dk,.8); box(n_+'s',sx*.7,.3,.8,(x,y-sy/2-.05,sz*.72),stp,.05); box(n_+'t',sx*.3,.3,.5,(x-sx*.2,y-sy/2-.05,sz*.42),stp,.05)
    do,de=dots('stream',9.0); NS=520; fa=rg.uniform(0,1,NS); fb=rg.normal(0,1,(NS,2)); p0=np.array([-30.,34,6]); p1=np.array([0.,1.2,9.6]); md=np.array([-16.,16,26])
    bs=mat('bshell',(.3,.31,.33),.25,1); sh=slab('bat',15,7,1.0,1.2,bs,.12,None,0,((13.6,5.6,.7),)); sh.rotation_euler=(rad(90),0,0); sh.location=(26,0,6); box('nub',.9,1.0,2.6,(26+7.9,0,6),bs,.2); CL=[]
    for i in range(5): cm=emi('cell%d'%i,(.2,1,.4),0); q=box('cell%d'%i,2.3,.5,4.6,(26-5.2+i*2.6,0,6),cm,.15); CL.append((q,cm))
    bl=light('bl','POINT',(.2,1,.4),0,1.5,(26,-4,6))
    X0,X1_=46.,86.; Z=lambda v:1.6+(v-15)*.21; vals=[60]*9+[58,60,51,55,44,49,47,38,42,33,36,29,31,26,27,24]; PL=[(X0+(X1_-X0)*i/(len(vals)-1),3.0,Z(v)) for i,v in enumerate(vals)]
    lc_=bpy.data.curves.new('ln','CURVE'); lc_.dimensions='3D'; sp=lc_.splines.new('POLY'); sp.points.add(len(PL)-1); [setattr(q,'co',(*p_,1)) for q,p_ in zip(sp.points,PL)]; lc_.bevel_depth=.18; lc_.bevel_resolution=5; lc_.bevel_factor_mapping_end='SPLINE'; lnm=emi('ln',(.6,.8,1),8); lc_.materials.append(lnm); obj('ln',lc_)
    gm=emi('grid',(.4,.5,.7),0)
    for v in(60,30): box('g%d'%v,X1_-X0+4,.04,.06,((X0+X1_)/2,4.2,Z(v)),gm,0); a_=text3(str(v),1.4,.03,gm,0,al='RIGHT',fn='InterDisplay-SemiBold.otf'); a_.location=(X0-2.2,4.2,Z(v)-.5)
    a_=text3('frames per second',1.3,.03,gm,0,al='LEFT',fn='InterDisplay-SemiBold.otf'); a_.location=(X0-1,4.2,Z(60)+1.6); hd=light('hd','POINT',(1,.2,.08),0,.6,(X0,0,8))
    SL,BA,PE=T3      # the heat begins; the battery; the frames (seconds, from the voice)
    def step(f,t):
        on=ease((t-.3)/1.0)*(1-ease((t-SL+2.1)/1.2)); P_(stp).inputs['Emission Strength'].default_value=14*on+.6; mk.data.energy=2.2e6*on; ml.data.energy=9e5*on
        u=(fa+t*.45)%1; P3=p0*((1-u)**2)[:,None]+md*(2*u*(1-u))[:,None]+p1*(u*u)[:,None]; w_=(.3+np.sin(u*math.pi))*.9; P3[:,0]+=fb[:,0]*w_; P3[:,2]+=fb[:,1]*w_; vis=(u<on*1.3)&(on>.02); quads(do,np.where(vis[:,None],P3,-90.),np.full(NS,.2),np.tile([[.3,.65,1.1]],(NS,1))*(.4+fa[:,None]*1.4))
        dark=1-.85*ease((t-SL+2.5)/1.6); h=ease((t-SL)/.25); w2=h*(1-.5*ease((t-BA)/2.5))      # how hot
        col=lerp3((.10,.42,1.0),(1,.24,.03),h); P_(hm).inputs['Emission Color'].default_value=(*col,1); P_(hm).inputs['Emission Strength'].default_value=3*dark*(1-h)+(10+22*w2)*h
        hl.data.color=col; hl.data.energy=800*dark*(1-h)+9000*w2; hb.data.energy=30000*w2; red.data.energy=26000*h*(1+.12*math.sin(t*17)); key.data.energy=7000*dark*(1-.75*h); rim.data.energy=12000*dark*(1-.6*h); bk.data.energy=90000*dark*(1-h)
        smoke(sm,t,-1,-.6,6.5,4.5,.22*h*ease((t-SL-.2)/.8),10,2.3,3.8)
        lv=5*(1-ease((t-BA)/1.4))*.96+.04      # the battery's charge, in cells
        for i,(q,cm) in enumerate(CL):
            k=min(1,max(0,lv-i)); low=lv<1.3; cc=(1,.12,.05) if low else lerp3((1,.5,.08),(.2,1,.4),min(1,lv/4)); P_(cm).inputs['Emission Color'].default_value=(*cc,1); P_(cm).inputs['Emission Strength'].default_value=6*k*ease((t-BA+1.6)/.5)*((.55+.45*math.sin(t*22)) if low and i==0 else 1)
        bl.data.color=(1,.12,.05) if lv<1.3 else (.2,1,.4); bl.data.energy=5000*ease((t-BA+1.6)/.5)*min(1,lv/2+.3)
        pu=ease((t-PE+.3)/2.1); lc_.bevel_factor_end=max(.0001,pu); lc=lerp3((.6,.8,1),(1,.14,.05),ease((pu-.35)/.4)); P_(lnm).inputs['Emission Color'].default_value=(*lc,1); P_(gm).inputs['Emission Strength'].default_value=.8*ease((t-PE+1.0)/.6)
        i_=pu*(len(PL)-1); j=int(min(i_,len(PL)-2)); hp=V(PL[j]).lerp(V(PL[j+1]),i_-j); hd.location=hp+V((0,-2,.3)); hd.data.color=lc; hd.data.energy=4000 if 0<pu<1 else 1500*(pu>=1)
        a,b_,c2,d_,e_=SL-.3,SL+1.5,BA-.1,BA+1.0,PE+.1
        c=V((kf(t,(0,-34),(a-3.2,-8),(a,1.5),(b_,5),(c2,13),(d_,27),(e_,36),(e_+1.1,60),(D3,70)),kf(t,(0,-46),(a-3.2,-30),(a,-15),(b_,-29),(c2,-32),(d_,-30),(e_,-33),(e_+1.1,-40),(D3,-42)),kf(t,(0,26),(a-3.2,8),(a,5.6),(b_,8),(c2,8.5),(d_,7),(e_,8),(e_+1.1,9),(D3,9))))
        l=V((kf(t,(0,-18),(a-3.2,0),(a,-1.2),(b_,1),(c2,11),(d_,26),(e_,40),(e_+1.1,64),(D3,70)),kf(t,(0,40),(a-3.2,2),(a,0),(e_+1.1,3),(D3,3)),kf(t,(0,12),(a-3.2,6),(a,5.0),(b_,5.2),(c2,5.6),(d_,6),(e_,6.5),(e_+1.1,7),(D3,6.4))))
        look(c+handshake(t,.05+.5*math.exp(-max(0,t-SL)*2.2)*(t>=SL),1.4 if t<SL else 6),l,34,(c-l).length,3.2)
if PART=='Y4':        # something far greater: from the phone, streets of light run out to mountains; great machines stand up among them; then it all goes back into the phone
    e,m,t0=phone(); stand(e,(0,0,4.6),0,-3); glowscreen(t0,m,1.6)
    for o_ in C.objects:
        if o_.type=='MESH' and o_.data.materials and o_.data.materials[0]==fl: o_.scale=(14,14,1)          # the floor goes on to the mountains
    key=light('key','AREA',(.8,.88,1),5200,26,(-22,-28,26),(0,0,5),7); rim=light('rim','AREA',(1,.72,.48),9000,30,(30,22,16),(0,0,5),5); rim2=light('rim2','AREA',(.4,.6,1),11000,34,(-30,24,20),(0,0,5),7); st=light('st','AREA',(1,1,1),0,1.6,(-20,-3,16),(0,0,8),1.2,None); gl=light('gl','AREA',(.6,.8,1),900,15,(0,-.8,4.6),(0,-20,3),6.5); gl.visible_camera=False; gl.visible_glossy=False
    moon=light('moon','AREA',(.55,.7,1),0,500,(-500,100,800),(0,500,0),500); mo2=light('mo2','AREA',(.4,.6,1),0,600,(700,-200,500),(0,600,100),400)
    SEG=[]; G=26.
    for i in range(-34,35):
        for j in range(-6,46):
            x,y=i*G,j*G
            if rg.random()<.62: SEG.append((x,y,x+G,y,.22))
            if rg.random()<.62: SEG.append((x,y,x,y+G,.22))
    for k in range(9):          # a few great roads that wander
        ph_=rg.uniform(0,6.28); am=rg.uniform(60,200); x0=rg.uniform(-700,700); pts=[(x0+am*math.sin(ph_+yy/160.),yy) for yy in np.arange(-150,1200,14.)]; SEG+=[(pts[q][0],pts[q][1],pts[q+1][0],pts[q+1][1],.7) for q in range(len(pts)-1)]
    rx=lambda y_: (40+10*math.sin(y_/90.))*ease(y_/260.)          # the one road: it begins at the phone, and the camera follows it
    SEG=np.array(SEG); SEG=SEG[(np.abs(SEG[:,0])>12)|(np.abs(SEG[:,1])>10)]; SEG=np.concatenate([SEG,np.array([(rx(yy),yy,rx(yy+14),yy+14,1.1) for yy in np.arange(2,1200,14.)])]); d0=np.hypot((SEG[:,0]+SEG[:,2])/2,(SEG[:,1]+SEG[:,3])/2); dx=SEG[:,2]-SEG[:,0]; dy=SEG[:,3]-SEG[:,1]; ln=np.hypot(dx,dy); nx_=-dy/ln*SEG[:,4]; ny_=dx/ln*SEG[:,4]; n_=len(SEG)
    VV=np.stack([np.stack([SEG[:,0]+nx_,SEG[:,1]+ny_],1),np.stack([SEG[:,2]+nx_,SEG[:,3]+ny_],1),np.stack([SEG[:,2]-nx_,SEG[:,3]-ny_],1),np.stack([SEG[:,0]-nx_,SEG[:,1]-ny_],1)],1); VV=np.concatenate([VV,np.full((n_,4,1),.06)],2).reshape(-1,3); FF=np.arange(n_*4).reshape(-1,4)
    mp,mpe=dots('map',5.0); tint=np.where((rg.random(n_)<.12)[:,None],[[1,.6,.25]],[[.25,.6,1.0]])*(.5+rg.random((n_,1))); tint[SEG[:,4]>.5]=[.75,.9,1.2]; tint*=np.clip(1.25-d0/1300,.2,1)[:,None]
    NX,NY=110,26; gx=np.linspace(-2300,2300,NX); gy=np.linspace(1160,2100,NY); hv=[]          # mountains at the end of the world: dark and solid, with lines of light over them
    for y_ in gy:
        for x_ in gx: u_=(y_-1160)/940; hv.append((x_,y_,(u_**.7)*(40+520*abs(NZ.noise(V((x_/420,y_/420,3.1)))+.5*NZ.noise(V((x_/160,y_/160,7.7)))))*(.55+.45*math.sin(x_/700+1)**2)))
    tf=[(j*NX+i,j*NX+i+1,(j+1)*NX+i+1,(j+1)*NX+i) for j in range(NY-1) for i in range(NX-1)]; tm=mat('rock',(.006,.008,.012),.5,0); me=bpy.data.meshes.new('ter'); me.from_pydata(hv,[],tf); me.materials.append(tm); ter=obj('ter',me)
    wm=emi('wire',(.25,.55,1.0),0); me2=me.copy(); me2.materials.clear(); me2.materials.append(wm); tw=obj('terw',me2); wf=tw.modifiers.new('w','WIREFRAME'); wf.thickness=2.6; wf.use_replace=True; wf.use_even_offset=False
    sky=mat('sky',(0,0,0),1,0,(.10,.28,.75),1); T=sky.node_tree; tc=T.nodes.new('ShaderNodeTexCoord'); sx_=T.nodes.new('ShaderNodeSeparateXYZ'); T.links.new(tc.outputs['UV'],sx_.inputs[0]); mr=T.nodes.new('ShaderNodeMapRange'); mr.inputs[1].default_value=0; mr.inputs[2].default_value=.75; mr.inputs[3].default_value=1; mr.inputs[4].default_value=0; pw=T.nodes.new('ShaderNodeMath'); pw.operation='POWER'; pw.inputs[1].default_value=2.2; sk=T.nodes.new('ShaderNodeMath'); sk.operation='MULTIPLY'; sk.inputs[1].default_value=0
    T.links.new(sx_.outputs['Y'],mr.inputs[0]); T.links.new(mr.outputs[0],pw.inputs[0]); T.links.new(pw.outputs[0],sk.inputs[0]); T.links.new(sk.outputs[0],P_(sky).inputs['Emission Strength']); bpy.ops.mesh.primitive_plane_add(size=1,location=(0,2500,600)); so=bpy.context.object; so.scale=(9000,1400,1); so.rotation_euler=(rad(90),0,0); so.data.materials.append(sky)
    dk=mat('machine',(.035,.038,.046),.24,.85,coat=.6); MO=[]; sl,sle=dots('slit',0.0); SV=[]; SC_=[]; SP=[]
    for i,(sx,sy,sz,x,y) in enumerate(((70,90,250,-170,300),(90,70,330,250,380),(150,110,54,-150,560),(60,80,290,-420,520),(80,80,380,330,640),(130,100,60,230,760),(70,70,420,-250,820),(90,90,360,150,1000),(60,90,300,560,900),(100,80,330,-620,900),(70,80,300,-120,1040),(80,70,260,470,300))):
        q=box('mo%d'%i,sx,sy,sz,(x,y,sz/2),dk,2.5); MO.append((q,sz,x,y,sx,sy)); nr=1 if sz<100 else int(sz/11)
        for r_ in range(nr):
            if nr>1 and rg.random()<.3: continue
            zc=(sz*.5 if nr==1 else 8+r_*11)-sz/2; w_=sx*(.7 if nr==1 else rg.uniform(.25,.8)); xo=0 if nr==1 else rg.uniform(-.5,.5)*(sx*.84-w_); hh=1.4 if nr==1 else rg.uniform(.5,1.2); cc=(1,.6,.28) if rg.random()<.14 else (.45,.75,1.1)
            for sgn,ax in((-1,1),(-1,0),(1,0)):          # the face toward the camera, and both sides
                if ax==1: P4=[(x+xo-w_/2,y-sy/2-.4,zc-hh),(x+xo+w_/2,y-sy/2-.4,zc-hh),(x+xo+w_/2,y-sy/2-.4,zc+hh),(x+xo-w_/2,y-sy/2-.4,zc+hh)]
                else: ww=sy*.6; P4=[(x+sgn*(sx/2+.4),y-ww/2,zc-hh),(x+sgn*(sx/2+.4),y+ww/2,zc-hh),(x+sgn*(sx/2+.4),y+ww/2,zc+hh),(x+sgn*(sx/2+.4),y-ww/2,zc+hh)]
                SV+=P4; SC_.append((*cc,1)); SP.append((i,sz))
    SV=np.array(SV,float); SC_=np.array(SC_); SI=np.repeat(np.array([p_[0] for p_ in SP]),4); SZ=np.repeat(np.array([p_[1] for p_ in SP],float),4)
    CUT,HIT=T4; ROAD=SEG[:,4]>1.0       # only the phone is left; the last blow of the music; the one road that is lit first
    sb=light('sb','AREA',(.82,.9,1),0,60,(-30,60,9),(0,0,4.8),26); ph_=[o_ for o_ in C.objects if o_.parent==e]+[e]; only(sb,ph_); only(rim,ph_); only(rim2,ph_)          # a wide soft light that only the phone's back mirrors
    def step(f,t):
        pre=t<PRE; tt=max(0,t-PRE)
        if t<CUT+1.0:
            R=kf(tt,(.3,0),(1.8,150),(4.8,1900)) if t<CUT else 330*(1-ease((t-CUT)/.85)); b=np.clip((R-d0)/60,0,1)*(1+3.0*np.exp(-((R-d0)/45)**2))
            if pre: b[:]=0
            if t<CUT: dr=kf(t,(.35,0),(2.2,1350))-(SEG[ROAD,1]+30); b[ROAD]=np.maximum(b[ROAD],np.clip(dr/40,0,1)*(1+3.0*np.exp(-(dr/45)**2)))
            meshset(mp,VV,FF,np.concatenate([tint*b[:,None],np.ones((n_,1))],1))
        elif len(mp.data.polygons)>1: meshset(mp,np.array([(0,0,-9),(1,0,-9),(1,1,-9),(0,1,-9.)]),np.arange(4).reshape(-1,4),np.zeros((1,4)))
        far=t<CUT; ter.hide_render=tw.hide_render=so.hide_render=sl.hide_render=not far
        if far:
            k4=ease((tt-3.0)/1.6); P_(wm).inputs['Emission Strength'].default_value=5*k4; sk.inputs[1].default_value=1.6*ease((tt-2.4)/2.0); moon.data.energy=3.2e7*ease((tt-2.2)/2.5); mo2.data.energy=1.6e7*ease((tt-4)/2.5); KK=[]
            for i,(q,sz,x,y,sx,sy) in enumerate(MO): k=ease((tt-5.0-i*.17)/1.2); KK.append(k); q.scale=(1,1,max(.001,k)); q.location.z=sz*k/2; q.hide_render=k<=0
            KK=np.array(KK); v=SV.copy(); v[:,2]=(v[:,2]+SZ/2)*KK[SI]; meshset(sl,v,np.arange(len(v)).reshape(-1,4),SC_); sle.inputs[1].default_value=7*ease((tt-5.6)/1.4)
            E_=CUT+1.6; A_,B_=PRE+2.2,PRE+5.4; c=V((kf(t,(0,0),(B_,-30),(E_,40)),kf(t,(0,-23),(A_,-70),(B_,-190),(E_,820)),kf(t,(0,5.4),(A_,46),(B_,170),(E_,40)))); l=V((kf(t,(0,0),(B_,0),(E_,40)),kf(t,(0,0),(A_,110),(B_,360),(E_,1700)),kf(t,(0,4.6),(A_,0),(B_,0),(E_,200)))); look(c+handshake(t,.3*ease(t/3),1.2),l,kf(t,(0,40),(A_,26),(E_,22)),None)
        else:
            moon.data.energy=0; mo2.data.energy=0
            for q,*_ in MO: q.hide_render=True
            if t<HIT: u=t-CUT; st.data.energy=0; rim.data.energy=7000; sb.data.energy=30000*ease(u/1.0); sb.location.x=-38+u*2.2; c=V((12.5-u*.8,25+u*.3,3.2+u*.03)); l=V((0,0,4.9)); look(c+handshake(t,.05,1.2),l,44,(c-l).length,3.6)          # from behind: its back, and the light of its glass on the floor before it
            else: v_=t-HIT; rim.data.energy=2600; sb.data.energy=0; st.data.energy=5200*(v_<2.6); st.location.x=22-44*ease(v_/2.4); st.rotation_euler=(V(st.location)-V((st.location.x*.45,0,8))).to_track_quat('Z','Y').to_euler(); c=V((13-v_*.75,-27-v_*.3,4.4+v_*.06)); l=V((0,0,4.6)); look(c+handshake(t,.04,1.2),l,44,(c-l).length,3.6)
if PART=='Y6':        # a different approach: the hot chip goes calm, and over the phone a small world stands up in fine lines of light
    e,m,t0=phone(True); stand(e,(0,0,5.0),180+10,0); glowscreen(t0,m,.6); hm=emi('chip',(1,.26,.04),20); ch=slab('chip',1.9,1.9,.16,.2,hm,.03,e,-.12); ch.location.x=1.2
    hl=light('hl','POINT',(1,.3,.06),8000,.7,(-1.2,-1.6,5.0)); key=light('key','AREA',(.75,.85,1),0,30,(-22,-34,30),(0,0,6),9); rim=light('rim','AREA',BLUE,0,34,(-30,30,20),(0,0,6),8); red=light('red','AREA',(1,.10,.04),20000,40,(30,-30,44),(24,0,5),16); sm=smokecards(14)
    rgm=emi('ring',(.35,.7,1),0); bpy.ops.mesh.primitive_torus_add(major_radius=1,minor_radius=.012,major_segments=200,minor_segments=8); rg_=bpy.context.object; rg_.data.materials.append(rgm); rg_.rotation_euler=(rad(90),0,0); rg_.location=(-1.2,-.7,5.0)
    hol=obj('hol',None); hol.location=(0,3,8); hol.rotation_euler=(rad(24),0,0); GX,GY=132,60; xs=np.linspace(-22,22,GX); ys=np.linspace(-10,10,GY); hv=[]; rdy=lambda x_: -1.5+4.2*math.sin(x_/7.5)
    for y_ in ys:
        for x_ in xs: d_=abs(y_-rdy(x_)); hv.append((x_,y_,max(0,(3.4*abs(NZ.noise(V((x_/10,y_/10,1.7))))+1.5*NZ.noise(V((x_/3.6,y_/3.6,5.1)))+.5*NZ.noise(V((x_/1.5,y_/1.5,9.3)))+.4)*min(1,d_/2.6)**1.5*(.45+.55*min(1,(y_+10)/9)))))
    tf=[(j*GX+i,j*GX+i+1,(j+1)*GX+i+1,(j+1)*GX+i) for j in range(GY-1) for i in range(GX-1)]; tm=mat('hrock',(.004,.006,.010),.6,0); me=bpy.data.meshes.new('hter'); me.from_pydata(hv,[],tf); me.materials.append(tm); ht=obj('hter',me,hol)
    wm=emi('hwire',(.14,.44,1.0),0); me2=me.copy(); me2.materials.clear(); me2.materials.append(wm); hw=obj('hterw',me2,hol); wf=hw.modifiers.new('w','WIREFRAME'); wf.thickness=.03; wf.use_replace=True; wf.use_even_offset=False
    rdm=emi('hroad',(.9,.96,1),0); rc=bpy.data.curves.new('hroad','CURVE'); rc.dimensions='3D'; sp=rc.splines.new('POLY'); RX=np.linspace(-22,22,90); sp.points.add(len(RX)-1); [setattr(q,'co',(x_,rdy(x_),.08,1)) for q,x_ in zip(sp.points,RX)]; rc.bevel_depth=.09; rc.bevel_resolution=4; rc.bevel_factor_mapping_end='SPLINE'; rc.materials.append(rdm); obj('hroad',rc,hol)
    hgl=light('hgl','AREA',(.3,.6,1),0,36,(0,3,12),(0,3,0),16); pm_=emi('pulse',(1,1,1),40); PU=[]
    for i in range(4): bpy.ops.mesh.primitive_uv_sphere_add(radius=.2,segments=16,ring_count=8); q=bpy.context.object; q.data.materials.append(pm_); q.parent=hol; PU.append(q)
    def step(f,t):
        w_=1-ease((t-.45)/1.3); col=lerp3((.10,.42,1.0),(1,.26,.04),w_); P_(hm).inputs['Emission Color'].default_value=(*col,1); P_(hm).inputs['Emission Strength'].default_value=3+19*w_; hl.data.color=col; hl.data.energy=900+7000*w_; red.data.energy=20000*w_; key.data.energy=7500*(1-.7*w_); rim.data.energy=13000*(1-.6*w_)
        smoke(sm,t,-1,-.6,6.5,4.5,.2*ease(t/.15)*(1-ease(t/1.4)),10,2.3,3.8)
        rr=1+75*ease((t-.5)/1.6); rg_.scale=(rr,)*3; rg_.hide_render=not(.5<t<2.2); P_(rgm).inputs['Emission Strength'].default_value=16*(1-ease((t-.7)/1.4))
        kx=.03+.97*ease((t-1.6)/1.3); kh=ease((t-2.3)/1.8); hol.scale=(kx,kx,.02+.98*kh); hol.location.z=10+3.5*ease((t-1.6)/2.0); P_(wm).inputs['Emission Strength'].default_value=3.2*ease((t-1.6)/.6)+2.6*ease((t-7.0)/1.0); rc.bevel_factor_end=max(.0001,ease((t-3.0)/1.5)); P_(rdm).inputs['Emission Strength'].default_value=12*ease((t-3.0)/.4); hgl.data.energy=4200*ease((t-1.8)/1.5); hgl.location.z=hol.location.z-.6
        for o_ in hol.children: o_.hide_render=t<1.6
        for i,q in enumerate(PU): u_=((t-4.4)*.3+i/4)%1; x_=-22+44*u_; q.location=(x_,rdy(x_),.3); q.hide_render=t<4.5
        c=V((kf(t,(0,-3),(1.8,-5),(4.6,-12),(D6,10)),kf(t,(0,-24),(1.8,-30),(4.6,-47),(D6,-50)),kf(t,(0,6.4),(1.8,8),(4.6,15.5),(D6,16.5)))); l=V((kf(t,(0,-.6),(1.8,0)),kf(t,(0,0),(1.8,1),(4.6,3)),kf(t,(0,5.2),(1.8,7),(4.6,12),(D6,12.5)))); look(c+handshake(t,.08,1.3),l,kf(t,(0,38),(4.6,32)),(c-l).length,4.0)
if PART=='Y5':        # what this is not: three words in metal, and a red line through each as it is said
    tt=mat('tt',(.24,.25,.27),.24,1); T=tt.node_tree; nz=T.nodes.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value=3; nz.inputs['Detail'].default_value=8; mp_=T.nodes.new('ShaderNodeMapping'); mp_.inputs['Scale'].default_value=(.4,9,9); tc=T.nodes.new('ShaderNodeTexCoord'); T.links.new(tc.outputs['Object'],mp_.inputs[0]); T.links.new(mp_.outputs[0],nz.inputs[0]); mr=T.nodes.new('ShaderNodeMapRange'); mr.inputs[3].default_value=.16; mr.inputs[4].default_value=.38; T.links.new(nz.outputs[0],mr.inputs[0]); T.links.new(mr.outputs[0],P_(tt).inputs['Roughness'])
    WD=[]; rm=emi('strike',(1,.07,.03),0)
    for i,(w_,x) in enumerate((('RENDER',-58),('TRAILER',0),('CONCEPT',60))):
        o=text3(w_,9.4,2.6,tt,.14); o.data.space_character=1.08; o.location=(x,0,.05); bpy.context.view_layer.update(); wd=o.dimensions.x
        bar=box('bar%d'%i,1,.5,.62,(0,0,0),rm,.1); bar.location=(x-wd/2-2.5,-2.0,3.55); kl=light('k%d'%i,'AREA',(.86,.92,1),0,7,(x-6,-30,24),(x,0,4),38); tl=light('tl%d'%i,'AREA',(.7,.8,1),0,5,(x,-5,30),(x,0,3),44); rl=light('r%d'%i,'AREA',(.3,.5,1),0,60,(x+10,34,24),(x,0,4),12); wl=light('w%d'%i,'AREA',(1,.7,.45),0,30,(x+34,16,10),(x,0,5),8); rd=light('rd%d'%i,'AREA',(1,.08,.03),0,3,(x,-9,3.6),(x,0,3.6),wd+6); WD.append((o,bar,wd,x,kl,tl,rl,wl,rd)); [only(q_,[o]) for q_ in(kl,rl,wl)]
    TT=list(T5)+[D5]; ww=light('ww','AREA',(.8,.88,1),0,90,(150,-55,16),(0,0,4),36); only(ww,[q_[0] for q_ in WD])          # for the first picture: a wide light that the faces of all three words mirror
    def step(f,t):
        cur=-1 if t<TT[0] else 0 if t<TT[1] else 1 if t<TT[2] else 2
        for i,(o,bar,wd,x,kl,tl,rl,wl,rd) in enumerate(WD):
            see=cur<0 or cur==i; o.hide_render=not see; u=t-TT[i]; s_=ease((u-.16)/.2) if cur==i else 0; bar.hide_render=not(see and s_>0); bar.scale=(max(.001,(wd+5)*s_),1,1); bar.location.x=x-wd/2-2.5+(wd+5)*s_/2
            if cur<0: kl.data.energy=11000*ease((t-.15)/1.7); tl.data.energy=1500*ease((t-.2)/1.4); rl.data.energy=80000*ease(t/.6); wl.data.energy=12000*ease((t-.3)/1.4); rd.data.energy=0
            elif cur==i: dm=1-.72*ease((u-.3)/.35); kl.data.energy=42000*dm; tl.data.energy=5000*dm; rl.data.energy=60000; wl.data.energy=16000*dm; rd.data.energy=2600*s_*(1+.2*math.sin(t*31))
            else: kl.data.energy=tl.data.energy=rl.data.energy=wl.data.energy=rd.data.energy=0
        P_(rm).inputs['Emission Strength'].default_value=30; ww.data.energy=200000*ease((t+.25)/1.5) if cur<0 else 0
        if cur<0: c=V((-170+t*6.0,-46+t*1.6,4.2-t*.15)); l=V((-32,0,4.4)); look(c+handshake(t,.08,1.2),l,70,176-t*5,16)
        else:
            x=WD[cur][3]; u=t-TT[cur]; A_=((x-17,-43,2.0),(x+3,-50,6.4),(x+19,-41,1.8))[cur]; l=V((x,0,(3.9,3.5,3.9)[cur])); c=V(A_); c=c+(l-c)*(.05*u+.03*ease(u/.25)); look(c+handshake(t,.1,2.0),l,(30,36,29)[cur],(c-l).length,5.6)
if PART=='TH':        # stills for the two YouTube thumbnails: the phone floating over a dark mirror floor, a glow behind it. 0-3 main video (phone at the right, blue), 4-7 hand-cam video (mirrored; ember, red, amber, blue)
    e,m,t0=phone(); ph_=[o_ for o_ in C.objects if o_.parent==e]+[e]; HERE=os.path.dirname(os.path.abspath(next(a_ for a_ in sys.argv if a_.endswith('explain.py')))); IMG=[bpy.data.images.load(os.path.join(HERE,n_)) for n_ in('th_a.jpg','th_b.jpg')]; PC=V((0,0,6.4))
    rimb=light('rimb','AREA',(.25,.5,1),2500,14,(-13,5,-9),(0,0,0),6,e); rimw=light('rimw','AREA',(.9,.95,1),1600,14,(13,4,-8),(0,0,0),6,e); top=light('top','AREA',(.8,.9,1),1500,18,(0,13,-3),(0,0,0),5,e); bot=light('bot','AREA',(.25,.5,1),2000,16,(-6,-6,-11),(0,0,0),4,e); key=light('key','AREA',(.9,.95,1),600,10,(10,6,12),(0,0,0),10,e); [only(q_,ph_) for q_ in(rimb,rimw,top,bot,key)]     # all on the phone only, and none where the glass would mirror it into the lens
    gl=light('gl','AREA',(.6,.8,1),1400,15,(0,0,.6),(0,0,9),6.5,e); gl.visible_camera=False; gl.visible_glossy=False; mrf=[n_ for n_ in fl.node_tree.nodes if n_.type=='MAP_RANGE'][0]; mrf.inputs[3].default_value=.03; mrf.inputs[4].default_value=.10; RX,RY=260,190
    bg=mat('bg',(0,0,0),1,0,(.08,.24,.70),1); T=bg.node_tree; tc=T.nodes.new('ShaderNodeTexCoord'); mp=T.nodes.new('ShaderNodeVectorMath'); mp.operation='MULTIPLY'; mp.inputs[1].default_value=(4000/RX,1600/RY,1); gr=T.nodes.new('ShaderNodeTexGradient'); gr.gradient_type='SPHERICAL'; pw=T.nodes.new('ShaderNodeMath'); pw.operation='POWER'; pw.inputs[1].default_value=2.6; bk_=T.nodes.new('ShaderNodeMath'); bk_.operation='MULTIPLY'; bk_.inputs[1].default_value=1.3
    T.links.new(tc.outputs['Object'],mp.inputs[0]); T.links.new(mp.outputs['Vector'],gr.inputs['Vector']); T.links.new(gr.outputs['Fac'],pw.inputs[0]); T.links.new(pw.outputs[0],bk_.inputs[0]); T.links.new(bk_.outputs[0],P_(bg).inputs['Emission Strength']); bpy.ops.mesh.primitive_plane_add(size=1,location=(0,430,60)); so_=bpy.context.object; so_.scale=(4000,1600,1); so_.rotation_euler=(rad(90),0,0); so_.data.materials.append(bg)
    HUE=(((.06,.22,.80),(.25,.5,1)),((.85,.33,.04),(1,.6,.2)),((.85,.06,.16),(1,.25,.35)),((.95,.20,.03),(1,.45,.15)))
    VAR=((-26,5,2,(1.5,-36,2.6),40,.15,0,0),(-26,2,0,(1.5,-36,5.0),40,.15,0,0),(-30,5,3,(0,-27,2.0),32,.15,0,0),(-20,4,2,(1,-38,2.6),42,.15,0,0),(26,5,-2,(-1.5,-36,2.6),40,-.15,3,1),(26,5,-2,(-1.5,-36,2.6),40,-.15,2,1),(26,5,-2,(-1.5,-36,2.6),40,-.15,1,1),(26,5,-2,(-1.5,-36,2.6),40,-.15,0,1))      # yaw, tilt, roll, camera, lens, how far from the middle the phone sits (parts of the width), colour, picture
    def aim(o,loc): o.location=loc; o.rotation_euler=V(loc).to_track_quat('Z','Y').to_euler()
    def step(f,t):
        i=int(round(f)); yaw,tilt,roll,cp,ln,px,hu,im=VAR[i]; sg=1 if yaw<0 else -1; t0.image=IMG[im]; P_(m).inputs['Emission Strength'].default_value=1.5; stand(e,PC,yaw,tilt,roll); c=V(cp); v=PC-c; a=math.atan(px*36/ln); l=c+V((v.x*math.cos(a)-v.y*math.sin(a),v.x*math.sin(a)+v.y*math.cos(a),v.z-.5)); look(c,l,ln)
        bgc,rc=HUE[hu]; P_(bg).inputs['Emission Color'].default_value=(*bgc,1); so_.location=c+(PC-c)*((430-c.y)/(PC.y-c.y)); rimb.data.color=rc; bot.data.color=rc; aim(rimb,(-13*sg,5,-9)); aim(rimw,(13*sg,4,-8)); aim(key,(10*sg,6,12)); aim(bot,(-6*sg,-6,-11)); aim(top,(0,13,-3))
# ---------------------------------------------------------------- the upright Short (1 Jan): the same studio, seen in a tall picture (W<H: the sensor's 36 mm run up the picture)
def hk(t,n,i,N):        # the game's own recorded frames for the screen, finer than the film's: scr/hk/<n>_0000.jpg ...
    im=bpy.data.images.load(f'{A}/hk/{n}_{int(min(max(i,0),N-1)):04d}.jpg',check_existing=True); old=t.image; t.image=im
    if old!=im and old.users==0: bpy.data.images.remove(old)
def backdrop(col,k,RX,RY,z=26,y=300):        # a soft pool of light on a far wall
    bg=mat('bg',(0,0,0),1,0,col,1); T=bg.node_tree; tc=T.nodes.new('ShaderNodeTexCoord'); mp=T.nodes.new('ShaderNodeVectorMath'); mp.operation='MULTIPLY'; mp.inputs[1].default_value=(4000/RX,4000/RY,1); gr=T.nodes.new('ShaderNodeTexGradient'); gr.gradient_type='SPHERICAL'; pw=T.nodes.new('ShaderNodeMath'); pw.operation='POWER'; pw.inputs[1].default_value=2.6; bk_=T.nodes.new('ShaderNodeMath'); bk_.operation='MULTIPLY'; bk_.inputs[1].default_value=k
    T.links.new(tc.outputs['Object'],mp.inputs[0]); T.links.new(mp.outputs['Vector'],gr.inputs['Vector']); T.links.new(gr.outputs['Fac'],pw.inputs[0]); T.links.new(pw.outputs[0],bk_.inputs[0]); T.links.new(bk_.outputs[0],P_(bg).inputs['Emission Strength']); bpy.ops.mesh.primitive_plane_add(size=1,location=(0,y,z)); so_=bpy.context.object; so_.scale=(4000,4000,1); so_.rotation_euler=(rad(90),0,0); so_.data.materials.append(bg); return bg,bk_
def studio(hot=False):
    mrf=[n_ for n_ in fl.node_tree.nodes if n_.type=='MAP_RANGE'][0]; mrf.inputs[3].default_value=.05; mrf.inputs[4].default_value=.16
    light('key','AREA',(.7,.8,1),9000,34,(-32,-30,34),(0,0,5),10); light('rim','AREA',(.35,.6,1),22000,46,(28,32,22),(0,0,5),12); light('rim2','AREA',(1,.62,.35),9000,30,(-36,26,12),(0,0,5),6); return backdrop((.06,.20,.62),1.0,110,150)
def insides(e,CX):        # under the clear back: a board, a battery, small parts
    ins=obj('ins',None,e); slab('board',9.6,6.6,.06,.5,mat('board',(.012,.03,.028),.4),0,ins,-.12).location.x=CX+1.2; slab('bat',5.2,3.0,.2,.3,mat('bat',(.03,.03,.032),.5),.04,ins,-.2).location=(5.4,-1.6,-.2)
    for i in range(46):
        x,y=rnd.uniform(-3,6),rnd.uniform(-3,3)
        if abs(x-CX)<1.9 and abs(y)<1.9 or (x>2.7 and y<0): continue
        bpy.ops.mesh.primitive_cube_add(size=1,location=(x,y,-.19)); q=bpy.context.object; q.scale=(rnd.uniform(.12,.7),rnd.uniform(.12,.5),.1); q.data.materials.append(mat('c',(.03,.032,.036) if rnd.random()<.6 else (.4,.33,.2),.35,rnd.random()<.4)); q.parent=ins
    slab('chiprim',3.1,3.1,.1,.22,mat('chiprim',(.5,.42,.25),.3,1),.02,ins,-.18,((2.72,2.72,.16),)).location.x=CX; return ins
if PART=='V1':        # the game fills the tall picture; the camera goes back, and it was a phone all along
    e,m,t0=phone(); Pc=V((0,0,5.6)); stand(e,Pc,0,0); bg,bk_=studio(); do,de=dots('dots',5); n=300; e0=rg.uniform([-30,-24,0],[30,30,52],(n,3)); ev=rg.normal([.3,-.2,.5],[.3,.25,.3],(n,3))
    def step(f,t):
        hk(t0,'a',f,150); P_(m).inputs['Emission Strength'].default_value=1.0+.4*ease((t-.6)/1.4); u=min(1,max(0,(t-.25)/3.0)); u=1-(1-u)**3; d=9.0+(46-9.0)*u; a_=rad(-20*u+7*ease((t-3.2)/1.6)); stand(e,Pc,kf(t,(.3,0),(4.8,-9)),kf(t,(.3,0),(4.8,-3)))
        c=V((math.sin(a_)*d,-math.cos(a_)*d,Pc.z+3.6*u)); quads(do,e0+ev*t,np.full(n,.02),np.tile([[.6,.75,1.0]],(n,1))*.4); bk_.inputs[1].default_value=1.0*ease((t-.8)/2.0); look(c+handshake(t,.12*u,1.3),(0,0,Pc.z-4.5*u),50,(c-Pc).length,kf(t,(0,8),(1.4,5.0)))
if PART=='V2':        # the phone with the game on it, room above it for the number; it turns its back, and under the back the chip lights 23 of its 100 cells
    e,m,t0=phone(True); Pc=V((0,0,5.6)); CX=1.2; stand(e,Pc,0,0); bg,bk_=studio(); ins=insides(e,CX); dk=mat('celld',(.018,.02,.026),.35,.4,(.10,.25,.5),.30); lt=mat('celll',(.02,.02,.03),.3,0,(.30,.66,1.0),16); cells=[]
    for j in range(10):
        for i in range(10):
            bpy.ops.mesh.primitive_cube_add(size=1,location=(CX+(i-4.5)*.262,(j-4.5)*.262,-.27)); q=bpy.context.object; q.scale=(.215,.215,.06); q.data.materials.append(dk); q.parent=ins; cells.append(q)
    cl=light('chl','POINT',(.30,.66,1.0),0,.08,p=ins); cl.location=(CX,0,-.19); sh=light('sheen','AREA',(.75,.85,1),0,4,(0,-30,24),(0,0,5.6),44); do,de=dots('dots',5); n=260; e0=rg.uniform([-30,-24,0],[30,30,52],(n,3)); ev=rg.normal([.3,-.2,.5],[.3,.25,.3],(n,3))
    def step(f,t):
        hk(t0,'b',f,135); P_(m).inputs['Emission Strength'].default_value=1.35; stand(e,Pc,180*ease((t-3.2)/1.0),kf(t,(0,-4),(3.2,-2),(4.2,0)))
        d=kf(t,(0,50),(3.2,46),(4.2,38),(7.8,30)); a_=rad(kf(t,(0,9),(3.2,1),(4.2,0),(7.8,-7))); hz=kf(t,(0,2.2),(3.2,2.6),(4.2,1.4),(7.8,1.0)); az=kf(t,(0,-2.6),(3.2,-2.4),(4.2,-3.0),(7.8,-2.7)); ax=kf(t,(3.2,0),(4.2,1.9)); sh.data.energy=4200*ease((t-3.6)/.8); sh.location.x=kf(t,(3.6,-14),(7.8,12)); c=V((math.sin(a_)*d,-math.cos(a_)*d,Pc.z+hz))
        look(c+handshake(t,.10,1.3),(ax,0,Pc.z+az),50,(c-V((ax,0,Pc.z))).length,kf(t,(0,5.0),(4.2,4.0))); k=int(round(23*min(1,max(0,(t-4.5)/1.7)))); cl.data.energy=260*k/23; quads(do,e0+ev*t,np.full(n,.02),np.tile([[.6,.75,1.0]],(n,1))*.5)
        for i_,q in enumerate(cells): q.material_slots[0].material=lt if i_<k else dk
if PART=='V3':        # the back of the phone: a warm light inside it turns cool
    e,m,t0=phone(True); Pc=V((0,0,5.6)); CX=1.2; stand(e,Pc,180,0); bg,bk_=studio(); ins=insides(e,CX); ch=mat('chip',(.05,.05,.055),.3,.6,HOT,1); slab('chip',2.6,2.6,.16,.18,ch,.03,ins,-.25).location.x=CX; cl=light('chl','POINT',HOT,0,.5,p=ins); cl.location=(CX,0,-1.7); gl=light('glow','POINT',HOT,0,1.4,p=e); gl.location=(CX,0,-3.4)
    do,de=dots('dots',7); n=240; e0=rg.uniform([-12,-9,1],[12,3,22],(n,3)); ev=rg.normal([0,0,-.9],[.25,.2,.3],(n,3)); sz=rg.uniform(.02,.05,n)
    def step(f,t):
        h=1-ease((t-.8)/2.6); col=lerp3((.14,.50,1.0),(1,.36,.08),h); P_(ch).inputs['Emission Color'].default_value=(*col,1); P_(ch).inputs['Emission Strength'].default_value=5+7*h; cl.data.color=col; cl.data.energy=1300+900*h; gl.data.color=col; gl.data.energy=2400+1600*h; P_(bg).inputs['Emission Color'].default_value=(*lerp3((.06,.20,.62),(.40,.12,.05),h),1)
        p=e0+ev*t; p[:,2]=1+(p[:,2]-1)%21; quads(do,p,sz*(1-h),np.tile([[.55,.8,1.0]],(n,1))*(.25+.75*(1-h))); d=kf(t,(0,27),(4.8,36)); a_=rad(kf(t,(0,-10),(4.8,8))); c=V((math.sin(a_)*d,-math.cos(a_)*d,Pc.z+kf(t,(0,.8),(4.8,2.0)))); look(c+handshake(t,.10,1.3),(-CX*.5,0,Pc.z+kf(t,(0,-2.4),(4.8,-3.2))),50,(c-Pc).length,4.0)
if PART=='V4':        # the game's files gather in a ringed ball of light over the phone: a place of your own; the phone under it stays light
    e,m,t0=phone(); Pc=V((0,0,5.0)); stand(e,Pc,0,-6); P_(m).inputs['Emission Strength'].default_value=1.3; bg,bk_=studio(); SP=V((0,0,21.5)); wm=emi('wire',(.30,.62,1.0),5); bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2,radius=4.7,location=SP); sp=bpy.context.object; w_=sp.modifiers.new('w','WIREFRAME'); w_.thickness=.045; sp.data.materials.append(wm); rings=[]
    for r_,tx in((6.1,64),(6.9,-58)): bpy.ops.mesh.primitive_torus_add(major_radius=r_,minor_radius=.05,major_segments=96,minor_segments=8,location=SP); q=bpy.context.object; q.data.materials.append(wm); q.rotation_euler=(rad(tx),0,0); rings.append((q,tx))
    core=light('core','POINT',(.30,.62,1.0),0,1.2); core.location=SP; bm=emi('beam',(.45,.75,1.0),0); bpy.ops.mesh.primitive_cylinder_add(vertices=16,radius=.05,depth=6.6,location=(0,0,13.1)); bo=bpy.context.object; bo.data.materials.append(bm)
    N=170; M=[emi('f0',(.25,.58,1.0),7),emi('f1',(.85,.92,1.0),6),emi('f2',(1,.55,.15),7),mat('f3',(.03,.034,.045),.25,.8,coat=.6)]; cu=[]; rr=np.random.default_rng(9)
    for i in range(N):
        bpy.ops.mesh.primitive_cube_add(size=1); q=bpy.context.object; q.data.materials.append(M[int(rr.choice(4,p=[.4,.2,.1,.3]))]); b=q.modifiers.new('b','BEVEL'); b.width=.05; b.segments=2; an=rr.uniform(0,6.283); ra=rr.uniform(20,38); st=V((math.cos(an)*ra,rr.uniform(-5,9),SP.z+math.sin(an)*ra*1.3-6)); v=rr.normal(size=3); v=v/np.linalg.norm(v)*3.5*rr.random()**(1/3); cu.append((q,st,SP+V(v.tolist()),rr.uniform(.1,3.4),rr.uniform(.34,.6),V(rr.uniform(-3,3,3).tolist())))
    def step(f,t):
        arr=0; hk(t0,'b',f,135); bo.hide_render=t<3.85
        for q,st,en,s0,sz_,sp_ in cu:
            u=ease((t-s0)/1.7); arr+=u; p=st.lerp(en,u); w2=math.sin(math.pi*u); p=p+V((math.sin(u*5+s0)*2.4*w2,math.cos(u*4+s0)*1.6*w2,0)); q.location=p; q.scale=(sz_*(1-.35*u),)*3; q.rotation_euler=tuple((sp_*(t*.8+1)).to_tuple())
        arr/=N; core.data.energy=500+5200*arr; P_(bm).inputs['Emission Strength'].default_value=9*ease((t-3.9)/.8)
        for q,tx in rings: q.rotation_euler=(rad(tx),0,t*.5*(1 if tx>0 else -1.3))
        sp.rotation_euler=(0,0,t*.25); c=V((kf(t,(0,-3),(6,3)),-kf(t,(0,49),(6,45)),16.4)); look(c+handshake(t,.10,1.2),(0,0,15.5),50,(c-V((0,0,13.9))).length,5.6)
# ---------------------------------------------------------------- the bright Short (1 Jan, after "make something new"): one strong colour per thought, the phone floating in it; nothing of the film's dark room
def lin(c): return tuple((x/255)**2.2 for x in c)
def aim(zc,d,py=700): return zc-d*.72*((960-py)/1920)        # where to look so that height zc shows at row py of the tall picture (lens 50)
def atpx(c,at,px,py,D):        # the place that shows at this spot of the 1080x1920 picture, D away from the camera
    f_=(V(at)-V(c)).normalized(); r_=f_.cross(V((0,0,1))).normalized(); u_=r_.cross(f_); return V(c)+f_*D+r_*((px-540)/1080*D*.405)+u_*((960-py)/1920*D*.72)
def candy(cen,edge):        # a room that is one colour all round: the first colour behind the phone, the second toward the edges; no floor; white lights on the phone
    for o_ in C.objects:
        if o_.type=='MESH' and len(o_.data.materials) and o_.data.materials[0]==fl: o_.hide_render=True
    T=S.world.node_tree; N_=T.nodes.new; L_=T.links.new; U=T.nodes['Background']; A_,E_,A2,E2=[N_('ShaderNodeBackground') for _ in range(4)]; tc=N_('ShaderNodeTexCoord'); sb=N_('ShaderNodeVectorMath'); sb.operation='SUBTRACT'; sb.inputs[1].default_value=(.5,.62,0); ml=N_('ShaderNodeVectorMath'); ml.operation='MULTIPLY'; ml.inputs[1].default_value=(1,H/W,0)
    ln=N_('ShaderNodeVectorMath'); ln.operation='LENGTH'; mr=N_('ShaderNodeMapRange'); mr.interpolation_type='SMOOTHSTEP'; mr.inputs[1].default_value=.10; mr.inputs[2].default_value=1.15; wr=N_('ShaderNodeMapRange'); wr.inputs[1].default_value=-2; wr.inputs[2].default_value=-1.9; wr.inputs[3].default_value=1; wr.inputs[4].default_value=0
    m1,m1b,m3,m2=[N_('ShaderNodeMixShader') for _ in range(4)]; lp=N_('ShaderNodeLightPath'); L_(tc.outputs['Window'],sb.inputs[0]); L_(sb.outputs['Vector'],ml.inputs[0]); L_(ml.outputs['Vector'],ln.inputs[0]); L_(ln.outputs['Value'],mr.inputs[0]); L_(ln.outputs['Value'],wr.inputs[0])
    L_(mr.outputs[0],m1.inputs[0]); L_(A_.outputs[0],m1.inputs[1]); L_(E_.outputs[0],m1.inputs[2]); L_(mr.outputs[0],m1b.inputs[0]); L_(A2.outputs[0],m1b.inputs[1]); L_(E2.outputs[0],m1b.inputs[2]); L_(wr.outputs[0],m3.inputs[0]); L_(m1.outputs[0],m3.inputs[1]); L_(m1b.outputs[0],m3.inputs[2])
    L_(lp.outputs['Is Camera Ray'],m2.inputs[0]); L_(U.outputs[0],m2.inputs[1]); L_(m3.outputs[0],m2.inputs[2]); L_(m2.outputs[0],T.nodes['World Output'].inputs[0]); U.inputs[1].default_value=.75
    def amb(c_): U.inputs[0].default_value=(*[.55+.45*x for x in lin(c_)],1)
    def wipe(cen2,edge2,R_,u_):        # a second colour spreads out from behind the phone, R_ picture-widths wide; u_ says how far the light in the room has changed
        A2.inputs[0].default_value=(*lin(cen2),1); E2.inputs[0].default_value=(*lin(edge2),1); wr.inputs[1].default_value=R_-.05; wr.inputs[2].default_value=R_+.05; amb(lerp3(cen,cen2,u_))
    A_.inputs[0].default_value=(*lin(cen),1); E_.inputs[0].default_value=(*lin(edge),1); amb(cen); light('key','AREA',(1,1,1),12000,40,(-26,-40,44),(0,0,8),14); light('fill','AREA',(1,1,1),4000,50,(40,-30,10),(0,0,8),10); light('rim','AREA',(1,1,1),14000,40,(34,46,42),(0,0,8),10); return wipe
def toys(spec,c,at,seed=1):        # a few shiny shapes floating round the edges of the picture: (kind, column, row, how far, size, colour)
    r_=random.Random(seed); out=[]
    for i,(kind,px,py,D,s_,rgb) in enumerate(spec):
        if kind=='s': bpy.ops.mesh.primitive_uv_sphere_add(segments=64,ring_count=32,radius=s_)
        elif kind=='t': bpy.ops.mesh.primitive_torus_add(major_radius=s_,minor_radius=s_*.38,major_segments=64,minor_segments=24)
        else: bpy.ops.mesh.primitive_cube_add(size=s_*1.6)
        q=bpy.context.object; [setattr(pl,'use_smooth',True) for pl in q.data.polygons]
        if kind=='c': b=q.modifiers.new('b','BEVEL'); b.width=s_*.3; b.segments=8
        q.data.materials.append(mat('toy%d'%i,lin(rgb),.22,0,coat=.6)); out.append((q,atpx(c,at,px,py,D),r_.uniform(0,6.28),V((r_.uniform(-1,1),r_.uniform(-1,1),r_.uniform(-1,1)))))
    def move(t):
        for q,p,ph,ax in out: q.location=p+V((0,0,.8*math.sin(t*1.1+ph))); q.rotation_euler=tuple(ax*(t*.6+ph))
    return move
CORAL=((255,84,56),(224,28,56)); BLU=((44,104,255),(22,40,206)); VIO=((128,62,255),(70,18,188)); SUN=((255,214,10),(255,156,0)); SKY=((84,182,255),(34,116,238)); WARM=((255,140,22),(240,78,10)); COOL=((60,172,255),(22,98,232)); PINK=(255,56,150); WHT=(255,255,255); YEL=(255,210,0); GRN=(60,230,110); PY=740
def back(x): x=min(1,max(0,x)); return 1+2.2*(x-1)**3+1.2*(x-1)**2        # arrives, goes a little past, comes back
# second version (1 Jan, 13:00: "more amazing"): things happen in every scene, the camera goes in close, fast things blur
c01=lambda x: min(1,max(0,x))
def sm(q): [setattr(pl,'use_smooth',True) for pl in q.data.polygons]; return q
def pop(t,t0,d=.3): return back((t-t0)/d) if t>t0 else 0.0
_pq=[None]
def look2(p,at,lens,fo=None,fn=2.8):        # the camera, turned with numbers that never jump from one frame to the next, so that its own movement can blur
    cam.rotation_mode='QUATERNION'; q=(V(at)-V(p)).to_track_quat('-Z','Y')
    if _pq[0] is not None and _pq[0].dot(q)<0: q=Q((-q.w,-q.x,-q.y,-q.z))
    _pq[0]=q.copy(); cam.location=p; cam.rotation_quaternion=q; cam.data.lens=lens; cam.data.dof.use_dof=fo is not None; cam.data.dof.focus_distance=fo or 10; cam.data.dof.aperture_fstop=fn
def confetti(n,seed,cols):        # paper bits thrown up and toward the camera from one place, slowing, turning and falling
    rr=np.random.default_rng(seed); ms=[mat('cf%d'%i,lin(c_),.4,0,lin(c_),.3) for i,c_ in enumerate(cols)]; L_=[]
    for i in range(n):
        bpy.ops.mesh.primitive_cube_add(size=1); q=bpy.context.object; q.data.materials.append(ms[i%len(ms)]); d_=rr.normal(size=3); d_[1]=-abs(d_[1])*.6-.15; d_[2]=abs(d_[2])*.8+.45; d_=d_/np.linalg.norm(d_); L_.append((q,V(d_.tolist())*float(rr.uniform(20,50)),V(rr.uniform(-9,9,3).tolist()),float(rr.uniform(.5,.95))))
    def go(t,t0,org):
        u=t-t0
        for q,v,sp_,sz in L_:
            if u<=0: q.scale=(.0001,)*3; q.location=org; continue
            k=(1-math.exp(-1.7*u))/1.7; q.location=org+v*k+V((0,0,-7*u*u)); q.scale=(sz*1.15,sz*.6,.03); q.rotation_euler=tuple(sp_*u)
    return go
def gamepad():        # a plain game controller, nobody's make: body, two grips, a cross, four buttons, two sticks
    g=obj('pad',None); wh=mat('padw',lin((246,246,250)),.3,0,coat=.5); dk=mat('padd',(.02,.02,.025),.35,coat=.3); slab('padb',8.6,4.6,1.5,2.0,wh,.25,g,0)
    for sx in (-1,1):
        bpy.ops.mesh.primitive_uv_sphere_add(segments=48,ring_count=24,radius=1.7,location=(sx*3.1,-1.9,0)); q=sm(bpy.context.object); q.scale=(1,1.35,.78); q.data.materials.append(wh); q.parent=g
        bpy.ops.mesh.primitive_cylinder_add(vertices=48,radius=.5,depth=.7,location=(sx*1.25,-1.0,.9)); q=bpy.context.object; q.data.materials.append(dk); q.parent=g
        bpy.ops.mesh.primitive_uv_sphere_add(segments=32,ring_count=16,radius=.72,location=(sx*1.25,-1.0,1.3)); q=sm(bpy.context.object); q.scale=(1,1,.42); q.data.materials.append(dk); q.parent=g
    for w_,h_ in ((1.7,.55),(.55,1.7)): q=slab('dp',w_,h_,.4,.12,dk,.04,g,.85); q.location.x=-2.6; q.location.y=.65
    for dx,dy,c_ in ((.78,0,(255,70,60)),(-.78,0,(60,140,255)),(0,.78,(255,210,0)),(0,-.78,(60,220,110))):
        bpy.ops.mesh.primitive_cylinder_add(vertices=40,radius=.42,depth=.4,location=(2.6+dx,.65+dy,.85)); q=bpy.context.object; q.data.materials.append(mat('pb',lin(c_),.3,0,lin(c_),.3,coat=.5)); b=q.modifiers.new('b','BEVEL'); b.width=.08; b.segments=3; q.parent=g
    return g
def tower():        # a plain gaming PC seen from its glass side: three lit fans and a lit bar
    g=obj('pc',None); dk=mat('pcd',(.014,.015,.02),.3,0,coat=.6); bpy.ops.mesh.primitive_cube_add(size=1); q=bpy.context.object; q.scale=(7.2,3.6,8.8); b=q.modifiers.new('b','BEVEL'); b.width=.35; b.segments=5; q.data.materials.append(dk); q.parent=g
    q=slab('pcp',6.3,7.9,.1,.45,mat('pcg',(.045,.047,.06),.08,0,coat=1),.02,g,0); q.rotation_euler=(rad(90),0,0); q.location=(0,-1.84,0)
    for x,z,c_ in ((1.75,2.3,(255,56,150)),(1.75,-.55,(60,200,255)),(-1.55,2.3,(110,255,96))):
        bpy.ops.mesh.primitive_torus_add(major_radius=1.1,minor_radius=.17,major_segments=64,minor_segments=16,location=(x,-1.98,z)); q=sm(bpy.context.object); q.rotation_euler=(rad(90),0,0); q.data.materials.append(emi('fan',lin(c_),7)); q.parent=g
        bpy.ops.mesh.primitive_cylinder_add(vertices=48,radius=.32,depth=.12,location=(x,-1.95,z)); q=bpy.context.object; q.rotation_euler=(rad(90),0,0); q.data.materials.append(dk); q.parent=g
    q=slab('pcbar',4.9,.42,.1,.2,emi('bar',lin((255,255,255)),6),.02,g,0); q.rotation_euler=(rad(90),0,0); q.location=(0,-1.95,-2.75); return g
if PART=='B1':        # a game controller, then a gaming PC, each knocked out of the picture; then the phone lands with the game on it, and paper flies
    e,m,t0=phone(); candy(*CORAL); Pc=V((0,0,10.5)); pad=gamepad(); pc=tower(); cf=confetti(170,3,(YEL,WHT,(60,200,255),GRN,PINK)); mv=toys((('t',150,270,84,3.2,YEL),('s',965,1500,70,2.8,WHT),('s',905,190,98,2.2,YEL),('c',80,1490,60,2.6,YEL)),V((0,-47,11.5)),(0,0,aim(Pc.z,47,PY)))
    def step(f,t):
        hk(t0,'c',f,270); P_(m).inputs['Emission Strength'].default_value=1.1; mv(t)
        a_=pop(t,-.2); u=max(0,t-.85); pad.location=Pc+V((-52*u,10*u,14*u-26*u*u+.4*math.sin(t*3))); pad.scale=(max(.0001,1.5*a_*max(0,1-1.5*u)),)*3; pad.rotation_euler=(rad(80)+6*u,7*u,rad(-7)+10*u)
        a_=pop(t,1.0); u=max(0,t-1.9); pc.location=Pc+V((52*u,12*u,12*u-26*u*u+.4*math.sin(t*3+1))); pc.scale=(max(.0001,1.38*a_*max(0,1-1.5*u)),)*3; pc.rotation_euler=(5*u,6*u,rad(-26)-9*u)
        u=c01((t-1.95)/.55); k=1-(1-u)**3; w_=(1-u)**2; s_=(1+.10*math.sin(math.pi*c01((t-2.5)/.25))) if t>1.95 else .0001; e.scale=(s_,)*3
        stand(e,(Pc+V((9,70,24))).lerp(Pc,k)+V((0,0,.3*math.sin(t*1.4))),-8+540*w_+kf(t,(2.5,0),(3.6,5)),2-40*w_,-3+200*w_); cf(t,2.5,Pc+V((0,3,0)))
        d=kf(t,(0,47),(2.42,47),(2.6,44.5),(3.6,43.5)); c=V((0,-d,11.5))+(handshake(t,.55*math.exp(-(t-2.5)*6),8) if t>=2.5 else V((0,0,0))); look2(c,(0,0,aim(Pc.z,d,PY)),50,d,2.8)
if PART=='B2':        # close on the game from the side; then back: a giant 120 drops in over the phone and the game's frames race round it
    e,m,t0=phone(); candy(*BLU); Pc=V((0,0,9.5)); cm,ct=screenmat('card'); P_(cm).inputs['Emission Strength'].default_value=1.1; wb=mat('cardw',(1,1,1),.5,0,(1,1,1),.9); cards=[]; NC=12; RR=13.5; TA=rad(19)
    for i in range(NC):
        q=obj('cd%d'%i,None); cards.append((q,i))
        for z_,mm,sx,sy in ((.035,cm,1,1),(-.035,cm,1,1),(0,wb,1.07,1.16)): bpy.ops.mesh.primitive_plane_add(size=1); w_=bpy.context.object; w_.data.materials.append(mm); w_.scale=(sx,sy,1); w_.location=(0,0,z_); w_.parent=q
    num=text3('0',9.6,2.0,mat('num',lin(YEL),.22,0,lin(YEL),.3,coat=.6),.16); NB=V((0,6,14.6)); mv=toys((('t',965,1500,40,1.9,YEL),('s',85,1480,64,2.6,PINK),('s',975,150,98,1.8,PINK)),V((0,-52,11)),(0,0,aim(Pc.z,52,PY)))
    def step(f,t):
        hk(t0,'c',f+30,270); hk(ct,'c',f+30,270); P_(m).inputs['Emission Strength'].default_value=1.1; mv(t); a_=rad(kf(t,(0,36),(1.8,22),(2.45,0),(4.8,-6))); d=kf(t,(0,28),(1.8,31),(2.45,52),(4.8,54)); c=V((math.sin(a_)*d,-math.cos(a_)*d,Pc.z+kf(t,(0,-4.0),(1.8,-3.0),(2.45,1.5))))
        look2(c,(0,0,aim(Pc.z,d,kf(t,(0,770),(1.8,765),(2.45,PY)))),50,(c-Pc).length,2.8); stand(e,Pc+V((0,0,.25*math.sin(t*1.5))),kf(t,(0,-6),(4.8,-4)),kf(t,(0,3),(4.8,-3)))
        k=back((t-2.2)/.42) if t>2.2 else 0; sq=math.sin(math.pi*c01((t-2.58)/.22)); num.data.body=str(int(round(120*c01((t-2.2)/.5)))); num.location=NB+V((0,0,24*(1-k))); num.scale=((1+.10*sq),(1-.16*sq),1) if t>2.2 else (.0001,)*3; num.rotation_euler=(rad(90),0,rad(kf(t,(2.6,-5),(4.8,5))))
        for q,i in cards:
            g=back((t-2.3)/.5) if t>2.3 else 0; th=6.283*.2*(t-2.0)+6.283*i/NC; R_=RR*(.55+.45*g); q.location=Pc+V((R_*math.sin(th),-R_*math.cos(th)*math.cos(TA),-R_*math.cos(th)*math.sin(TA))); sc=max(.0001,g); q.scale=(5.0*sc,2.25*sc,1); q.rotation_euler=(rad(90),0,th)
if PART=='B3':        # the phone turns its back and lifts away; its chip comes out; the camera goes right in while 23 of its 100 cells light, then back out
    e,m,t0=phone(); candy(*VIO); Pc=V((0,0,9.5)); c0=V((0,-47,10.5)); at0=V((0,0,aim(Pc.z,47,PY))); mv=toys((('s',110,250,92,2.6,PINK),('t',985,1500,46,1.9,YEL),('s',70,1520,60,2.2,GRN)),c0,at0); Pup=atpx(c0,at0,540,395,60); Hc=atpx(c0,at0,540,835,41); SC=.80; ch=obj('chip',None)
    slab('chb',10,10,.6,.9,mat('chb',(.015,.016,.022),.3,0,coat=.6),.12,ch,0); slab('chr',10,10,.26,.9,mat('chr',lin((255,190,60)),.3,.7,coat=.5),.06,ch,.36,((9.1,9.1,.55),)); dk=mat('celld',(.05,.05,.07),.35,.3); lt=mat('celll',(.02,.03,.02),.3,0,lin((70,255,90)),9); cells=[]
    for j in range(10):
        for i in range(10): bpy.ops.mesh.primitive_cube_add(size=1,location=((i-4.5)*.88,(j-4.5)*.88,.40)); q=bpy.context.object; q.scale=(.74,.74,.16); b=q.modifiers.new('b','BEVEL'); b.width=.05; b.segments=2; q.data.materials.append(dk); q.parent=ch; cells.append(q)
    def step(f,t):
        hk(t0,'c',f+60,270); P_(m).inputs['Emission Strength'].default_value=1.1; mv(t); u0=ease((t-.55)/.65); P=Pc.lerp(Pup,ease((t-.8)/.9)); stand(e,P,180*u0,-6*u0); u=ease((t-1.15)/.85); st=P+V((0,-.7,0)); w2=math.sin(math.pi*u)
        ch.location=st.lerp(Hc,u)+V((3.5*w2,-5*w2,0)); sc=(.25+(SC-.25)*u)*c01((t-1.1)/.12); ch.scale=(max(.0001,sc),)*3; ch.rotation_euler=(rad(90-10*u),0,rad(360*(1-u)**2+kf(t,(4.4,0),(5.8,9)))); k=int(round(23*c01((t-2.45)/1.2)))
        for i_,q in enumerate(cells): lit=i_<k; q.material_slots[0].material=lt if lit else dk; q.scale=(.74,.74,.16*(1+1.8*math.exp(-max(0,t-2.45-1.2*i_/23)*9)) if lit else .16)
        g=ease((t-2.0)/.45)-ease((t-3.75)/.45); la=V((Hc.x+kf(t,(2.3,-2.5),(3.7,1.7)),Hc.y,Hc.z-2.85)); cm_=la+V((-.6,-9.5,-1.3)); c=c0.lerp(cm_,g)+V((kf(t,(0,1.2),(5.8,-1.2))*(1-g),0,0)); look2(c,at0.lerp(la,g),50,(cm_-la).length if g>.5 else ((c-Hc).length if t>1.7 else (c-P).length),2.2 if g>.5 else 2.8)
if PART=='B4':        # the clock's marks race round: twenty minutes gone; then a cool wave goes out from the phone, and once more
    e,m,t0=phone(); wipe=candy(*WARM); Pc=V((0,0,9.5)); wm=emi('tick',(1,1,1),3.0); dm=mat('tickd',(.02,.02,.03),.5); ticks=[]; NT=60; RR=9.9; TW=2.2; TE=4.3; rr=np.random.default_rng(5)
    for i in range(NT):
        a_=rad(90-360*i/NT); bpy.ops.mesh.primitive_cube_add(size=1,location=(RR*math.cos(a_),0,Pc.z+RR*math.sin(a_))); q=bpy.context.object; q.scale=(.26,.2,1.0 if i%5 else 1.6); q.rotation_euler=(0,rad(90)-a_,0); q.data.materials.append(dm); ticks.append(q)
    rip=[]; wg=emi('rip',(1,1,1),2.2)
    for i in range(2): bpy.ops.mesh.primitive_torus_add(major_radius=1,minor_radius=.018,major_segments=160,minor_segments=8); q=sm(bpy.context.object); q.rotation_euler=(rad(90),0,0); q.data.materials.append(wg); rip.append(q)
    sp=[]
    while len(sp)<44:
        x,z=float(rr.uniform(-10.5,10.5)),float(rr.uniform(-15,15))
        if abs(x)<9 and abs(z)<4.8: continue
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1,radius=1); q=bpy.context.object; q.data.materials.append(wg); sp.append((q,Pc+V((x,float(rr.uniform(-5,7)),z)),float(rr.uniform(0,.45)),float(rr.uniform(.3,.75))))
    def step(f,t):
        hk(t0,'d',f,144); P_(m).inputs['Emission Strength'].default_value=1.1; k=c01((t-.35)/1.35); u=ease((t-TW)/.6); wipe(*COOL,-.1+2.3*u,u)
        for i,q in enumerate(ticks): q.material_slots[0].material=wm if i<k*NT else dm
        for q,T0 in zip(rip,(TW,TE)): v=c01((t-T0)/.75); r_=3+42*v; q.location=Pc+V((0,1.2,0)); q.scale=(r_,r_,1) if 0<v<1 else (.0001,)*3
        for q,p_,dl,sz in sp: v=c01((t-TW-dl)/.6); v2=c01((t-TE-dl*.6)/.55); q.location=p_+V((0,0,.9*(v+v2))); q.scale=(max(.0001,sz*max(math.sin(math.pi*v),math.sin(math.pi*v2))),)*3; q.rotation_euler=(t*2,t*1.3,0)
        b_=1+.07*math.sin(math.pi*c01((t-TW)/.3))+.07*math.sin(math.pi*c01((t-TE)/.3)); e.scale=(b_,)*3; stand(e,Pc,kf(t,(0,-7),(5.6,7)),0); d=kf(t,(0,31),(.35,31),(1.05,58),(5.6,55)); c=V((0,-d,Pc.z+1)); look2(c,(0,0,aim(Pc.z,d,700)),50,(c-Pc).length,4.0)
if PART=='B5':        # close on the phone as the game's files burst out of it; up to a white cloud that takes them in; its gold lock snaps shut; back down to the phone, left free
    e,m,t0=phone(); candy(*SKY); c0=V((0,-50,9.0)); at0=V((0,0,aim(8.0,50,880))); Pc=V((0,0,8.0)); CP=atpx(c0,at0,540,390,52); K=.78; wh=mat('cloud',(1,1,1),.95,0,(1,1,1),.35); TL=4.3; TN=4.95; cl=[]
    for x,z,r in((-5.2,-.6,3.6),(-1.8,1.4,4.6),(2.6,.9,4.2),(6.0,-.8,3.2),(.4,-1.6,4.4),(-3.4,-1.9,3.3),(3.6,-1.9,3.4)):
        bpy.ops.mesh.primitive_uv_sphere_add(segments=64,ring_count=32,radius=r*K); q=sm(bpy.context.object); q.data.materials.append(wh); cl.append((q,V((x*K,rnd.uniform(-.4,.4),z*K))))
    gd=mat('gold',lin((255,190,40)),.25,0,lin((255,170,20)),.35,coat=.8); lb=slab('lockb',3.0,2.4,.9,.45,gd,.1); lb.rotation_euler=(rad(90),0,0); lb.location=CP+V((0,-4.3,-1.0)); LS=CP+V((0,-4.3,.4)); bpy.ops.mesh.primitive_torus_add(major_radius=.9,minor_radius=.23,major_segments=48,minor_segments=16); sh_=sm(bpy.context.object); sh_.rotation_euler=(rad(90),0,0); sh_.data.materials.append(gd)
    bs=[]; wg=emi('spk',(1,1,1),2.5)
    for i in range(10): bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1,radius=1); q=bpy.context.object; q.data.materials.append(wg); bs.append(q)
    N=40; CM=[mat('f%d'%i_,lin(c_),.3,0,lin(c_),.3,coat=.5) for i_,c_ in enumerate(((255,70,50),YEL,GRN,WHT,PINK,(140,70,255)))]; cu=[]; rr=np.random.default_rng(9)
    for i in range(N):
        bpy.ops.mesh.primitive_cube_add(size=1); q=bpy.context.object; q.data.materials.append(CM[i%6]); b=q.modifiers.new('b','BEVEL'); b.width=.16; b.segments=4
        cu.append((q,Pc+V((float(rr.uniform(-5.5,5.5)),-1.0,float(rr.uniform(-2.2,2.2)))),CP+V((float(rr.uniform(-2,2)),-.6,float(rr.uniform(-1.2,.4)))),.12+2.5*i/N,float(rr.uniform(1.1,1.8)),V(rr.uniform(-3,3,3).tolist()),float(rr.choice([-1,1])*rr.uniform(3,7))))
    def step(f,t):
        hk(t0,'e',f,220); P_(m).inputs['Emission Strength'].default_value=1.1; b_=1+.06*math.sin(math.pi*c01((t-TN-.45)/.3)); e.scale=(b_,)*3; stand(e,Pc+V((0,0,.4*math.sin(t*1.6))),kf(t,(0,10),(6.4,-8)),6)
        for q,st,en,s0,sz_,sp_,sd in cu:
            u=ease((t-s0)/1.55); w2=math.sin(math.pi*u); q.location=st.lerp(en,u)+V((sd*w2,-3*w2,0)); q.scale=(max(.0001,sz_*min(1,u*7)*(1-u**5)),)*3; q.rotation_euler=tuple(sp_*(t*.8+1))
        pu=1+.05*math.sin(math.pi*c01((t-TL)/.3))
        for q,o_ in cl: q.location=CP+o_*pu; q.scale=(pu,)*3
        v=c01((t-TL)/.24); sh_.location=LS+V((0,0,.85*(1-back(v))))
        for i,q in enumerate(bs): a_=6.283*i/10; r_=1.9+5.5*c01((t-TL)/.45); q.location=LS+V((r_*math.cos(a_),-.6,r_*math.sin(a_)-.7)); q.scale=(max(.0001,.38*math.sin(math.pi*c01((t-TL)/.5))),)*3
        g1=ease((t-.8)/1.3); g3=ease((t-TN)/.7); cc=V((-5,-27,Pc.z-2)); ce=V((3,-33,Pc.z+1)); c=cc.lerp(c0,g1).lerp(ce,g3); at=V((0,0,aim(Pc.z,27,770))).lerp(at0,g1).lerp(V((0,0,aim(Pc.z,33,760))),g3); look2(c,at,50,(c-Pc).length,4.0)
if PART=='B6':        # the phone flies toward you, turning once, and lands; paper flies; then it lifts away to the top and leaves room for the two videos
    e,m,t0=phone(); candy(*SUN); cf=confetti(220,7,((255,70,50),(44,104,255),WHT,GRN,PINK)); TB=2.3; mv=toys((('s',120,250,90,3.0,(255,70,50)),('t',960,1500,44,2.0,(44,104,255)),('c',70,1500,66,2.8,(44,104,255)),('s',960,200,96,2.4,WHT)),V((0,-46,11.5)),(0,0,aim(10.5,46,PY)))
    def step(f,t):
        hk(t0,'e',f,220); P_(m).inputs['Emission Strength'].default_value=1.1; mv(t); up=ease((t-2.9)/.8); u=c01(t/1.5); k=1-(1-u)**3; P=V((6*(1-k),60*(1-k)+up*16,10.5+10*(1-k)+.35*math.sin(t*1.5)+up*6.4))
        stand(e,P,-8+360*(1-k)+kf(t,(1.5,0),(7.2,14)),3-20*(1-k),-10*(1-k)); s_=1+.08*math.sin(math.pi*c01((t-1.5)/.25))+.06*math.sin(math.pi*c01((t-TB)/.25)); e.scale=(s_,)*3; cf(t,TB,V((0,4,10.5)))
        d=kf(t,(0,46),(1.5,44),(7.2,42)); c=V((0,-d,11.5)); look2(c,(0,0,aim(10.5,d,PY)),50,(c-P).length,2.8)
if PART in ('LA','LB','LC'):        # 1 Jan, 14:20: "not cartoon, professional": three grown-up looks of one shot, for Andrew to choose from by eye
    e,m,t0=phone(); Pc=V((0,0,9.0)); B=S.world.node_tree.nodes['Background']; FL=[o_ for o_ in C.objects if o_.type=='MESH' and len(o_.data.materials) and o_.data.materials[0]==fl][0]
    if PART=='LA':        # a black studio: dark glass floor, clean white light, one warm edge
        B.inputs[0].default_value=(.02,.02,.025,1); B.inputs[1].default_value=.03; light('key','AREA',(1,1,1),9000,36,(-30,-34,40),(0,0,7),12); light('rim','AREA',(1,.60,.30),30000,44,(30,34,22),(0,0,7),10); light('rim2','AREA',(.8,.88,1),16000,30,(-34,30,14),(0,0,7),6); backdrop((.55,.5,.48),.30,120,160)
    if PART=='LB':        # a white studio: no horizon, a soft shadow under the phone, the phone in its own colours
        FL.is_shadow_catcher=True; T=S.world.node_tree; N_=T.nodes.new; L_=T.links.new; A_,E_=N_('ShaderNodeBackground'),N_('ShaderNodeBackground'); A_.inputs[0].default_value=(.92,.93,.95,1); E_.inputs[0].default_value=(.62,.64,.68,1); tc=N_('ShaderNodeTexCoord'); sb=N_('ShaderNodeVectorMath'); sb.operation='SUBTRACT'; sb.inputs[1].default_value=(.5,.62,0); ml=N_('ShaderNodeVectorMath'); ml.operation='MULTIPLY'; ml.inputs[1].default_value=(1,H/W,0)
        ln=N_('ShaderNodeVectorMath'); ln.operation='LENGTH'; mr=N_('ShaderNodeMapRange'); mr.interpolation_type='SMOOTHSTEP'; mr.inputs[1].default_value=.15; mr.inputs[2].default_value=1.25; m1,m2=N_('ShaderNodeMixShader'),N_('ShaderNodeMixShader'); lp=N_('ShaderNodeLightPath'); L_(tc.outputs['Window'],sb.inputs[0]); L_(sb.outputs['Vector'],ml.inputs[0]); L_(ml.outputs['Vector'],ln.inputs[0]); L_(ln.outputs['Value'],mr.inputs[0])
        L_(mr.outputs[0],m1.inputs[0]); L_(A_.outputs[0],m1.inputs[1]); L_(E_.outputs[0],m1.inputs[2]); L_(lp.outputs['Is Camera Ray'],m2.inputs[0]); L_(B.outputs[0],m2.inputs[1]); L_(m1.outputs[0],m2.inputs[2]); L_(m2.outputs[0],T.nodes['World Output'].inputs[0]); B.inputs[0].default_value=(1,1,1,1); B.inputs[1].default_value=.55
        light('key','AREA',(1,1,1),16000,60,(-24,-30,52),(0,0,6),40); light('fill','AREA',(1,1,1),5000,50,(40,-30,14),(0,0,8),14); light('rim','AREA',(1,1,1),12000,40,(30,40,36),(0,0,8),10)
    if PART=='LC':        # black, with two coloured edges, the way gaming gear is shown
        B.inputs[0].default_value=(.02,.015,.03,1); B.inputs[1].default_value=.03; light('key','AREA',(1,1,1),5000,36,(-10,-40,36),(0,0,7),12); light('rim','AREA',(1,.08,.55),42000,44,(-34,30,20),(0,0,7),10); light('rim2','AREA',(.05,.75,1),42000,44,(34,30,20),(0,0,7),10); backdrop((.35,.12,.6),.35,120,160)
    def step(f,t): hk(t0,'c',40,270); P_(m).inputs['Emission Strength'].default_value=1.0 if PART=='LB' else 1.3; stand(e,Pc,-24,-6,-5); c=V((7,-40,12.5)); look(c,(0,0,aim(Pc.z,40,760)),50,(c-Pc).length,2.8)
# third version (1 Jan, 15:16: Andrew chose look A, the black studio): nothing toy-like; a dark glass floor, clean white light, one warm edge, amber as the one colour
AMB=(255,176,80)
def black():
    B=S.world.node_tree.nodes['Background']; B.inputs[0].default_value=(.02,.02,.025,1); B.inputs[1].default_value=.03; mrf=[n_ for n_ in fl.node_tree.nodes if n_.type=='MAP_RANGE'][0]; mrf.inputs[3].default_value=.06; mrf.inputs[4].default_value=.20
    K_=light('key','AREA',(1,1,1),9000,36,(-30,-34,40),(0,0,7),12); R1=light('rim','AREA',(1,.60,.30),90000,70,(62,60,28),(0,0,7),16); R2=light('rim2','AREA',(.8,.88,1),48000,50,(-62,60,28),(0,0,7),10); bg,bk=backdrop((.55,.5,.48),.30,120,160); return K_,R1,R2,bg          # the two edge lights stand far out to the sides, so their mirror images in the floor fall outside the picture
def phone2(clear=False):        # the phone with its side buttons, which the close shots see
    e,m,t0=phone(clear); tb=mat('tib',(.32,.31,.30),.34,1)
    for x,y,w_ in ((2.6,3.92,1.9),(3.3,-3.92,1.15),(1.75,-3.92,1.15),(5.1,-3.92,.62)): q=slab('btn',w_,.36,.12,.14,tb,.03,e,0); q.rotation_euler=(rad(90),0,0); q.location=(x,y,0)
    return e,m,t0
def tube(n,pts,m,bev=.12,cyclic=True,parent=None):        # a line of light: a thin pipe through these points (in XY)
    cu=bpy.data.curves.new(n,'CURVE'); cu.dimensions='3D'; sp=cu.splines.new('POLY'); sp.points.add(len(pts)-1); sp.use_cyclic_u=cyclic; [setattr(q,'co',(p_[0],p_[1],0,1)) for q,p_ in zip(sp.points,pts)]; cu.bevel_depth=bev; cu.bevel_resolution=4; cu.use_fill_caps=True; cu.twist_mode='Z_UP'; o=obj(n,cu,parent); cu.materials.append(m); return o
def cloudline(circles,base,o=(.3,.2),n=240):        # the outline of a cloud: the outer edge of these circles, cut flat underneath
    out=[]
    for i in range(n):
        a_=2*math.pi*i/n; dx,dy=math.cos(a_),math.sin(a_); far=0
        for cx,cy,r in circles:
            b_=(cx-o[0])*dx+(cy-o[1])*dy; dc=b_*b_-((cx-o[0])**2+(cy-o[1])**2-r*r)
            if dc>=0: far=max(far,b_+math.sqrt(dc))
        if dy<0: far=min(far,(base-o[1])/dy)
        out.append((o[0]+far*dx,o[1]+far*dy))
    return out
TA_,TB_=(0,1.3) if PART in('K1A','K1B') else (-.6,NF/FPS+.6)          # the 60-second version holds these two close shots longer (K9A, K9B); there the movement is still going at both ends of the shot
if PART in('K1A','K9A'):        # right up against the camera lenses on the phone's back; a strip of light goes across them
    e,m,t0=phone2(); K_,R1,R2,bg=black(); Pc=V((0,0,9.0)); sw=light('sweep','AREA',(1,1,1),2400,12,(0,-14,16),(5.5,0,9),1.8)
    def step(f,t):
        hk(t0,'c',0,270); P_(m).inputs['Emission Strength'].default_value=0; stand(e,Pc,180+kf(t,(TA_,-9),(TB_,5)),kf(t,(TA_,4),(TB_,-2)),0); sw.location=V((kf(t,(TA_,-5),(TB_,17)),-12,Pc.z+7)); sw.rotation_euler=(V(sw.location)-V((5.5,0,Pc.z))).to_track_quat('Z','Y').to_euler()
        c=V((kf(t,(TA_,7.6),(TB_,5.2)),-kf(t,(TA_,17.5),(TB_,13.5)),Pc.z+kf(t,(TA_,1.8),(TB_,.3)))); look2(c,(5.7,0,Pc.z+.1),50,(c-V((5.7,-.6,Pc.z))).length,3.5)
if PART in('K1B','K9B'):        # along the titanium edge, close, the glass still dark; the warm light runs down it
    e,m,t0=phone2(); K_,R1,R2,bg=black(); Pc=V((0,0,9.0)); R1.data.energy=30000; R1.data.size=44; light('soft','AREA',(1,1,1),1500,22,(-42,-13,7),(0,0,Pc.z+3),9)
    def step(f,t):
        hk(t0,'c',0,270); P_(m).inputs['Emission Strength'].default_value=0; stand(e,Pc,kf(t,(TA_,-5),(TB_,3)),-8,0); R1.location=V((kf(t,(TA_,36),(TB_,-6)),30,26)); R1.rotation_euler=(V(R1.location)-V((0,0,Pc.z+3))).to_track_quat('Z','Y').to_euler()
        c=V((kf(t,(TA_,13.8),(TB_,11.2)),-4.4,Pc.z+5.7)); look2(c,(kf(t,(TA_,1.8),(TB_,-.8)),-.3,Pc.z+3.9),50,(c-V((6.4,-.4,Pc.z+3.9))).length,2.8)
if PART=='K1C':        # it turns to face us and its screen wakes with the game on it
    e,m,t0=phone2(); K_,R1,R2,bg=black(); Pc=V((0,0,9.0))
    def step(f,t):
        hk(t0,'c',f,270); u=1-(1-c01(t/.6))**3; P_(m).inputs['Emission Strength'].default_value=1.25*ease((t-.12)/.35); stand(e,Pc+V((0,0,.25*math.sin(t*1.4))),80*(1-u)-8*u+kf(t,(.6,0),(2.4,6)),-6*u,-14*(1-u)-3*u); K_.data.energy=9000*(1+.8*math.sin(math.pi*c01((t-.12)/.4)))
        d=kf(t,(0,27),(.6,41),(2.4,38)); c=V((kf(t,(0,8),(.6,5),(2.4,2)),-d,12.0)); look2(c,(0,0,aim(Pc.z,d,760)),50,(c-Pc).length,2.8)
if PART=='K2':        # close along the screen from the side; then back, and streaks of light race past behind the phone
    e,m,t0=phone2(); K_,R1,R2,bg=black(); Pc=V((0,0,9.0)); rr=np.random.default_rng(3); ws=emi('stw',(1,1,1),9); am=emi('sta',lin(AMB),9); st=[]
    for i in range(46): bpy.ops.mesh.primitive_cube_add(size=1); q=bpy.context.object; q.data.materials.append(am if i%4==0 else ws); st.append((q,float(rr.uniform(-70,70)),float(rr.uniform(10,46)),float(rr.uniform(1.2,24)),float(rr.uniform(70,150)),float(rr.uniform(5,16))))
    def step(f,t):
        hk(t0,'c',f+30,270); P_(m).inputs['Emission Strength'].default_value=1.25; a_=rad(kf(t,(0,36),(1.8,22),(2.45,4),(4.8,-4))); d=kf(t,(0,28),(1.8,31),(2.45,44),(4.8,41)); c=V((math.sin(a_)*d,-math.cos(a_)*d,Pc.z+kf(t,(0,-3.5),(1.8,-2.5),(2.45,3.0))))
        look2(c,(0,0,aim(Pc.z,d,kf(t,(0,770),(1.8,765),(2.45,760)))),50,(c-Pc).length,2.8); stand(e,Pc+V((0,0,.25*math.sin(t*1.5))),kf(t,(0,-6),(4.8,-10)),kf(t,(0,3),(4.8,-4)),-4); g=ease((t-2.1)/.4)
        for q,x0,y,z,v,ln_ in st: q.location=(((x0-v*(t-2.1)+70)%140)-70,y,z); q.scale=(ln_,.05*g+.0001,.05*g+.0001)
if PART=='K3':        # the phone turns its back and lifts away; its chip comes out; the camera goes right in while 23 of its 100 cells light, then back out
    e,m,t0=phone2(); K_,R1,R2,bg=black(); Pc=V((0,0,9.5)); c0=V((0,-47,10.5)); at0=V((0,0,aim(Pc.z,47,PY))); Pup=atpx(c0,at0,540,395,60); Hc=atpx(c0,at0,540,850,41); SC=.90; ch=obj('chip',None)
    slab('chb',10,10,.6,.9,mat('chb',(.012,.013,.016),.28,0,coat=.7),.12,ch,0); slab('chr',10,10,.26,.9,mat('chr',(.83,.62,.32),.28,1),.06,ch,.36,((9.3,9.3,.6),)); dk=mat('celld',(.035,.036,.042),.3,.5); lt=mat('celll',(.02,.02,.02),.3,0,lin((255,160,50)),9); cells=[]
    for j in range(10):
        for i in range(10): bpy.ops.mesh.primitive_cube_add(size=1,location=((i-4.5)*.88,(j-4.5)*.88,.40)); q=bpy.context.object; q.scale=(.76,.76,.16); b=q.modifiers.new('b','BEVEL'); b.width=.04; b.segments=2; q.data.materials.append(dk); q.parent=ch; cells.append(q)
    def step(f,t):
        hk(t0,'c',f+60,270); P_(m).inputs['Emission Strength'].default_value=1.25; u0=ease((t-.55)/.65); P=Pc.lerp(Pup,ease((t-.8)/.9)); stand(e,P,180*u0,-6*u0); u=ease((t-1.15)/.85); st=P+V((0,-.7,0)); w2=math.sin(math.pi*u)
        ch.location=st.lerp(Hc,u)+V((2.0*w2,-5*w2,0)); sc=(.25+(SC-.25)*u)*c01((t-1.1)/.12); ch.scale=(max(.0001,sc),)*3; ch.rotation_euler=(rad(90-10*u),0,rad(180*(1-u)**2+kf(t,(4.4,0),(5.8,9)))); k=int(round(23*c01((t-2.45)/1.2)))
        for i_,q in enumerate(cells): lit=i_<k; q.material_slots[0].material=lt if lit else dk; q.scale=(.76,.76,.16*(1+1.2*math.exp(-max(0,t-2.45-1.2*i_/23)*9)) if lit else .16)
        g=ease((t-2.0)/.45)-ease((t-3.75)/.45); la=V((Hc.x+kf(t,(2.3,-2.8),(3.7,1.9)),Hc.y,Hc.z-3.15)); cm_=la+V((-.6,-10.5,-1.4)); c=c0.lerp(cm_,g)+V((kf(t,(0,1.2),(5.8,-1.2))*(1-g),0,0)); look2(c,at0.lerp(la,g),50,(cm_-la).length if g>.5 else ((c-Hc).length if t>1.7 else (c-P).length),2.2 if g>.5 else 2.8)
if PART=='K4':        # a ring of marks runs round the phone: twenty minutes; then the warm light turns cool and a ring of cold light runs out over the floor; once more on the echo
    e,m,t0=phone2(); K_,R1,R2,bg=black(); Pc=V((0,0,11.0)); wm=emi('tick',(1,1,1),3.0); dm=mat('tickd',(.09,.09,.10),.5); ticks=[]; NT=60; RR=9.9; TW=2.2; TE=4.3; ice=emi('rip',(.45,.72,1),3.0)
    for i in range(NT):
        a_=rad(90-360*i/NT); bpy.ops.mesh.primitive_cube_add(size=1,location=(RR*math.cos(a_),0,Pc.z+RR*math.sin(a_))); q=bpy.context.object; q.scale=(.22,.16,.9 if i%5 else 1.5); q.rotation_euler=(0,rad(90)-a_,0); q.data.materials.append(dm); ticks.append(q)
    rip=[]
    for i in range(2): bpy.ops.mesh.primitive_torus_add(major_radius=1,minor_radius=.014,major_segments=200,minor_segments=8); q=sm(bpy.context.object); q.data.materials.append(ice); rip.append(q)
    def step(f,t):
        hk(t0,'d',f,144); P_(m).inputs['Emission Strength'].default_value=1.25; k=c01((t-.35)/1.35); u=ease((t-TW)/.7); R1.data.color=lerp3((1,.60,.30),(.30,.62,1),u); R2.data.color=lerp3((.8,.88,1),(.45,.75,1),u); P_(bg).inputs['Emission Color'].default_value=(*lerp3((.55,.5,.48),(.28,.44,.78),u),1)
        R1.data.energy=90000*(1+.7*math.sin(math.pi*c01((t-TW)/.5))+.6*math.sin(math.pi*c01((t-TE)/.5)))
        for i,q in enumerate(ticks): q.material_slots[0].material=wm if i<k*NT else dm
        for q,T0 in zip(rip,(TW,TE)): v=c01((t-T0)/.9); r_=6+64*v; q.location=(0,0,.09); q.scale=(r_,r_,1) if 0<v<1 else (.0001,)*3
        b_=1+.05*math.sin(math.pi*c01((t-TW)/.3))+.05*math.sin(math.pi*c01((t-TE)/.3)); e.scale=(b_,)*3; stand(e,Pc,kf(t,(0,-7),(5.6,7)),0); d=kf(t,(0,31),(.35,31),(1.05,58),(5.6,55)); c=V((0,-d,Pc.z+2)); look2(c,(0,0,aim(Pc.z,d,700)),50,(c-Pc).length,4.0)
if PART=='K5':        # close on the phone as the game's files lift out of it; up to a cloud drawn in light that takes them in; its lock closes and turns amber; back down to the phone
    e,m,t0=phone2(); K_,R1,R2,bg=black(); c0=V((0,-50,10.0)); at0=V((0,0,aim(8.5,50,880))); Pc=V((0,0,8.5)); CP=atpx(c0,at0,540,400,52); K=.8; TL=4.3; TN=4.95; wl=emi('cl',(1,1,1),4.0); lkm=emi('lk',(1,1,1),2.5)
    cl=tube('cloud',cloudline(((-5.2,-.6,3.6),(-1.8,1.4,4.6),(2.6,.9,4.2),(6.0,-.8,3.2),(.4,-.4,3.0)),-2.9),wl,.13); cl.rotation_euler=(rad(90),0,0); cl.location=CP; cl.scale=(K,)*3
    lk=obj('lock',None); lk.location=CP+V((.25*K,0,-.75*K)); lk.rotation_euler=(rad(90),0,0); lk.scale=(K*.95,)*3; tube('lkb',rrect(2.6,2.1,.45),lkm,.12,True,lk); sh_=tube('lks',[(-.8,1.05),(-.8,1.6)]+[(.8*math.cos(rad(180-a_)),1.6+.8*math.sin(rad(180-a_))) for a_ in range(0,181,10)]+[(.8,1.6),(.8,1.05)],lkm,.12,False,lk)
    N=36; tw=emi('tlw',(1,1,1),1.6); ta=emi('tla',lin(AMB),2.2); cu=[]; rr=np.random.default_rng(9)
    for i in range(N):
        q=slab('tile',1.9,1.3,.08,.28,ta if i%4==0 else tw,.02)
        cu.append((q,Pc+V((float(rr.uniform(-5.5,5.5)),-1.0,float(rr.uniform(-2.2,2.2)))),CP+V((float(rr.uniform(-2.5,2.5)),-.4,float(rr.uniform(-1.4,1.0)))),.12+2.6*i/N,float(rr.uniform(.8,1.25)),V(rr.uniform(-1.6,1.6,3).tolist()),float(rr.choice([-1,1])*rr.uniform(3,7))))
    def step(f,t):
        hk(t0,'e',f,220); P_(m).inputs['Emission Strength'].default_value=1.25; b_=1+.05*math.sin(math.pi*c01((t-TN-.45)/.3)); e.scale=(b_,)*3; stand(e,Pc+V((0,0,.4*math.sin(t*1.6))),kf(t,(0,10),(6.4,-8)),6)
        for q,st,en,s0,sz_,sp_,sd in cu:
            u=ease((t-s0)/1.55); w2=math.sin(math.pi*u); q.location=st.lerp(en,u)+V((sd*w2,-3*w2,0)); q.scale=(max(.0001,sz_*min(1,u*7)*(1-u**5)),)*3; q.rotation_euler=tuple(V((rad(90),0,0))+sp_*(1-u)*w2)
        v=c01((t-TL)/.24); sh_.location=(0,.8*(1-back(v)),0); pz=math.sin(math.pi*c01((t-TL)/.45)); P_(wl).inputs['Emission Strength'].default_value=4.0*(1+.9*pz); P_(lkm).inputs['Emission Color'].default_value=(*lerp3((1,1,1),lin(AMB),c01((t-TL)/.2)),1); P_(lkm).inputs['Emission Strength'].default_value=2.5+5*c01((t-TL)/.2)
        g1=ease((t-.8)/1.3); g3=ease((t-TN)/.7); cc=V((-5,-27,Pc.z-2)); ce=V((3,-33,Pc.z+1)); c=cc.lerp(c0,g1).lerp(ce,g3); at=V((0,0,aim(Pc.z,27,770))).lerp(at0,g1).lerp(V((0,0,aim(Pc.z,33,760))),g3); look2(c,at,50,(c-Pc).length,4.0)
if PART=='K6':        # the phone comes toward you out of the dark, turning from its back to its screen; a breath of light; then it lifts away to the top for the two videos
    e,m,t0=phone2(); K_,R1,R2,bg=black(); TB=2.3
    def step(f,t):
        hk(t0,'e',f,220); P_(m).inputs['Emission Strength'].default_value=1.25; up=ease((t-2.9)/.8); u=c01(t/1.5); k=1-(1-u)**3; P=V((5*(1-k),46*(1-k)+up*16,10.5+3*(1-k)+.35*math.sin(t*1.5)+up*6.4))
        stand(e,P,-8+188*(1-k)+kf(t,(1.5,0),(7.2,12)),3-10*(1-k),-6*(1-k)); K_.data.energy=9000*(1+.9*math.sin(math.pi*c01((t-TB)/.5))); d=kf(t,(0,46),(1.5,43),(7.2,41)); c=V((0,-d,12.0)); look2(c,(0,0,aim(10.5,d,PY)),50,(c-P).length,2.8)
# the 60-second version (1 Jan, 19:55; Andrew: "I asked for a 60-second"): new scenes for the new lines, in the same black studio
def glow2(t,m,k):        # the screen as plain light: white in the middle, falling away to the dark of the glass
    n=256; im=bpy.data.images.get('glow2')
    if im is None: im=bpy.data.images.new('glow2',n,n//2); yy,xx=np.mgrid[0:n//2,0:n]; r_=np.hypot((xx-n/2)/(n/2),(yy-n/4)/(n/4)*.85); c_=np.exp(-(r_*1.5)**2)[...,None]; a_=np.array([.05,.045,.04]); im.pixels.foreach_set(np.concatenate([a_+(np.array([1.0,.97,.92])-a_)*c_,np.ones((n//2,n,1))],2).astype(np.float32).ravel()); im.update()
    t.image=im; P_(m).inputs['Emission Strength'].default_value=k
if PART=='K0':        # the game, close along the screen; the camera comes back and round to the front, and it is a phone, alone in the dark
    e,m,t0=phone2(); K_,R1,R2,bg=black(); Pc=V((0,0,9.5)); R1.location=(84,-8,26); R1.rotation_euler=(V(R1.location)-V((0,0,7))).to_track_quat('Z','Y').to_euler()          # the warm light stands round to the right here: from this shot's first camera place its mirror image in the floor would otherwise fill the picture
    def step(f,t):
        hk(t0,'a',f,150); P_(m).inputs['Emission Strength'].default_value=1.25; stand(e,Pc+V((0,0,.25*math.sin(t*1.4))),kf(t,(0,4),(5.0,-6)),kf(t,(0,-2),(5.0,-5)),-2); K_.data.energy=9000*(1+.7*math.sin(math.pi*c01((t-2.6)/.7)))
        a_=rad(kf(t,(-.5,-42),(1.2,-33),(3.0,5),(5.8,11))); d=kf(t,(-.5,23),(1.2,25),(3.0,45),(5.8,41)); c=V((math.sin(a_)*d,-math.cos(a_)*d,Pc.z+kf(t,(0,2.6),(1.2,2.2),(3.0,2.6))))
        look2(c,(kf(t,(0,1.2),(1.2,.8),(3.0,0)),0,aim(Pc.z,d,kf(t,(0,700),(3.0,740)))),50,(c-Pc).length,2.8)
if PART=='K7':        # behind the phone, out of the dark, stand the machines such games are built for: three black towers, their lights coming on one after another
    e,m,t0=phone2(); K_,R1,R2,bg=black(); Pc=V((0,0,9.5)); tm=mat('twr',(.030,.032,.038),.42,0,coat=.25); TWR=[]; tl=light('twl','AREA',(.75,.85,1),0,70,(0,-10,150),(0,55,35),40)          # the towers' own light hangs high in front of them: from there its mirror image in their faces is above the picture
    for x,y,w_,dp,h_,t1,amb in ((-14,50,15,13,78,1.9,0),(2,72,17,15,120,2.4,1),(15,44,13,12,58,2.9,0)):
        box('tw',w_,dp,h_,(x,y,h_/2),tm,.35); sm_=emi('tws',lin(AMB) if amb else (1,1,1),0); s1=box('seam',.22,.1,h_-8,(x-w_/2+1.6,y-dp/2-.06,h_/2),sm_,0); box('seam2',w_-3.2,.1,.22,(x,y-dp/2-.06,34 if amb else 26),sm_,0)
        dm_=emi('twd',lin(AMB) if amb else (1,1,1),6); dd=[box('led',.5,.1,.5,(x-w_/2+3.4,y-dp/2-.06,13+3.0*i_),dm_,0) for i_ in range(7)]; TWR.append((sm_,s1,h_,t1,dd))
    def step(f,t):
        hk(t0,'b',f,135); P_(m).inputs['Emission Strength'].default_value=1.25; stand(e,Pc+V((0,0,.25*math.sin(t*1.4))),kf(t,(-.5,7),(5.0,-6)),4,0); tl.data.energy=200000*ease((t-1.5)/1.6)
        for sm_,s1,h_,t1,dd in TWR:
            u=ease((t-t1)/.9); P_(sm_).inputs['Emission Strength'].default_value=7*min(1,u*4); s1.scale=(1,1,max(.0001,u)); s1.location.z=4+(h_-8)*u/2
            for i_,q in enumerate(dd): q.scale=(1,1,1) if t>t1+.25+.09*i_ else (.0001,)*3
        d=kf(t,(-.5,48),(5.0,39)); c=V((kf(t,(-.5,-3),(5.0,3)),-d,kf(t,(-.5,7.8),(5.0,5.2)))); look2(c,(0,0,aim(Pc.z,d,860)),50,(c-Pc).length,4.0)
if PART=='K8':        # the game leaves the screen and the screen is only light; then, far behind the phone, a line of warm light opens along the floor and a dawn comes up behind it
    e,m,t0=phone2(); K_,R1,R2,bg=black(); Pc=V((0,0,10.5)); TG=3.2; TH_=3.9; wall=[o_ for o_ in bpy.data.objects if o_.type=='MESH' and len(o_.data.materials) and o_.data.materials[0]==bg][0]; mp_=[n_ for n_ in bg.node_tree.nodes if n_.type=='VECT_MATH'][0]; bk_=[n_ for n_ in bg.node_tree.nodes if n_.type=='MATH' and n_.operation=='MULTIPLY'][0]
    hz=box('hz',2,.9,.9,(0,262,.5),emi('hz',lin(AMB),16),0)
    def step(f,t):
        if t<TG: hk(t0,'a',f,150); P_(m).inputs['Emission Strength'].default_value=1.25*(1-ease((t-TG+.6)/.6))
        else: glow2(t0,m,1.5*ease((t-TG)/.7))
        stand(e,Pc+V((0,0,.3*math.sin(t*1.3))),kf(t,(-.5,-7),(8.3,6)),5,0); u=ease((t-TH_)/1.5); hz.scale=(max(.0001,150*u),1,1); g=ease((t-TH_-.2)/2.4)
        wall.location=(0,300,26-24*g); mp_.inputs[1].default_value=(4000/(120+200*g),4000/(160-112*g),1); bk_.inputs[1].default_value=.30+.8*g; P_(bg).inputs['Emission Color'].default_value=(*lerp3((.55,.5,.48),(1,.52,.18),g),1); R1.data.energy=90000*(1+.8*g)
        d=kf(t,(-.5,40),(8.3,64)); c=V((kf(t,(-.5,3),(8.3,-3)),-d,kf(t,(-.5,9),(8.3,5)))); look2(c,(0,0,aim(Pc.z,d,700)),50,(c-Pc).length,4.0)
R=S.render; R.engine='CYCLES'; cy=S.cycles; cy.device='CPU'; cy.samples=SPP; cy.use_adaptive_sampling=True; cy.adaptive_threshold=.03; cy.use_denoising=True; cy.max_bounces=6; cy.diffuse_bounces=2; cy.glossy_bounces=4; cy.transparent_max_bounces=30; cy.sample_clamp_indirect=6; cy.caustics_reflective=cy.caustics_refractive=False; cy.use_light_tree=True
R.resolution_x=W; R.resolution_y=H; R.image_settings.file_format='OPEN_EXR'; R.image_settings.color_mode='RGB'; S.view_settings.view_transform='Standard'; os.makedirs(O,exist_ok=True)
MB=PART[0] in 'BK'
if MB:          # fast things blur: every moving thing's place is written down for each frame and its neighbours, so the renderer knows how it was moving
    R.use_motion_blur=True; R.motion_blur_shutter=.5
    for g_ in sorted(set(x for f in FRAMES for x in (f-1,f,f+1))):
        step(g_,g_/FPS)
        for o_ in bpy.data.objects:
            if o_.type=='LIGHT': continue
            o_.keyframe_insert('location',frame=g_); o_.keyframe_insert('scale',frame=g_); o_.keyframe_insert('rotation_quaternion' if o_.rotation_mode=='QUATERNION' else 'rotation_euler',frame=g_)
for i_,f in enumerate(FRAMES): t1=time.time(); (MB and S.frame_set(f)); step(f,f/FPS); (i_==0 and step(f,f/FPS)); R.filepath=f'{O}/{PART}_{f:04d}.exr'; bpy.ops.render.render(write_still=True); print('DONE',PART,f,round(time.time()-t1,1),'s',flush=True)
