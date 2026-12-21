"""Plan milestone 6 for the stored-view engine: whole-level packages become a small base file plus region files that the
phone streams from Telegram into a cache of at most 1 GB, ahead of the player.

split     PACKAGE OUT [--region X Y Z]   base.jsnw (everything except the stored views) + regions/*.jsnr + manifest.json
join      OUT PACKAGE                    rebuild the original package from the split files (must be byte-identical)
simulate  OUT POSES [--budget-mb N] [--mbps N] [--ahead S] [--speed U]
                                         replay a recorded camera path against the region cache: what had to be fetched,
                                         when, peak cache size, and every moment a needed stored view was not there (a stall)

Formats
  base.jsnw   the original 'JSNW' file with the stored-view blobs removed. Its JSON header keeps every original field; each
              cell entry gains "r": region name, "rc": [offset, length] and "rd": [offset, length] inside that region file,
              and keeps its original "c"/"d" so join can restore the exact original bytes. Header gains "streamed":
              {"region": [X, Y, Z], "regions": {name: {"bytes": n, "sha256": h, "cells": n}}, "dataBytes": n}.
  NAME.jsnr   'JSNR', u32 version 1, then the region's colour and depth blobs back to back (still raw deflate, unchanged).
A region holds the lattice keys k with floor(k / region) == its index, so a region is a box of X*Y*Z lattice points.
"""
import argparse, hashlib, json, math, struct, sys
from collections import OrderedDict
from pathlib import Path


def read_package(path):
    raw = Path(path).read_bytes()
    if raw[:4] != b'JSNW': raise SystemExit(f'{path}: not a JSNW package')
    version, hl = struct.unpack('<II', raw[4:12]); start = 12 + hl
    return version, json.loads(raw[12:start]), raw, start


def write_jsnw(path, version, header, blob):
    hj = json.dumps(header, separators=(',', ':')).encode()
    Path(path).write_bytes(b'JSNW' + struct.pack('<II', version, len(hj)) + hj + blob)


def region_name(key, size): return '_'.join(str(math.floor(k / s)) for k, s in zip(key, size))
def sha(b): return hashlib.sha256(b).hexdigest()


