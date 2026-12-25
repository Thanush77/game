"""SALTLINE: lays single new slices of the road's sheet into the folder that has it (road.json, road.bin, road-1.bin ...; also where it is shared out over several files).
python3 road_patch.py FOLDER PATCH       PATCH: patch.json (which slices, how many bytes each, the road's line) and patch.bin      python3 road_patch.py make PATCH ROAD.json WORK 52,53,54,55
25 December: slices 52 to 55 (road metres 6052 to 6100). The line the sheet is laid along swerved 1.8 m there, round a car that stood beside its lane; the edge line ran off the sheet's rim and was seen broken and double."""
import sys, os, json
def make(patch, road, work, which):
    os.makedirs(patch, exist_ok=True); b = [open(work + '/%03d.bin' % k, 'rb').read() for k in which]; assert len({len(x) for x in b}) == 1
    json.dump({'slices': which, 'bytes': len(b[0]), 'places': json.load(open(road))['places']}, open(patch + '/patch.json', 'w')); open(patch + '/patch.bin', 'wb').write(b''.join(b))
def lay(folder, patch):
    J = json.load(open(folder + '/road.json')); P = json.load(open(patch + '/patch.json')); size, each = P['bytes'], int(J.get('perFile') or J['slices'])
    assert len(J['places']) == len(P['places']), 'another sheet'; assert size == sum(((J['across'] >> l) + 7) // 8 * (((J['along'] >> l) + 7) // 8) * 16 for l in range(J['levels'])), 'another size'
    name = lambda f: folder + ('/road-%d.bin' % f if f else '/road.bin'); new = open(patch + '/patch.bin', 'rb').read()
    for n in {k // each for k in P['slices']}: assert os.path.getsize(name(n)) == size * min(each, J['slices'] - n * each), name(n)
    for i, k in enumerate(P['slices']):
        n = name(k // each); os.chmod(n, 0o644)
        with open(n, 'r+b') as f: f.seek(k % each * size); f.write(new[i * size:(i + 1) * size])
    J['places'] = P['places']; t = folder + '/road.json'; os.chmod(t, 0o644); json.dump(J, open(t + '.new', 'w')); os.replace(t + '.new', t); print('laid', P['slices'], 'into', folder)
if __name__ == '__main__':
    if sys.argv[1] == 'make': make(sys.argv[2], sys.argv[3], sys.argv[4], [int(x) for x in sys.argv[5].split(',')])
    else: lay(sys.argv[1], sys.argv[2])
