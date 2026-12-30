# Cinematic pictures of the drive for the film (30 December): the real road and car, path traced, through a camera that rides beside the car.
# Runs inside bake.py's namespace after the parts. CINE_SHOT=A..E, CINE="first,count,step" (frames, 24 a second), CINE_W, CINE_H.
import re as _re, numpy as _np
_nm=os.environ['CINE_SHOT']; _f0,_fn,_fs=[int(v) for v in os.environ['CINE'].split(',')]; _FPS=24.0
_ease=lambda x:(lambda q:q*q*(3-2*q))(min(1,max(0,x)))
_FP=S['film']; _P=_np.array([q['car'] for q in _FP],float); _Y=_np.unwrap(_np.array([q['yaw'] for q in _FP],float)); _K=_np.arange(len(_P)); _ip=lambda A_,x:_np.interp(x,_K,A_)
_wt=_np.hanning(13)[1:-1]; _wt/=_wt.sum(); _of=(_np.arange(11)-5)*.8
def _car(i):       # where the car is, i metres along, and where it points (a little smoothed: the road is given metre by metre)
    return Vector([float((_ip(_P[:,k],i+_of)*_wt).sum()) for k in range(3)]),float((_ip(_Y,i+_of)*_wt).sum())
# a shot: frames, metres a second, the metre it starts at, lens (mm), f-stop (0: all sharp), and for u from 0 to 1 the camera's place
# and the point it looks at, both as (ahead, to the left, up) of the car's middle on the road
_SH={'A':(60,30.,22.,26,4.0,lambda u:(3.5-.7*u,-2.15,.42+.04*u),lambda u:(.45,.1,.56)),          # low, ahead and to the right: the nose, the sea behind
     'B':(60,30.,22.,40,2.8,lambda u:(.25+.5*u,5.3,.62),lambda u:(.15,0,.56)),                    # level with it from the other lane: its whole side
     'C':(66,30.,18.,24,0.0,lambda u:(-9-9*u,.8,2.6+12.5*u*u*(3-2*u)),lambda u:(15,2.5,.3)),      # behind and rising: the coast opens
     'D':(60,30.,22.,35,2.8,lambda u:(-4.7+.6*u,-1.55,.72),lambda u:(2.2,.5,.66)),                # low behind its right corner: the road and the sea ahead
     'E':(54,32.,24.,30,4.0,lambda u:(13.5-12.6*u,1.55,.28),lambda u:(.2,0,.52))}                 # on the road ahead: it comes, and goes by
_NF,_SPD,_I0,_LENS,_FST,_CAM,_AT=_SH[_nm]
# the slab of air is left out (it costs most of a frame's time); the distance takes its haze afterwards from the depth, as the still frames did before the slab
_hid=0
for o in scn.objects:
    if o.type=='MESH' and o.data and any(m and m.use_nodes and any(l.to_socket.name=='Volume' and l.to_node.type=='OUTPUT_MATERIAL' for l in m.node_tree.links) for m in o.data.materials): o.hide_render=True; o.hide_viewport=True; _hid+=1
try:
    if _hid and 'zr' in globals(): zr.inputs['To Max'].default_value=float(os.environ.get('CINE_HAZE','.05'))
except Exception:
    import traceback; traceback.print_exc()
print('CINE',_nm,'frames',_NF,'air pieces left out',_hid,flush=True)
_z0=rig.location.z-S['car']['pos'][2]; _wh=[o for o in car_objs if _re.match(r'^Wheel(Front|Rear)[LR](\.\d+)?$',o.name)]; _w0={o.name:o.rotation_euler.copy() for o in _wh}
def _pose(t):
    u=min(1,max(0,t*_FPS/(_NF-1))); p,y=_car(_I0+_SPD*t); F=Vector((math.cos(y),math.sin(y),0)); L=Vector((-math.sin(y),math.cos(y),0)); Z=Vector((0,0,1)); a=_CAM(u); b=_AT(u)
    w=Vector((.012*math.sin(t*5.1)+.008*math.sin(t*11.3),.010*math.sin(t*4.3+1),.010*math.sin(t*6.7+2)))       # a camera car is not a rail
    return p,y,p+F*a[0]+L*a[1]+Z*a[2]+w,p+F*b[0]+L*b[1]+Z*b[2]
scn.render.resolution_x,scn.render.resolution_y=int(os.environ.get('CINE_W','1600')),int(os.environ.get('CINE_H','670')); scn.render.resolution_percentage=100; scn.render.image_settings.file_format='JPEG'; scn.render.image_settings.quality=95
scn.render.use_persistent_data=True; scn.render.use_motion_blur=True; scn.render.motion_blur_shutter=1.0; scn.cycles.use_adaptive_sampling=True; scn.cycles.adaptive_threshold=.03; scn.camera=co; cam.clip_start=.05; cam.sensor_width=36; cam.lens=_LENS
cam.dof.use_dof=_FST>0; cam.dof.aperture_fstop=_FST or 8
for _k in range(_fn):
    _n_=_f0+_k*_fs
    if _n_>=_NF: break
    _t0=_n_/_FPS
    for nm in('sea_time','wind_time'):
        if nm in globals():
            try: globals()[nm](_t0)
            except Exception:
                import traceback; traceback.print_exc()
    for o in [co,rig]+_wh: o.animation_data_clear()
    for fr,dt in((0,-1/(2*_FPS)),(2,1/(2*_FPS))):       # the shutter is open half of a frame's time, as a film camera's is
        t=_t0+dt; p,y,q,at=_pose(t); rig.location=p+Vector((0,0,_z0)); rig.rotation_euler=(0,0,y+math.pi/2); co.location=q; co.rotation_euler=(at-q).to_track_quat('-Z','Y').to_euler('XYZ',co.rotation_euler)
        for o in(co,rig): o.keyframe_insert('location',frame=fr); o.keyframe_insert('rotation_euler',frame=fr)
        for o in _wh: b=_w0[o.name]; o.rotation_euler=(b.x-_SPD*t/.34,b.y,b.z); o.keyframe_insert('rotation_euler',frame=fr)
    for o in [co,rig]+_wh:
        for fc in o.animation_data.action.fcurves:
            for kp in fc.keyframe_points: kp.interpolation='LINEAR'
    p,y,q,at=_pose(_t0); cam.dof.focus_distance=(p+Vector((0,0,.6))-q).length
    scn.frame_set(1); scn.render.filepath=os.path.join(OUT,'C%s_%04d.jpg'%(_nm,_n_)); bpy.ops.render.render(write_still=True); mark('cine_%s_%04d'%(_nm,_n_))
print('DONE cine',flush=True); sys.exit(0)
