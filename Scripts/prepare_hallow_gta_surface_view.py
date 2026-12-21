#!/usr/bin/env python3
"""Prepare a floor-aligned *diagnostic* camera for the imported GTA subset.

Only a fresh report directory is written. The world and original game inputs
are untouched. This changes the inspection camera, not game navigation/rules.
The caller must refresh lighting probes before packaging the new camera path.
"""
import hashlib
import json
from pathlib import Path
import shutil

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'Reports/local/hallow-gta-surface-20261210/downtown-diagnostic-v1/work'
DEST = ROOT / 'Reports/local/hallow-gta-surface-20261210/downtown-diagnostic-v2'


def floor_at(triangles, x, y, top):
    """Highest triangle intersection under top, using the source mesh."""
    a, b, c = triangles[:, 0], triangles[:, 1], triangles[:, 2]
    lo, hi = triangles[:, :, :2].min(1), triangles[:, :, :2].max(1)
    den = (b[:, 1]-c[:, 1])*(a[:, 0]-c[:, 0]) + (c[:, 0]-b[:, 0])*(a[:, 1]-c[:, 1])
    ids = np.flatnonzero((np.abs(den) > 1e-7) & (lo[:, 0] <= x) & (hi[:, 0] >= x) & (lo[:, 1] <= y) & (hi[:, 1] >= y))
    d = den[ids]
    u = ((b[ids, 1]-c[ids, 1])*(x-c[ids, 0]) + (c[ids, 0]-b[ids, 0])*(y-c[ids, 1])) / d
    v = ((c[ids, 1]-a[ids, 1])*(x-c[ids, 0]) + (a[ids, 0]-c[ids, 0])*(y-c[ids, 1])) / d
    w = 1-u-v
    good = (u >= 0) & (v >= 0) & (w >= 0)
    heights = (u*a[ids, 2]+v*b[ids, 2]+w*c[ids, 2])[good]
    heights = heights[np.isfinite(heights) & (heights <= top)]
    if not len(heights):
        raise ValueError(f'no original scene floor below ({x:.2f}, {y:.2f}, {top:.2f})')
    return float(heights.max())


def main():
    out = DEST.resolve(); out.relative_to(ROOT / 'Reports/local'); out.mkdir(exist_ok=False)
    work = out / 'work'; work.mkdir()
    for name in ('world.npz', 'world.json', 'textures', 'surface'):
        src, dst = SOURCE / name, work / name
        if src.is_dir(): shutil.copytree(src, dst)
        else: shutil.copy2(src, dst)
    wfile = work / 'world.json'; w = json.loads(wfile.read_text())
    with np.load(work / 'world.npz', allow_pickle=False) as z:
        triangles = np.concatenate([z[f'v{i}'][z[f'f{i}']] for i in range(len(z['parts']))])
    old = [p['origin'][:] for p in w['route']['path']]
    assert triangles.shape == (125858, 3, 3) and len(old) >= 2
    floors = []
    for pose in w['route']['path']:
        x, y, eye = pose['origin']
        floor = floor_at(triangles, x, y, eye + 2 * 39.37)
        floors.append(floor)
        pose['origin'][2] = round(floor + 64, 2)  # existing on-foot eye height in inches
    wfile.write_text(json.dumps(w, indent=2)+'\n')
    receipt = {'status': 'CAMERA_ALIGNED_PROBES_NOT_REFRESHED',
               'sourceWorldSHA256': hashlib.sha256((SOURCE / 'world.npz').read_bytes()).hexdigest(),
               'sourcePathSHA256': hashlib.sha256((SOURCE / 'world.json').read_bytes()).hexdigest(),
               'oldFirstEyeInches': old[0], 'newFirstEyeInches': w['route']['path'][0]['origin'],
               'floorMinMaxInches': [min(floors), max(floors)], 'eyeHeightInches': 64,
               'points': len(old), 'originalGameModified': False, 'gameplay': False}
    (out / 'receipt.json').write_text(json.dumps(receipt, indent=2)+'\n')
    print(json.dumps(receipt, indent=2))


if __name__ == '__main__':
    main()
