"""SALTLINE playback: the index of a folder of views (index.json), read by the phone (Playback.swift) and by mirror.py.
Usage: python3 index.py FOLDER"""
import json, sys, os, glob
d = sys.argv[1]; views = []; tests = []
for f in sorted(glob.glob(os.path.join(d, '*.json'))):
    if os.path.basename(f) == 'index.json': continue
    m = json.load(open(f))
    if m.get('kind') == 'view' and os.path.exists(os.path.join(d, m['name'] + '.astc')) and os.path.exists(os.path.join(d, m['name'] + '.d16')): views.append(m)
    elif m.get('kind') == 'test': tests.append(m)
views.sort(key=lambda m: m['s'])
head = {}
if views:
    v = views[0]; blk = open(os.path.join(d, v['name'] + '.astc'), 'rb').read(16)
    head = {'size': v['size'], 'grid': v['grid'], 'tanH': v['tanH'], 'tanV': v['tanV'], 'block': [blk[4], blk[5]]}
idx = {'version': 1, 'unit': 'metres, z up (the level\'s own axes; the engine multiplies by 39.37)', 'depth': {'coding': 'log16', 'near': 0.5, 'ratio': 40000.0, 'sky': 0},
       **head, 'views': [{'name': m['name'], 's': round(m['s'], 3), 'pos': m['pos'], 'right': m['right'], 'up': m['upv'], 'forward': m['forward']} for m in views],
       'tests': [m['name'] for m in tests]}
json.dump(idx, open(os.path.join(d, 'index.json'), 'w'))
size = sum(os.path.getsize(os.path.join(d, m['name'] + e)) for m in views for e in ('.astc', '.d16'))
print(len(views), 'views,', len(tests), 'test frames,', round(size / 1e6, 1), 'MB for the phone')
