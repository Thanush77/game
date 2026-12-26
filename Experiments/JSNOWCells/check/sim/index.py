# The views' own numbers of pieces belong to the packs that were joined, not to the car files' index: with another pack's the driving pictures are torn into squares. index.py CARFILES-INDEX JOINED-INDEX
import json, sys
a, b = (json.load(open(p)) for p in sys.argv[1:3]); B = {v['name']: v for v in b['views']}; n = sum(v != B.get(v['name'], v) for v in a['views']); print('index: views that differ', n, 'of', len(a['views']), 'and', len(B)); print(a['views'][0], b['views'][0])
a['views'] = [B.get(v['name'], v) for v in a['views']]
for k in b:
    if k not in ('views', 'car') and a.get(k) != b[k]: print('index', k, a.get(k), '->', b[k]); a[k] = b[k]
json.dump(a, open(sys.argv[1], 'w'))
