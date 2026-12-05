"""JSNOW bridge: the fixed state format between whatever runs a game's rules and our stored-view engine.

record  Rules side -> bridge file. Here the rules side is the real LibreQuake game running in its open engine on the
        Mac (capture.py output). Each frame becomes one line of state. The real pictures are kept apart, for scoring only.
play    Bridge file -> our engine. Reads ONLY the bridge file and the level packages God's Eye made from the game
        files, draws every frame with the Metal stored-view renderer, then scores the result against the real pictures.
Format jsnow-bridge-1 (JSON lines): a header, then per frame {i, level, time, origin, angles, health, entities}.
Version 2 (capture_bridge.py) carries the engine's true view, the weapon, every visible moving thing, dynamic lights and
screen tints. Screen tints are applied here; the weapon, flames, doors and flash lights are carried but not drawn yet. Gameplay is identical by construction, because the rules are the game's own; what is tested is the picture.
"""
import argparse, json, subprocess
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from PIL import Image

import godseye as g
from data import sha

CAMERA = {'eyeHeight': g.EYE, 'viewRows': 152, 'pixelAspect': 5/6, 'width': g.SRC_W, 'height': g.SRC_H}


def record(a):
    meta = json.loads((a.capture/'metadata.json').read_text()); a.out.mkdir(parents=True, exist_ok=True); frames, n = [], 0
    with open(a.out/'bridge.jsonl', 'w') as f:
        f.write(json.dumps({'format': 'jsnow-bridge-1', 'hz': meta['observationHz'], 'camera': CAMERA, 'seed': meta['seed'],
                            'rules': 'LibreQuake rules running in the open TyrQuake engine on the Mac'})+'\n')
        for seg in meta['segments']:
            pictures = np.load(a.capture/seg['path'])['frames']; states = json.loads((a.capture/seg['snapshots']).read_text())
            for picture, s in zip(pictures, states):
                f.write(json.dumps({'i': n, 'level': s['map'], 'time': s['time'], 'origin': s['origin'], 'angles': s['angles'], 'health': s['health'], 'entities': []})+'\n')
                frames.append(picture); n += 1
    np.save(a.out/'real-frames.npy', np.array(frames)); print('bridge frames', n, 'levels', sorted({s['map'] for s in meta['segments']}))