def split(package, out, size):
    version, header, raw, start = read_package(package)
    cells = header['cells']; out = Path(out); (out/'regions').mkdir(parents=True, exist_ok=True)
    # Data that is not a stored view (palette, occupancy, mesh, movers, ...) stays in the base, at its original offsets.
    view_spans = sorted([tuple(c['c']) for c in cells] + [tuple(c['d']) for c in cells])
    first_view = view_spans[0][0] if view_spans else len(raw) - start
    end = 0
    for o, n in view_spans:
        if o != (view_spans[0][0] if end == 0 else end): raise SystemExit('stored views are not one contiguous block; this splitter expects pack.py layout')
        end = o + n
    if end != len(raw) - start: raise SystemExit('data after the stored views; this splitter expects pack.py layout')
    groups = OrderedDict()
    for c in cells: groups.setdefault(region_name(c['k'], size), []).append(c)
    regions = {}
    for name, members in groups.items():
        body = bytearray(b'JSNR' + struct.pack('<I', 1))
        for c in members:
            col = raw[start + c['c'][0]: start + c['c'][0] + c['c'][1]]; dep = raw[start + c['d'][0]: start + c['d'][0] + c['d'][1]]
            c['r'] = name; c['rc'] = [len(body), len(col)]; body += col; c['rd'] = [len(body), len(dep)]; body += dep
        (out/'regions'/f'{name}.jsnr').write_bytes(body)
        regions[name] = {'bytes': len(body), 'sha256': sha(body), 'cells': len(members)}
    # The original header text is kept as it was written (number formatting, spacing), right after the shared data,
    # so join gives back the exact original bytes.
    original_header = raw[12:start]
    header['streamed'] = {'region': list(size), 'regions': regions, 'dataBytes': len(raw) - start, 'originalSHA256': sha(raw),
                          'originalHeader': [first_view, len(original_header)]}
    write_jsnw(out/'base.jsnw', version, header, raw[start:start + first_view] + original_header)
    sizes = sorted(r['bytes'] for r in regions.values())
    manifest = {'kind': 'jsnow-streamed-level', 'base': {'file': 'base.jsnw', 'bytes': (out/'base.jsnw').stat().st_size, 'sha256': sha((out/'base.jsnw').read_bytes())},
                'regionSize': list(size), 'regions': {k: {'file': f'regions/{k}.jsnr', **v} for k, v in regions.items()},
                'originalPackage': {'bytes': len(raw), 'sha256': sha(raw)},
                'regionBytes': {'min': sizes[0], 'median': sizes[len(sizes)//2], 'max': sizes[-1], 'total': sum(sizes)}}
    (out/'manifest.json').write_text(json.dumps(manifest, indent=1))
    return manifest


def load_split(out):
    out = Path(out); version, header, raw, start = read_package(out/'base.jsnw')
    if 'streamed' not in header: raise SystemExit('base.jsnw has no "streamed" section')
    return version, header, raw[start:], out


def join(out, package):
    version, header, base_data, out = load_split(out)
    s = header.pop('streamed'); oh = s['originalHeader']; original_header = base_data[oh[0]:oh[0] + oh[1]]
    data = bytearray(base_data[:oh[0]]); data += bytes(s['dataBytes'] - len(data))
    cache = {}
    for c in header['cells']:
        name = c.pop('r'); rc = c.pop('rc'); rd = c.pop('rd')
        if name not in cache:
            body = (out/'regions'/f'{name}.jsnr').read_bytes()
            if sha(body) != s['regions'][name]['sha256']: raise SystemExit(f'region {name} is damaged (sha256 mismatch)')
            cache[name] = body
        body = cache[name]
        data[c['c'][0]:c['c'][0] + c['c'][1]] = body[rc[0]:rc[0] + rc[1]]
        data[c['d'][0]:c['d'][0] + c['d'][1]] = body[rd[0]:rd[0] + rd[1]]
    Path(package).write_bytes(b'JSNW' + struct.pack('<II', version, len(original_header)) + original_header + bytes(data))
    rebuilt = Path(package).read_bytes()
    return sha(rebuilt) == s['originalSHA256'], len(rebuilt)


def needed_keys(eye, grid, reach):
    """Lattice keys whose stored views the phone may draw at this eye: Core.swift's Pack.choose looks within two steps."""
    b = [round(e / g) for e, g in zip(eye, grid)]
    return [(b[0]+dx, b[1]+dy, b[2]+dz) for dx in range(-reach, reach+1) for dy in range(-reach, reach+1) for dz in range(-reach, reach+1)]


def simulate(out, poses_file, budget_mb, mbps, ahead_s, speed, reach=2, prefetch=3, draw=6):
    """Replay a camera path. Time per path step comes from the recording when it has times, else from --speed (units/s).
    The fetcher downloads one region at a time at --mbps, nearest-first: first the regions the view needs now (reach),
    then the ring around it (prefetch), then the regions on the line of travel --ahead seconds out."""
    _, header, _, _ = load_split(out)
    s = header['streamed']; size = s['region']; grid = header['grid']; regions = s['regions']
    have = {tuple(c['k']) for c in header['cells']}; region_of = {tuple(c['k']): c['r'] for c in header['cells']}
    p = json.loads(Path(poses_file).read_text()); path = [q['origin'] for q in p['path']]
    times = [q.get('time') for q in p['path']]
    if any(t is None for t in times):
        times = [0.0]
        for a, b in zip(path, path[1:]): times.append(times[-1] + math.dist(a, b) / speed)
    budget = budget_mb * 2**20; rate = mbps * 2**20
    cache = OrderedDict(); used = 0; queue = []; done_at = 0.0; in_flight = None; pinned = set()
    stats = {'steps': len(path), 'stalledSteps': 0, 'stalledViews': 0, 'viewsDrawn': 0, 'fetched': 0, 'fetchedBytes': 0, 'evicted': 0, 'peakCacheBytes': 0}
    def want(eye, r):
        return [region_of[k] for k in needed_keys(eye, grid, r) if k in have]
    def drawn(eye):
        # The stored views the phone actually draws: the nearest few (Pack.choose takes up to 6 within two steps).
        ks = sorted((k for k in needed_keys(eye, grid, reach) if k in have), key=lambda k: sum((k[j]*grid[j]-eye[j])**2 for j in range(3)))
        return ks[:draw]
    def start_next(at):
        nonlocal in_flight, done_at
        in_flight = queue.pop(0) if queue else None
        if in_flight: done_at = at + regions[in_flight]['bytes'] / rate
    # 0. Loading screen: the regions around the starting point are fetched before play begins.
    queue = list(dict.fromkeys(want(path[0], prefetch))); load = 0.0
    for r in queue: cache[r] = regions[r]['bytes']; used += regions[r]['bytes']; load += regions[r]['bytes']
    stats['preloadMB'] = round(load / 2**20, 1); stats['preloadSeconds'] = round(load / rate, 1); stats['fetchedBytes'] = 0; queue = []
    for i, (eye, t) in enumerate(zip(path, times)):
        # 1. downloads that finished by now go into the cache; the least recently used regions leave when it is over budget,
        #    never one that the current view needs (pinned)
        while in_flight and done_at <= t:
            name = in_flight; cache[name] = regions[name]['bytes']; used += regions[name]['bytes']
            stats['fetched'] += 1; stats['fetchedBytes'] += regions[name]['bytes']
            for old in list(cache):
                if used <= budget: break
                if old in pinned or old == name: continue
                used -= cache.pop(old); stats['evicted'] += 1
            stats['peakCacheBytes'] = max(stats['peakCacheBytes'], used)
            start_next(done_at)
        # 2. what is drawn now
        now = want(eye, reach); pinned = set(now)
        views = drawn(eye); missing = [k for k in views if region_of[k] not in cache]
        for r in pinned & set(cache): cache.move_to_end(r)
        stats['viewsDrawn'] += len(views); stats['stalledViews'] += len(missing); stats['stalledSteps'] += bool(missing)
        # 3. the download plan, nearest first: what the view needs now, the ring around it, then ahead along the motion
        vel = [0.0, 0.0, 0.0]
        if i + 1 < len(path) and times[i+1] > t: vel = [(b - a) / (times[i+1] - t) for a, b in zip(eye, path[i+1])]
        plan = list(dict.fromkeys(now + want(eye, prefetch) + want([e + v * ahead_s for e, v in zip(eye, vel)], prefetch)))
        queue = [r for r in plan if r not in cache and r != in_flight]
        if not in_flight: start_next(t)
    duration = times[-1] - times[0] if len(times) > 1 else 0
    stats.update({'seconds': round(duration, 2), 'budgetMB': budget_mb, 'linkMBps': mbps, 'aheadSeconds': ahead_s,
                  'averageMBpsNeeded': round(stats['fetchedBytes'] / 2**20 / duration, 2) if duration else None,
                  'stalledStepShare': round(stats['stalledSteps'] / max(1, len(path)), 4), 'peakCacheMB': round(stats['peakCacheBytes'] / 2**20, 1)})
    return stats


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); sub = a.add_subparsers(dest='cmd', required=True)
    s = sub.add_parser('split'); s.add_argument('package'); s.add_argument('out'); s.add_argument('--region', type=int, nargs=3, default=[4, 4, 2])
    j = sub.add_parser('join'); j.add_argument('out'); j.add_argument('package')
    m = sub.add_parser('simulate'); m.add_argument('out'); m.add_argument('poses'); m.add_argument('--budget-mb', type=float, default=1024)
    m.add_argument('--mbps', type=float, default=8); m.add_argument('--ahead', type=float, default=2); m.add_argument('--speed', type=float, default=320)
    x = a.parse_args()
    if x.cmd == 'split': print(json.dumps(split(x.package, x.out, x.region)['regionBytes']))
    elif x.cmd == 'join': ok, n = join(x.out, x.package); print('identical' if ok else 'DIFFERENT', n); sys.exit(0 if ok else 1)
    else: print(json.dumps(simulate(x.out, x.poses, x.budget_mb, x.mbps, x.ahead, x.speed), indent=1))


if __name__ == '__main__': main()
