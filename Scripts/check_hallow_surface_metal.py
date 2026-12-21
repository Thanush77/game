#!/usr/bin/env python3
"""Render a prepared surface with HALLOW's actual Metal code on this Mac.

Offline preparation evidence only: no Telegram, device, FPS or gameplay claims.
Run on the sole build lane. OUTPUT must be a new directory.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def digest(data):
    return hashlib.sha256(data).hexdigest()


def source():
    sources = ROOT / 'Experiments/JSNOWCells/Sources'
    core = (sources / 'Core.swift').read_text()
    surface = (sources / 'Surface.swift').read_text()
    template = (ROOT / 'Scripts/render_hallow_surface_metal.swift').read_text()
    pieces = {
        '// INSERT_INFLATE': core[core.index('func inflateRaw'):core.index('final class Pack')],
        '// INSERT_VIEW_CAMERA': core[core.index('struct ViewCamera'):core.index('let shaderSource')],
        '// INSERT_REGION_STORE': core[core.index('final class RegionStore'):core.index('struct CellUniforms')],
        '// INSERT_SURFACE_WORLD': surface[surface.index('struct SurfaceUniforms'):surface.index('// MARK: - Contact shadows')],
    }
    for marker, body in pieces.items():
        if template.count(marker) != 1:
            raise ValueError(f'expected exactly one source marker: {marker}')
        template = template.replace(marker, body)
    return template, {marker: digest(body.encode()) for marker, body in pieces.items()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('package', type=Path)
    parser.add_argument('cameras', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    os.umask(0o077)
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=False)
    generated, bindings = source()
    swift = out / 'SurfaceMetal.swift'
    swift.write_text(generated)
    (out / 'source-bindings.json').write_text(json.dumps(bindings, indent=2) + '\n')
    binary = out / 'surface-metal'
    commands = [
        ['xcrun', 'swiftc', '-O', str(swift), '-o', str(binary)],
        [str(binary), str(args.package.resolve()), str(args.cameras.resolve()), str(out / 'frames')],
    ]
    receipt = {'sourceBindings': bindings, 'generatedSHA256': digest(swift.read_bytes()),
               'phoneRun': False, 'gameplay': False, 'commands': []}
    try:
        for index, command in enumerate(commands):
            log = out / f'command-{index}.log'
            row = {'argv': command, 'log': log.name}
            receipt['commands'].append(row)
            with log.open('wb') as stream:
                try:
                    result = subprocess.run(command, cwd=ROOT, stdout=stream, stderr=subprocess.STDOUT,
                                            timeout=180 if index == 0 else 130, check=False)
                    row['exitCode'] = result.returncode
                except subprocess.TimeoutExpired:
                    row['timeout'] = True
                    raise RuntimeError(f'command {index} timed out; inspect {log}')
            row['logSHA256'] = digest(log.read_bytes())
            if result.returncode:
                raise RuntimeError(f'command {index} failed ({result.returncode}); inspect {log}')
        receipt['status'] = 'MAC_METAL_SURFACE_SMOKE_PASS'
    except Exception as error:
        receipt['status'] = 'FAILED'
        receipt['error'] = str(error)
    finally:
        receipt['artifacts'] = {str(p.relative_to(out)): digest(p.read_bytes())
                                for p in out.rglob('*') if p.is_file() and p.name != 'receipt.json'}
        (out / 'receipt.json').write_text(json.dumps(receipt, indent=2) + '\n')
    print(json.dumps({'status': receipt['status'], 'receipt': str(out / 'receipt.json')}))
    return 0 if receipt['status'].endswith('_PASS') else 2


if __name__ == '__main__':
    sys.exit(main())