def play(a):
    lines = [json.loads(l) for l in (a.bridge/'bridge.jsonl').read_text().splitlines()]; header, states = lines[0], lines[1:]
    real = np.load(a.bridge/'real-frames.npy'); packages = dict(p.split('=', 1) for p in a.package); cam = header['camera']
    rows = int(cam['viewRows']*g.OUT_H/g.SRC_H)-1; ours = np.zeros_like(real); drawn = np.zeros(len(states), bool); per_level = {}
    paks = [g.Pak(a.content/'pak0.pak'), g.Pak(a.content/'pak1.pak')] if a.content else []; find = lambda f: next(k for k in paks if f in k.files).read(f); models = {}
    if paks:
        import re, types
        look = types.SimpleNamespace(palette=np.frombuffer(find('gfx/palette.lmp'), np.uint8).reshape(256, 3), colormap=np.frombuffer(find('gfx/colormap.lmp'), np.uint8)[:16384].reshape(64, 256))
        normals = np.array(re.findall(r'\{\s*(-?[\d.]+)f?,\s*(-?[\d.]+)f?,\s*(-?[\d.]+)f?\s*\}', a.normals.read_text()), float)
    for level in sorted({s['level'] for s in states}):
        index = [s['i'] for s in states if s['level'] == level]
        if level not in packages: per_level[level] = {'frames': len(index), 'drawn': False, 'reason': 'no package for this level'}; continue
        poses = a.out/f'poses-{level}.json'; a.out.mkdir(parents=True, exist_ok=True); raw = a.out/f'ours-{level}.rgb'
        def things(s):                                             # what the phone renderer draws on top of the stored views, lit by the engine's own rule
            out = []; lights = s.get('lights', [])
            def lit(base, floor, at):
                b = max(base, floor); amb = min(b + sum(max(0, L[3]-np.linalg.norm(np.array(at)-L[:3])) for L in lights), 128); return float(amb), float(min(b, 192-amb))
            for e in s.get('entities', []):
                if e['model'].endswith('.mdl'): amb, shade = lit(e['light'], 0, e['origin']); out.append({**{k: e[k] for k in ('model', 'frame', 'skin', 'origin', 'angles')}, 'ambient': amb, 'shade': shade})
                elif e['model'].startswith('*') or e['model'].endswith('.bsp'): out.append({'model': e['model'], 'frame': 0, 'skin': 0, 'origin': e['origin'], 'angles': e['angles'], 'ambient': 0, 'shade': 0})      # a door, lift, button, or a health or ammunition box: where it is now
            w = s.get('weapon') or {}
            if w.get('model') and 'origin' in w and s['stats'][0] > 0: amb, shade = lit(w['light'], 24, w['origin']); out.append({**{k: w[k] for k in ('model', 'frame', 'origin', 'angles')}, 'skin': 0, 'ambient': amb, 'shade': shade})
            return out
        extra = {}
        if paks and not a.reference:
            (a.out/'anorms.bin').write_bytes(normals.astype('<f4').tobytes()); extra = {'content': str(a.content.resolve()), 'normals': str((a.out/'anorms.bin').resolve())}
        poses.write_text(json.dumps({**cam, **extra, 'poses': [{'origin': states[i]['origin'], 'angles': states[i]['angles'], 'lights': states[i].get('lights', [])[:4], 'time': states[i]['time'],
                                                      **({'things': things(states[i]), 'tints': states[i].get('tints', [])} if extra else {})} for i in index], 'path': []}))
        subprocess.run([str(a.tool), packages[level], str(poses), str(raw)], check=True, capture_output=True)
        views = np.frombuffer(raw.read_bytes(), np.uint8).reshape(-1, g.SRC_H, g.SRC_W, 3)
        for i, v in zip(index, views):
            s = states[i]; w = s.get('weapon') or {}
            if extra: ours[i] = g.shrink(v).round().astype(np.uint8); drawn[i] = True; continue      # gun, moving things and tints were drawn by the Metal renderer
            if paks and w.get('model') and 'origin' in w and s['stats'][0] > 0:              # reference: the gun drawn by the numpy model of the same rule
                if w['model'] not in models: models[w['model']] = g.load_model(find(w['model']))
                amb = max(w['light'], 24) + sum(max(0, L[3]-np.linalg.norm(np.array(w['origin'])-L[:3])) for L in s.get('lights', []))
                shade = max(w['light'], 24); amb = min(amb, 128); shade = min(shade, 192-amb); v = v.copy()
                g.draw_model(v, None, g.Camera(s['origin'], np.radians(s['angles'][1]), -np.radians(s['angles'][0]), g.SRC_W, g.SRC_H, g.SRC_W/2, g.SRC_W/2*cam['pixelAspect'], g.SRC_W/2-.5, cam['viewRows']/2-.5),
                             models[w['model']], w['frame'], w['origin'], w['angles'], amb, shade, look, normals)
            c = v.astype(np.float32)
            for tint in states[i].get('tints', []):                 # screen tints (damage, pickups, liquids): the engine's own rule, colour += percent*(target-colour)/256
                if tint[3] > 0: c += tint[3]*(np.array(tint[:3], np.float32)-c)/256
            ours[i] = g.shrink(c.round().clip(0, 255).astype(np.uint8)).round().astype(np.uint8); drawn[i] = True
        err = np.abs(ours[index][:, :rows].astype(np.float32) - real[index][:, :rows].astype(np.float32)).mean((1, 2, 3))
        prev = np.abs(real[index][1:, :rows].astype(np.float32) - real[index][:-1, :rows].astype(np.float32)).mean((1, 2, 3))
        per_level[level] = {'frames': len(index), 'drawn': True, 'meanAbsoluteError': float(err.mean()), 'median': float(np.median(err)), 'worst': float(err.max()),
                            'realPreviousFrameError': float(prev.mean()), 'packageSHA256': sha(packages[level])}
    shown = [i for i in range(0, len(states), 2) if drawn[i]]
    pair = [np.concatenate([real[i], ours[i]], 1) for i in shown]
    gif = [Image.fromarray(p).resize((640, 192), Image.Resampling.NEAREST) for p in pair]
    gif[0].save(a.out/'side-by-side-real_ours.gif', save_all=True, append_images=gif[1:], duration=100, loop=0)
    pick = [shown[k] for k in np.linspace(0, len(shown)-1, 6).round().astype(int)]
    Image.fromarray(np.concatenate([np.concatenate([real[i], ours[i]], 1) for i in pick], 0)).resize((640, 96*2*len(pick)), Image.Resampling.NEAREST).save(a.out/'sheet-real_ours.png')
    scored = [v for v in per_level.values() if v['drawn']]; total = sum(v['frames'] for v in scored)
    result = {'kind': 'jsnow-bridge-play', 'createdUTC': datetime.now(timezone.utc).isoformat(), 'bridgeSHA256': sha(a.bridge/'bridge.jsonl'), 'seed': header['seed'],
              'rules': header['rules'], 'framesInBridge': len(states), 'framesDrawn': int(drawn.sum()), 'levels': per_level,
              'meanAbsoluteError': sum(v['meanAbsoluteError']*v['frames'] for v in scored)/max(total, 1), 'gateMaxMAE': 6.0,
              'scope': 'gameplay never seen when the packages were built; rules = the real open game on the Mac; pictures = Metal stored-view renderer on the Mac; '
                       '%s; compared rows 0-%d of 96; not the phone' % ('gun, model entities (flames, monsters) and screen tints drawn by the same Metal code the phone uses; doors, lifts, buttons and item boxes drawn at the places the game reported; sprites and the status bar are not drawn' if paks and not a.reference else 'gun and tints by the numpy reference; other moving things not drawn' if paks else 'static world only', rows-1)}
    result['verdict'] = 'PASSED' if result['framesDrawn'] == len(states) and result['meanAbsoluteError'] <= 6.0 else 'FAILED'
    (a.out/'bridge-play.json').write_text(json.dumps(result, indent=2)+'\n'); print(json.dumps(result, indent=1))


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__); sub = p.add_subparsers(dest='cmd', required=True)
    r = sub.add_parser('record'); r.add_argument('--capture', type=Path, required=True); r.add_argument('--out', type=Path, required=True)
    q = sub.add_parser('play'); q.add_argument('--bridge', type=Path, required=True); q.add_argument('--package', action='append', default=[])
    q.add_argument('--tool', type=Path, required=True); q.add_argument('--out', type=Path, required=True); q.add_argument('--content', type=Path); q.add_argument('--reference', action='store_true', help='draw the gun and tints with the numpy reference instead of the Metal renderer')
    q.add_argument('--normals', type=Path, default=Path(__file__).resolve().parents[2]/'ThirdParty/downloads/jsnow-phase0-tyrquake/tyrquake-67db338ff4d27fdbcead61d4e54938d758ae62cb/common/anorms.h')
    a = p.parse_args(); {'record': record, 'play': play}[a.cmd](a)
