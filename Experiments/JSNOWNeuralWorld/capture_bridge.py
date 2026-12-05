"""Rules side of the bridge, version 2: play the real open game on the Mac and record, per frame, the real picture
and everything the engine knows that our renderer needs: the true view (with bob and kick), the weapon, every
visible moving thing, dynamic lights, screen tints and the player's numbers. Uses a separate host library
(bridge_host.c + the unchanged TitleHost.c); same seeding and input policy as capture.py."""
import argparse, ctypes as C, json
from pathlib import Path

import numpy as np
from PIL import Image

from capture import CONTENT, Snapshot, controls, scene_dict
from data import DT, WIDTH, HEIGHT


class Entity(C.Structure): _fields_ = [('origin', C.c_float*3), ('angles', C.c_float*3), ('frame', C.c_int), ('skin', C.c_int), ('effects', C.c_int), ('model', C.c_char*64), ('light', C.c_float)]
class View(C.Structure): _fields_ = [('time', C.c_double), ('vieworg', C.c_float*3), ('viewangles', C.c_float*3), ('punch', C.c_float*3), ('stats', C.c_int*32), ('weapon_frame', C.c_int),
                                     ('weapon_model', C.c_char*64), ('tints', (C.c_int*4)*4), ('light_count', C.c_int), ('lights', (C.c_float*5)*32), ('entity_count', C.c_int),
                                     ('weapon_origin', C.c_float*3), ('weapon_angles', C.c_float*3), ('weapon_light', C.c_float)]


def main():
    p = argparse.ArgumentParser(description=__doc__); p.add_argument('--root', type=Path, required=True); p.add_argument('--lib', type=Path, required=True)
    p.add_argument('--out', type=Path, required=True); p.add_argument('--seed', type=int, default=777); p.add_argument('--steps', type=int, default=600)
    p.add_argument('--map', default='start', help='level to start in'); p.add_argument('--forward', type=int, default=0, help='walk straight ahead for this many recorded steps first (to reach a door)')
    a = p.parse_args(); a.out.mkdir(parents=True, exist_ok=True); (a.out/'saves').mkdir(exist_ok=True); lib = C.CDLL(str(a.lib))
    lib.jn_title_open.argtypes = [C.c_char_p, C.c_char_p, C.c_uint]; lib.jn_title_step.argtypes = [C.c_uint16, C.c_int16, C.c_int16, C.c_int16, C.c_int16]
    lib.jn_title_command.argtypes = [C.c_char_p]; lib.jn_title_snapshot.argtypes = [C.POINTER(Snapshot)]; lib.jn_title_pixels.restype = C.POINTER(C.c_uint16)
    lib.jn_title_error.restype = C.c_char_p; lib.jn_bridge_view.argtypes = [C.POINTER(View)]; lib.jn_bridge_entities.argtypes = [C.POINTER(Entity), C.c_int]
    def check(v):
        if v != 0: raise RuntimeError((lib.jn_title_error() or b'host failed').decode(errors='replace'))
    C.CDLL(None).srand(C.c_uint(a.seed)); check(lib.jn_title_open(str(a.root/CONTENT/'pak0.pak').encode(), str(a.out/'saves').encode(), 120))
    check(lib.jn_title_command(('stopdemo\nmap ' + a.map).encode()))
    last = View()
    def advance(action):
        axes = [int(round(float(x)*32767)) for x in action[:4]]; buttons = (1 << 13 if action[4] else 0) | (1 if action[5] else 0)
        for _ in range(6): check(lib.jn_title_step(buttons, *axes)); check(lib.jn_bridge_view(C.byref(last)))      # the view after every step; the sixth is recorded
    for _ in range(30): advance(np.array([0, 0, 0, 0, 0, 0, DT], np.float32))
    for action in controls(a.seed+10000, 24): advance(action)
    frames, n = [], 0; buf = (Entity*256)()
    with open(a.out/'bridge.jsonl', 'w') as f:
        f.write(json.dumps({'format': 'jsnow-bridge-2', 'hz': 20, 'seed': a.seed, 'rules': 'LibreQuake rules running in the open TyrQuake engine on the Mac',
                            'camera': {'eyeHeight': 0, 'viewRows': 152, 'pixelAspect': 5/6, 'width': 320, 'height': 200},
                            'note': 'origin/angles are the engine\'s true view for the frame; player holds the body position'})+'\n')
        for step, action in enumerate(controls(a.seed, a.steps)):
            if step < a.forward: action = np.array([0, -.6, 0, 0, 0, 0, DT], np.float32)
            advance(action); s = Snapshot(); check(lib.jn_title_snapshot(C.byref(s))); scene = scene_dict(s)
            if not s.active or s.connected != 4 or not scene['map'] or (s.width, s.height) != (320, 200): continue      # loading between levels
            raw = np.ctypeslib.as_array(lib.jn_title_pixels(), shape=(s.width*s.height,)).reshape(s.height, s.width).copy()
            rgb = np.stack([(raw >> 11)*255//31, ((raw >> 5) & 63)*255//63, (raw & 31)*255//31], -1).astype(np.uint8)
            v = last; count = lib.jn_bridge_entities(buf, 256)
            f.write(json.dumps({'i': n, 'level': scene['map'], 'time': v.time, 'origin': list(v.vieworg), 'angles': list(v.viewangles), 'health': scene['health'],
                                'player': {'origin': scene['origin'], 'angles': scene['angles']}, 'punch': list(v.punch), 'stats': list(v.stats)[:16],
                                'weapon': {'model': v.weapon_model.decode(errors='replace'), 'frame': v.weapon_frame, 'origin': list(v.weapon_origin), 'angles': list(v.weapon_angles), 'light': v.weapon_light},
                                'tints': [list(t) for t in v.tints], 'lights': [list(v.lights[i]) for i in range(v.light_count)],
                                'entities': [{'model': e.model.decode(errors='replace'), 'origin': list(e.origin), 'angles': list(e.angles), 'frame': e.frame, 'skin': e.skin, 'effects': e.effects, 'light': e.light}
                                             for e in buf[:count]]})+'\n')
            frames.append(np.asarray(Image.fromarray(rgb).resize((WIDTH, HEIGHT), Image.Resampling.BILINEAR))); n += 1
    np.save(a.out/'real-frames.npy', np.array(frames)); print('bridge-2 frames', n)


if __name__ == '__main__': main()
