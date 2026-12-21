#!/usr/bin/env python3
"""Exercise the compiled production-surface harness against bad asset fixtures.

Local diagnostic copies only; the original package stays byte-for-byte intact.
Requires a successful check_hallow_surface_metal.py build on the sole build lane.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import struct
import subprocess


def sha(data):
    return hashlib.sha256(data).hexdigest()


def verify(binary, package, cameras, output):
    output.mkdir(parents=True, exist_ok=False)
    original = (package/'base.jsnw').read_bytes()
    size = struct.unpack_from('<I', original, 8)[0]
    header = json.loads(original[12:12+size])
    material_id = header['surface']['tiles'][0]['materials'][0]
    region = header['surface']['materials'][material_id]['region']
    if Path(region).name != region or region in ('.', '..'):
        raise ValueError('invalid fixture region')
    hashes = {p.name: sha(p.read_bytes()) for p in (package/'regions').iterdir() if p.is_file()}
    rows = []
    for kind in ['invalid-image', 'changed-digest', 'same-size-corruption', 'missing-region', 'cold-corrupted-region',
                 'invalid-region-key', 'invalid-region-hash', 'negative-region-length']:
        fixture = output/kind
        (fixture/'regions').mkdir(parents=True)
        for p in (package/'regions').iterdir():
            if p.name != region+'.jsnr':
                os.link(p, fixture/'regions'/p.name)
        damaged = b'not an image: surface decoder rejection fixture'
        if kind in ('same-size-corruption', 'cold-corrupted-region'):
            damaged = bytearray((package/'regions'/f'{region}.jsnr').read_bytes())
            damaged[0] ^= 1
            damaged = bytes(damaged)
        h = json.loads(json.dumps(header))
        if kind != 'missing-region':
            (fixture/'regions'/f'{region}.jsnr').write_bytes(damaged)
        if kind == 'invalid-image':
            h['streamed']['regions'][region].update(bytes=len(damaged), sha256=sha(damaged))
        if kind.startswith('invalid-region-') or kind == 'negative-region-length':
            (fixture/'regions'/f'{region}.jsnr').write_bytes((package/'regions'/f'{region}.jsnr').read_bytes())
            if kind == 'invalid-region-key':
                h['streamed']['regions']['../outside'] = dict(h['streamed']['regions'][region])
            elif kind == 'invalid-region-hash':
                h['streamed']['regions'][region]['sha256'] = 'g' * 64
            else:
                h['streamed']['regions'][region]['bytes'] = -1
        encoded = json.dumps(h, separators=(',', ':')).encode()
        (fixture/'base.jsnw').write_bytes(original[:8] + struct.pack('<I', len(encoded)) + encoded + original[12+size:])
        chosen_cameras = cameras
        if kind == 'cold-corrupted-region':
            views = json.loads(cameras.read_text()); views[0]['coldCache'] = True
            chosen_cameras = fixture/'cameras.json'; chosen_cameras.write_text(json.dumps(views))
        command = [str(binary.resolve()), str(fixture.resolve()), str(chosen_cameras.resolve()), str((fixture/'frames').resolve())]
        log = fixture/'run.log'
        with log.open('wb') as stream:
            result = subprocess.run(command, stdout=stream, stderr=subprocess.STDOUT, timeout=130, check=False)
        text = log.read_text()
        row = {'case': kind, 'exitCode': result.returncode, 'logSHA256': sha(log.read_bytes())}
        if kind == 'invalid-image':
            load = json.loads((fixture/'frames/load-00.json').read_text())
            row['load'] = load
            passed = result.returncode == 2 and not load['complete'] and load['materialErrors'] == 1 and 'surface assets incomplete' in text
        elif kind == 'cold-corrupted-region':
            load = json.loads((fixture/'frames/load-00.json').read_text())
            row['load'] = load
            passed = result.returncode == 2 and not load['complete'] and load['regionRejected'] >= 1 and 'surface assets incomplete' in text
        elif kind.startswith('invalid-region-') or kind == 'negative-region-length':
            passed = result.returncode == 2 and 'incomplete or invalid' in text
        else:
            passed = result.returncode == 2 and 'missing or changed region' in text
        row['passed'] = passed
        rows.append(row)
    unchanged = original == (package/'base.jsnw').read_bytes() and all(
        sha((package/'regions'/name).read_bytes()) == digest for name, digest in hashes.items())
    receipt = {'cases': rows, 'originalUnchanged': unchanged,
               'passed': unchanged and all(r['passed'] for r in rows), 'phoneRun': False, 'gameplay': False,
               'note': 'Mutated local loader fixtures, not distributable game packages.'}
    (output/'receipt.json').write_text(json.dumps(receipt, indent=2) + '\n')
    print(json.dumps(receipt))
    return 0 if receipt['passed'] else 2


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('binary', type=Path)
    parser.add_argument('package', type=Path)
    parser.add_argument('cameras', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    os.umask(0o077)
    raise SystemExit(verify(args.binary, args.package, args.cameras, args.output))
