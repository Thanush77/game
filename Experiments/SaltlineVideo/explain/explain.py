# The video's explaining pictures, path traced: blender -b --python explain.py -- SCREENS OUT PART first,count,step W H SPP ; parts: X1 (heat), X2 (the front gives up), X3 (a world comes together), X4 (storage)
import bpy,sys,os,math,glob,random,time,numpy as np
from mathutils import Vector as V,Quaternion as Q,noise as NZ
A,O,PART,FR,W,H,SPP=sys.argv[sys.argv.index('--')+1:]; W,H,SPP=int(W),int(H),int(SPP); FPS=30; NF=int(dict(X1=3.7,X2=4.4,X3=8.2,X4=9.0)[PART]*FPS); a,c,s=map(int,FR.split(',')); FRAMES=[f for f in range(a,NF,s)][:c]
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
    m,t=screenmat('screen'); scrmesh('screen',w-.86,h-.86,R-.4,m,e,d/2+.004); slab('island',1.95,.62,.012,.3,mat('isl',(.001,)*3,.2),0,e,d/2+.008).rotation_euler=(0,0,rad(90)); bpy.data.objects['island'].location.x=-w/2+1.15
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
R=S.render; R.engine='CYCLES'; cy=S.cycles; cy.device='CPU'; cy.samples=SPP; cy.use_adaptive_sampling=True; cy.adaptive_threshold=.03; cy.use_denoising=True; cy.max_bounces=6; cy.diffuse_bounces=2; cy.glossy_bounces=4; cy.transparent_max_bounces=30; cy.sample_clamp_indirect=6; cy.caustics_reflective=cy.caustics_refractive=False; cy.use_light_tree=True
R.resolution_x=W; R.resolution_y=H; R.image_settings.file_format='OPEN_EXR'; R.image_settings.color_mode='RGB'; S.view_settings.view_transform='Standard'; os.makedirs(O,exist_ok=True)
for f in FRAMES: t1=time.time(); step(f,f/FPS); R.filepath=f'{O}/{PART}_{f:04d}.exr'; bpy.ops.render.render(write_still=True); print('DONE',PART,f,round(time.time()-t1,1),'s',flush=True)
