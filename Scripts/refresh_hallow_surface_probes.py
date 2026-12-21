#!/usr/bin/env python3
"""Refresh only light probes for the floor-aligned GTA scene diagnostic."""
import hashlib
import argparse
import json
import os
from pathlib import Path
import sys
import time

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'Experiments/ProvingGround/world'))
import surface_bake as surface

DEST = ROOT / 'Reports/local/hallow-gta-surface-20261210/downtown-diagnostic-v2'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=DEST)
    args = parser.parse_args()
    import drjit as dr
    dr.set_thread_count(2)
    dest = args.output.resolve(); dest.relative_to(ROOT / 'Reports/local')
    work = dest / 'work'; receipt_path = dest / 'receipt.json'
    receipt = json.loads(receipt_path.read_text())
    if receipt.get('status') != 'CAMERA_ALIGNED_PROBES_NOT_REFRESHED':
        raise ValueError('expected a newly aligned diagnostic')
    world, _ = surface.area_settings(work)
    tiles = json.loads((work/'surface/tiles.json').read_text())['tiles']
    lighter = surface.Lighter(work); rng = np.random.default_rng(45); records = []
    for tile in tiles:
        t0 = time.time(); path = work/'surface'/f'{tile["name"]}.light.npz'
        with np.load(path, allow_pickle=False) as original:
            arrays = {key: original[key].copy() for key in original.files}
        old_light = hashlib.sha256(arrays['light'].tobytes()).hexdigest()
        points = surface.probe_points(lighter, tile, world)
        probes = np.zeros((len(points), 22), np.float32)
        if len(points):
            probes[:, :3] = points
            probes[:, 3] = lighter.sun(points, np.tile([0, 0, 1.0], (len(points), 1)).astype(np.float32))
            for k, direction in enumerate(([1, 0, 0], [-1, 0, 0], [0, 1, 0], [0, -1, 0], [0, 0, 1], [0, 0, -1])):
                d = np.array(direction, np.float32)
                probes[:, 4 + 3*k:7 + 3*k] = lighter.irradiance(points - d * 0.6, np.tile(d, (len(points), 1)), 16, rng)
        arrays['probes'] = probes
        tmp = path.with_name(path.name + '.tmp.npz')
        np.savez_compressed(tmp, **arrays); os.replace(tmp, path)
        with np.load(path, allow_pickle=False) as check:
            if hashlib.sha256(check['light'].tobytes()).hexdigest() != old_light:
                raise ValueError('light atlas changed unexpectedly')
        records.append({'tile': tile['name'], 'probes': len(points), 'atlasSHA256': old_light,
                        'probeSHA256': hashlib.sha256(probes.tobytes()).hexdigest(), 'seconds': round(time.time()-t0, 2)})
        print(tile['name'], 'probes', len(points), 'seconds', records[-1]['seconds'], flush=True)
    receipt.update(status='CAMERA_ALIGNED_PROBES_REFRESHED', probes=records)
    receipt_path.write_text(json.dumps(receipt, indent=2)+'\n')


if __name__ == '__main__':
    main()
