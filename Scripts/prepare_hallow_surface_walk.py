#!/usr/bin/env python3
"""Put a sampled inspection walk into a fresh surface-bake work folder."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import shutil

import numpy as np

ROOT = Path(__file__).resolve().parents[1]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--source', type=Path, required=True)
    p.add_argument('--route', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    args = p.parse_args()
    source = args.source.resolve()
    out = args.output.resolve()
    out.relative_to(ROOT/'Reports/local')
    route = json.loads(args.route.read_text())
    if (route.get('status') != 'MESH_INSPECTION_ROUTE_NOT_GAMEPLAY' or
        route.get('gameplay') is not False or route['sourceWorldSHA256'] != sha(source/'world.json') or
        route['sourceGeometrySHA256'] != sha(source/'world.npz')):
        raise ValueError('route source binding mismatch')
    candidate = route['candidates'][route['selected']]
    points = np.asarray(candidate['positions'], dtype=float)
    if len(points) < 2 or points.ndim != 2 or points.shape[1] != 3 or not np.isfinite(points).all():
        raise ValueError('inspection route has no valid movement')
    out.mkdir(parents=True, exist_ok=False)
    work = out/'work'; work.mkdir()
    for name in ('world.npz', 'world.json', 'textures', 'surface'):
        src, dst = source/name, work/name
        if src.is_dir(): shutil.copytree(src, dst)
        else: shutil.copy2(src, dst)
    wfile = work/'world.json'; w = json.loads(wfile.read_text())
    path = []
    for a, b in zip(points[:-1], points[1:]):
        delta = b-a
        yaw = math.degrees(math.atan2(delta[1], delta[0]))
        # 1.6 m/s and 20 poses per second, as the normal scene importer.
        steps = max(1, int(round(np.linalg.norm(delta)/(1.6*39.37)*20)))
        for i in range(steps):
            path.append({'origin':(a+delta*i/steps).round(2).tolist(), 'angles':[0.0,yaw,0.0]})
    path.append({'origin':points[-1].round(2).tolist(), 'angles':path[-1]['angles']})
    w['route'] = {'path':path, 'stretches':[{'name':'walk','from':0,'to':len(path)}]}
    wfile.write_text(json.dumps(w, indent=2)+'\n')
    result = {'status':'CAMERA_ALIGNED_PROBES_NOT_REFRESHED', 'routeReceiptSHA256':sha(args.route),
              'sourceWorldSHA256':sha(source/'world.npz'), 'sourcePathSHA256':sha(source/'world.json'),
              'routeMetres':candidate['metres'], 'poses':len(path), 'gameplay':False,
              'originalGameModified':False, 'limitations':route['limitations']}
    (out/'receipt.json').write_text(json.dumps(result, indent=2)+'\n')
    print(json.dumps(result))


if __name__ == '__main__': main()
