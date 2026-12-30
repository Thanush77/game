# The film's picture of what HALLOW is: the whole living road standing on a phone. Runs inside bake.py's namespace after the parts (DIO="first,count,step", DIO_W, DIO_H).
import re as _re, numpy as _np
_f0,_fn,_fs=[int(v) for v in os.environ['DIO'].split(',')]; _FPS=30.0; _NF=165; _SPD=17.0; _I0=48.0
_src=open(os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','SaltlineVideo','explain','explain.py')).read(); _ns=dict(bpy=bpy,math=math,rad=math.radians,V=Vector,C=scn.collection,SC=sorted(__import__('glob').glob(os.environ['DIO_SCR']+'/s_*.jpg')))
for _d in _re.findall(r'^def (?:mat|P_|rrect|slab|scrmesh|screenmat|obj|phone)\(.*?(?=^\S)',_src,_re.S|_re.M): exec(_d,_ns)
_ease=lambda x:(lambda q:q*q*(3-2*q))(min(1,max(0,x)))
def _kf(t,*K):
    if t<=K[0][0]: return K[0][1]
    for (a,va),(b,vb) in zip(K,K[1:]):
        if t<=b: return va+(vb-va)*_ease((t-a)/(b-a))
    return K[-1][1]
_FP=S['film']; _P=_np.array([q['car'] for q in _FP],float); _Y=_np.unwrap(_np.array([q['yaw'] for q in _FP],float)); _K=_np.arange(len(_P)); _ip=lambda A_,x:_np.interp(x,_K,A_)
def _car(i): return Vector([_ip(_P[:,k],i) for k in range(3)]),float(_ip(_Y,i))
_wt=_np.hanning(47)[1:-1]; _wt/=_wt.sum(); _of=_np.arange(45)-22
def _win(i):       # the piece of road that stands on the phone: smoothed, so it glides
    y=float((_ip(_Y,i+_of)*_wt).sum()); c=[float((_ip(_P[:,k],i+_of)*_wt).sum()) for k in(0,1)]; return Vector((c[0]-math.sin(y)*_OFF,c[1]+math.cos(y)*_OFF,0)),y
_L=float(os.environ.get('DIO_L','138')); _W=_L*6.94/15.44; _OFF=float(os.environ.get('DIO_OFF','15.5')); _R=.85/15.44*_L; _ZS=-1.1; _KP=_L/15.44; _L*=.972; _W=_W-.028*_L; _R*=.93
# what is far away, and the air, is not on the phone
_own=set(car_objs)|{rig}; _mid=_P[:160].mean(0); _hid=0; _seg=_P[::8,:2]
bpy.context.view_layer.update()
for o in scn.objects:
    if o in _own or o.type in('LIGHT','CAMERA'): continue
    vol=any(m and m.use_nodes and any(l.to_socket.name=='Volume' and l.to_node.type=='OUTPUT_MATERIAL' for l in m.node_tree.links) for m in getattr(o.data,'materials',[]) or []) if o.data else False; far=o.name.startswith(('far_','sky','sun','cloud','gull','air','bird'))
    if o.type=='MESH' and not far and not vol:
        b=_np.array([(o.matrix_world@Vector(c_))[:] for c_ in o.bound_box]); lo,hi=b.min(0),b.max(0); d=_np.maximum(0,_np.maximum(lo[:2]-_seg,_seg-hi[:2])); far=float(_np.hypot(d[:,0],d[:,1]).min())>85 or lo[2]>120 or (hi-lo).max()>20000
    if far or vol: o.hide_render=True; o.hide_viewport=True; _hid+=1
print('DIO hidden',_hid,'of',len(scn.objects),flush=True)
_carm={m for o in car_objs if o.type=='MESH' for m in o.data.materials if m}
_g=bpy.data.node_groups.new('window','ShaderNodeTree'); _g.interface.new_socket('In',in_out='OUTPUT',socket_type='NodeSocketFloat'); _N=_g.nodes; _A=_g.links.new
def _n(op,*a):
    q=_N.new('ShaderNodeMath'); q.operation=op
    for k,v in enumerate(a):
        if isinstance(v,(int,float)): q.inputs[k].default_value=v
        else: _A(v,q.inputs[k])
    return q.outputs[0]
def _val(): q=_N.new('ShaderNodeValue'); return q
_cx,_cy,_cc,_cs=_val(),_val(),_val(),_val(); _ge=_N.new('ShaderNodeNewGeometry'); _sx=_N.new('ShaderNodeSeparateXYZ'); _A(_ge.outputs['Position'],_sx.inputs[0]); _dx=_n('SUBTRACT',_sx.outputs[0],_cx.outputs[0]); _dy=_n('SUBTRACT',_sx.outputs[1],_cy.outputs[0])
_u=_n('ADD',_n('MULTIPLY',_dx,_cc.outputs[0]),_n('MULTIPLY',_dy,_cs.outputs[0])); _v=_n('SUBTRACT',_n('MULTIPLY',_dy,_cc.outputs[0]),_n('MULTIPLY',_dx,_cs.outputs[0]))
_qx=_n('SUBTRACT',_n('ABSOLUTE',_u),_L/2-_R); _qy=_n('SUBTRACT',_n('ABSOLUTE',_v),_W/2-_R); _px=_n('MAXIMUM',_qx,0.0); _py=_n('MAXIMUM',_qy,0.0); _sd=_n('ADD',_n('SQRT',_n('ADD',_n('MULTIPLY',_px,_px),_n('MULTIPLY',_py,_py))),_n('MINIMUM',_n('MAXIMUM',_qx,_qy),0.0))
_go=_N.new('NodeGroupOutput'); _A(_n('MULTIPLY',_n('LESS_THAN',_sd,_R),_n('GREATER_THAN',_sx.outputs[2],_ZS)),_go.inputs[0]); _cut=0
for m in list(bpy.data.materials):
    if m in _carm or not m.use_nodes: continue
    T_=m.node_tree; ou=[n for n in T_.nodes if n.type=='OUTPUT_MATERIAL']
    for o_ in ou:
        if not o_.inputs['Surface'].links: continue
        was=o_.inputs['Surface'].links[0].from_socket; gn=T_.nodes.new('ShaderNodeGroup'); gn.node_tree=_g; tr=T_.nodes.new('ShaderNodeBsdfTransparent'); mx=T_.nodes.new('ShaderNodeMixShader'); T_.links.new(gn.outputs[0],mx.inputs[0]); T_.links.new(tr.outputs[0],mx.inputs[1]); T_.links.new(was,mx.inputs[2]); T_.links.new(mx.outputs[0],o_.inputs['Surface']); _cut+=1
print('DIO materials cut',_cut,flush=True)
# the room round it: dark for the eye, the real sky for the light
_wt_=scn.world.node_tree; _wo=[n for n in _wt_.nodes if n.type=='OUTPUT_WORLD'][0]; _was=_wo.inputs['Surface'].links[0].from_socket
for l in list(_wo.inputs['Volume'].links): _wt_.links.remove(l)
_bg=_wt_.nodes.new('ShaderNodeBackground'); _tc=_wt_.nodes.new('ShaderNodeTexCoord'); _sp=_wt_.nodes.new('ShaderNodeSeparateXYZ'); _wt_.links.new(_tc.outputs['Generated'],_sp.inputs[0]); _cr=_wt_.nodes.new('ShaderNodeValToRGB'); _mr=_wt_.nodes.new('ShaderNodeMapRange'); _mr.inputs[1].default_value=-1; _mr.inputs[2].default_value=.3; _wt_.links.new(_sp.outputs[2],_mr.inputs[0]); _wt_.links.new(_mr.outputs[0],_cr.inputs[0]); _cr.color_ramp.elements[0].color=(.0002,.0005,.0014,1); _cr.color_ramp.elements[1].color=(.0045,.011,.030,1); _wt_.links.new(_cr.outputs[0],_bg.inputs[0])
_lp=_wt_.nodes.new('ShaderNodeLightPath'); _mx=_wt_.nodes.new('ShaderNodeMixShader'); _wt_.links.new(_lp.outputs['Is Camera Ray'],_mx.inputs[0]); _wt_.links.new(_was,_mx.inputs[1]); _wt_.links.new(_bg.outputs[0],_mx.inputs[2]); _wt_.links.new(_mx.outputs[0],_wo.inputs['Surface'])
# the phone it stands on
_e,_m,_t=_ns['phone'](); _e.scale=(_KP,)*3; _T=_m.node_tree; [_T.links.remove(l) for l in list(_ns['P_'](_m).inputs['Emission Color'].links)]; _ns['P_'](_m).inputs['Emission Color'].default_value=(.25,.62,1,1); _ns['P_'](_m).inputs['Emission Strength'].default_value=9
# its cut sides: water like glass, earth in layers
def _smat(n,c,r,em=None,k=0,noise=False):
    m=_ns['mat'](n,c,r,0,em,k)
    if noise:
        T_=m.node_tree; q=T_.nodes.new('ShaderNodeTexNoise'); q.inputs['Scale'].default_value=.6; q.inputs['Detail'].default_value=9; gp=T_.nodes.new('ShaderNodeNewGeometry'); mp=T_.nodes.new('ShaderNodeMapping'); mp.inputs['Scale'].default_value=(.5,.5,3.2); T_.links.new(gp.outputs['Position'],mp.inputs[0]); T_.links.new(mp.outputs[0],q.inputs[0]); r_=T_.nodes.new('ShaderNodeValToRGB'); T_.links.new(q.outputs[0],r_.inputs[0]); r_.color_ramp.elements[0].position=.32; r_.color_ramp.elements[0].color=(.035,.022,.013,1); r_.color_ramp.elements[1].position=.70; r_.color_ramp.elements[1].color=(.22,.15,.09,1); T_.links.new(r_.outputs[0],m.node_tree.nodes['Principled BSDF'].inputs['Base Color'])
    return m
_mw,_me=_smat('cut_water',(.012,.17,.20),.06,(.01,.20,.24),.5),_smat('cut_earth',(.1,.07,.04),.9,noise=True); _cur=None
_rr=_ns['rrect'](_L-.06,_W-.06,_R,10); _pp=[]
for (x0,y0),(x1,y1) in zip(_rr,_rr[1:]+_rr[:1]):
    k=max(1,int(math.hypot(x1-x0,y1-y0)/.45)); _pp+=[(x0+(x1-x0)*j/k,y0+(y1-y0)*j/k) for j in range(k)]
_ti=terrain.matrix_world.inverted(); _dz=(_ti.to_3x3()@Vector((0,0,-1))).normalized()
def _curtain(c,y):
    global _cur
    ch,sh=math.cos(y),math.sin(y); V_=[]; F_=[]; M_=[]; top=[]
    for u,v in _pp:
        X,Y_=c.x+u*ch-v*sh,c.y+u*sh+v*ch; ok,l,_,_=terrain.ray_cast(_ti@Vector((X,Y_,400)),_dz); z=(terrain.matrix_world@l).z if ok else -9; top.append((X,Y_,z))
    n=len(top)
    for X,Y_,z in top: V_+=[(X,Y_,max(z-.02,_ZS)),(X,Y_,_ZS-.05),(X,Y_,.02),(X,Y_,min(.02,max(z,_ZS)))]
    for i in range(n):
        j=(i+1)%n; F_.append((4*i,4*i+1,4*j+1,4*j)); M_.append(1)
        if top[i][2]<.0 or top[j][2]<.0: F_.append((4*i+2,4*i+3,4*j+3,4*j+2)); M_.append(0)
    me=bpy.data.meshes.new('curtain'); me.from_pydata(V_,[],F_); me.materials.append(_mw); me.materials.append(_me); me.polygons.foreach_set('material_index',M_)
    if _cur is None: _cur=bpy.data.objects.new('curtain',me); scn.collection.objects.link(_cur)
    else: old=_cur.data; _cur.data=me; bpy.data.meshes.remove(old)
_z0=rig.location.z-S['car']['pos'][2]; _wh=[o for o in car_objs if _re.match(r'^Wheel(Front|Rear)[LR](\.\d+)?$',o.name)]; _w0={o.name:o.rotation_euler.copy() for o in _wh}
def _camera(t):
    i=_I0+_SPD*t; p,y=_car(i); c,yw=_win(i); k=_ease((t-.9)/2.1); k=k*k*(3-2*k)*.5+k*.5
    a=yw+math.radians(_kf(t,(0,158),(1.0,140),(3.1,72),(5.5,50))); el=math.radians(_kf(t,(0,24),(1.0,27),(2.4,47),(5.5,33))); d=math.exp(math.log(9.5)*(1-k)+math.log(262)*k)*(1-.05*_ease((t-3)/2.5)); at=(p+Vector((0,0,.7)))*(1-k)+(c+Vector((0,0,.5)))*k
    return at+Vector((math.cos(a)*math.cos(el),math.sin(a)*math.cos(el),math.sin(el)))*d,at,_kf(t,(0,30),(1,30),(3.2,50),(5.5,50))
scn.render.resolution_x,scn.render.resolution_y=int(os.environ.get('DIO_W','1600')),int(os.environ.get('DIO_H','900')); scn.render.resolution_percentage=100; scn.render.image_settings.file_format='JPEG'; scn.render.image_settings.quality=94; scn.render.use_persistent_data=True; scn.render.use_motion_blur=True; scn.render.motion_blur_shutter=1.0; scn.cycles.use_adaptive_sampling=True; scn.cycles.adaptive_threshold=.04; scn.cycles.transparent_max_bounces=max(24,scn.cycles.transparent_max_bounces); scn.camera=co; cam.dof.use_dof=False; cam.clip_start=.1; cam.sensor_width=36
for _k in range(_fn):
    _n_=_f0+_k*_fs
    if _n_>=_NF: break
    _t0=_n_/_FPS
    for nm in('sea_time','wind_time'):
        if nm in globals():
            try: globals()[nm](_t0)
            except Exception:
                import traceback; traceback.print_exc()
    c,yw=_win(_I0+_SPD*_t0); _cx.outputs[0].default_value,_cy.outputs[0].default_value,_cc.outputs[0].default_value,_cs.outputs[0].default_value=c.x,c.y,math.cos(yw),math.sin(yw); _e.location=(c.x,c.y,_ZS-(.44+.012)*_KP); _e.rotation_euler=(0,0,yw); _curtain(c,yw)
    for o in [co,rig]+_wh: o.animation_data_clear()
    for fr,dt in((0,-.25/_FPS),(2,.25/_FPS)):
        t=_t0+dt; p,y=_car(_I0+_SPD*t); rig.location=p+Vector((0,0,_z0)); rig.rotation_euler=(0,0,y+math.pi/2); q,at,ln=_camera(t); co.location=q; co.rotation_euler=(at-q).to_track_quat('-Z','Y').to_euler('XYZ',co.rotation_euler); cam.lens=ln
        for o in(co,rig): o.keyframe_insert('location',frame=fr); o.keyframe_insert('rotation_euler',frame=fr)
        for o in _wh: b=_w0[o.name]; o.rotation_euler=(b.x-_SPD*t/.34,b.y,b.z); o.keyframe_insert('rotation_euler',frame=fr)
    for o in [co,rig]+_wh:
        for fc in o.animation_data.action.fcurves:
            for kp in fc.keyframe_points: kp.interpolation='LINEAR'
    scn.frame_set(1); scn.render.filepath=os.path.join(OUT,'X11_%04d.jpg'%_n_); bpy.ops.render.render(write_still=True); mark('dio_%04d'%_n_)
print('DONE dio',flush=True); sys.exit(0)
