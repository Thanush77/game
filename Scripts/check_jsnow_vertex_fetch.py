#!/usr/bin/env python3
"""Read original interleaved mesh attributes back from a vertex-only Metal probe.

This qualifies buffer conversion, not original GTA shaders, draw state or frames.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import plistlib
import struct
import subprocess
import time

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'Reports/local/jsnow-bakery-20261110'
def read(p): return json.loads(p.read_bytes())
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()


def expected(data, plan):
    assert len(data) == plan['vertexCount'] * plan['vertexStride']
    result = []
    for n in range(plan['vertexCount']):
        for attr in plan['attributes']:
            offset = n * plan['vertexStride'] + attr['offset']
            kind = attr['metalFormat']
            if kind in ('float2', 'float3'):
                values = list(struct.unpack_from('<' + 'f' * int(kind[-1]), data, offset))
                values += [0.0] * (3 - len(values)) + [1.0]
            else:
                assert kind == 'uchar4Normalized'
                values = [v / 255.0 for v in data[offset:offset + 4]]
            assert len(values) == 4 and all(math.isfinite(v) for v in values)
            result.extend(values)
    return result


def compare(raw, values):
    assert len(raw) == len(values) * 4
    largest = 0.0
    for (got,), wanted in zip(struct.iter_unpack('<f', raw), values, strict=True):
        assert math.isfinite(got)
        error = abs(got - wanted)
        # Permit at most one float32 rounding unit. Zero/one defaults are exact.
        expected_bits, = struct.unpack('<I', struct.pack('<f', wanted))
        actual_bits, = struct.unpack('<I', struct.pack('<f', got))
        if wanted in (0.0, 1.0): assert got == wanted, (got, wanted)
        else: assert abs(actual_bits - expected_bits) <= 1, (got, wanted)
        largest = max(largest, error)
    return largest


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--recipes', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    args = p.parse_args()
    recipes = read(args.recipes)
    assert recipes['status'] == 'ORIGINAL_MESH_VERTEX_OFFSETS_INDEX_BOUNDS_AND_SHADER_INPUT_RECIPES_BOUND_NOT_RENDERED'
    assert len(recipes['plans']) == 987 and not recipes['rejectedOriginalBindings']
    for n, digest in recipes['sourceSHA256'].items(): assert sha(ROOT / n) == digest, n
    material = read(BASE / 'original-static-materials-v2/receipt.json')
    matches = [p.parent for p in BASE.glob('original-static-meshes-v*/receipt.json') if sha(p) == material['meshReceiptSHA256']]
    assert len(matches) == 1
    mesh_dir = matches[0]; meshes = read(mesh_dir / 'receipt.json')
    assert recipes['inputReceiptSHA256'][mesh_dir.name] == sha(mesh_dir / 'receipt.json')
    for n, digest in meshes['artifactSHA256'].items(): assert sha(mesh_dir / n) == digest, n
    cases = {}
    for index, row in enumerate(recipes['plans']):
        plan = row['plan']
        signature = dict(stride=plan['vertexStride'], attributes=plan['attributes'])
        layout = hashlib.sha256(json.dumps(signature, sort_keys=True).encode()).hexdigest()
        key = hashlib.sha256((layout + plan['vertexSHA256']).encode()).hexdigest()
        path = mesh_dir / (plan['vertexSHA256'] + '.vertex')
        assert sha(path) == plan['vertexSHA256'] and path.stat().st_size == plan['vertexBytes']
        if key not in cases:
            cases[key] = dict(key=key, layoutKey=layout, vertexPath=str(path.resolve()), plan=plan, sourcePlanIndices=[])
        cases[key]['sourcePlanIndices'].append(index)
    rows = list(cases.values())
    # Independently calculated expected values stay outside the GPU process.
    wanted = [expected(Path(row['vertexPath']).read_bytes(), row['plan']) for row in rows]
    busy = {'clang', 'clang++', 'ld', 'make', 'cmake', 'xcodebuild', 'swiftc', 'swift-frontend', 'owned-startup'}
    assert not any(Path(n.strip()).name in busy for n in subprocess.check_output(['ps', '-Ao', 'comm='], text=True).splitlines())
    out = args.output.resolve();out.relative_to(ROOT / 'Reports/local');out.mkdir(parents=True, exist_ok=False)
    sources = ['Scripts/check_jsnow_vertex_fetch.py', 'jsnow/Bakery/VertexFetchReadback.mm']
    report = dict(status='INCOMPLETE', startedUTC=datetime.now(timezone.utc).isoformat(),
        recipesSHA256=sha(args.recipes), meshReceiptSHA256=sha(mesh_dir / 'receipt.json'),
        sourceSHA256={n: sha(ROOT / n) for n in sources}, commands=[], originalMeshRecipeCount=987,
        probeCaseCount=len(rows), gameFrameProduced=False, originalShaderExecuted=False,
        originalIndexedDrawExecuted=False, phoneUsed=False, gameplayQualified=False, fps120Qualified=False)
    (out / 'inputs.json').write_text(json.dumps(dict(cases=rows), indent=2) + '\n')
    def run(command, label):
        command = list(map(str, command));report['commands'].append(command)
        with (out / (label + '.stdout')).open('w') as so, (out / (label + '.stderr')).open('w') as se:
            subprocess.run(command, stdout=so, stderr=se, cwd=ROOT, check=True, timeout=120)
    lane = ROOT / 'Reports/local/wine-pipeline.log'
    with lane.open('a') as f: f.write('\nJSNOW ORIGINAL VERTEX FETCH sole Mac build/run lane ' + out.name + '\n')
    try:
        app = out / 'VertexFetchReadback.app';app.mkdir();exe = app / 'VertexFetchReadback'
        run(['xcrun', 'clang++', '-std=c++20', '-target', 'x86_64-apple-macos14.0', '-O2', '-fobjc-arc',
             '-fblocks', '-Wall', '-Wextra', '-Werror', ROOT / sources[1], '-framework', 'AppKit',
             '-framework', 'Metal', '-framework', 'Foundation', '-o', exe], 'build')
        (app / 'Info.plist').write_bytes(plistlib.dumps(dict(CFBundleIdentifier='local.JsnowVertexFetchReadback',
            CFBundleExecutable=exe.name, CFBundleName='Vertex Fetch Readback', CFBundlePackageType='APPL',
            CFBundleVersion='1', CFBundleShortVersionString='1.0', LSMinimumSystemVersion='14.0', LSUIElement=True)))
        run(['codesign', '--force', '--sign', '-', '--timestamp=none', app], 'sign')
        dest = out / 'driver.json'
        run(['open', '-n', app, '--args', '--input', str((out / 'inputs.json').resolve()), '--output', str(dest.resolve())], 'launch')
        deadline = time.monotonic() + 90
        while not dest.exists() and time.monotonic() < deadline: time.sleep(.25)
        assert dest.exists(), 'No bounded vertex readback report'
        driver = read(dest);report['driverResult'] = driver
        assert driver['passed'] and driver['probeVertexShaderExecuted']
        assert not driver['gameFrameProduced'] and not driver['originalShaderExecuted'] and not driver['rasterizationEnabled']
        assert len(driver['cases']) == len(rows)
        results, components = [], 0
        for row, data, values in zip(driver['cases'], rows, wanted, strict=True):
            assert row['passed'] and row['key'] == data['key']
            assert row['output'].startswith('fetch-') and Path(row['output']).name == row['output']
            raw = (out / row['output']).read_bytes()
            assert len(raw) == row['bytes']
            largest = compare(raw, values);components += len(values)
            results.append(dict(key=row['key'], components=len(values), maximumAbsoluteError=largest))
        # Corrupt the expected position and an expansion/colour component.
        rejected = []
        raw = (out / driver['cases'][0]['output']).read_bytes()
        for label, index in [('wrong-first-component', 0), ('wrong-fourth-component', 3)]:
            changed = wanted[0][:];changed[index] += 0.5
            try: compare(raw, changed)
            except AssertionError: rejected.append(label)
            else: raise AssertionError('Corrupt expected component admitted')
        report.update(status='ORIGINAL_MESH_VERTEX_FETCH_AND_COMPONENT_EXPANSION_READ_BACK_NOT_GAMEPLAY',
            componentResults=results, componentsCompared=components, alteredExpectationsRejected=rejected,
            vertexFormatConversionExecuted=True, probeVertexShaderExecuted=True)
        assert all(sha(ROOT / n) == digest for n, digest in report['sourceSHA256'].items())
    except BaseException as error:
        report['failure'] = type(error).__name__ + ': ' + str(error);raise
    finally:
        report['finishedUTC'] = datetime.now(timezone.utc).isoformat()
        report['artifactSHA256'] = {str(p.relative_to(out)): sha(p) for p in out.rglob('*') if p.is_file() and p.name != 'receipt.json'}
        (out / 'receipt.json').write_text(json.dumps(report, indent=2) + '\n')
        with lane.open('a') as f: f.write('JSNOW ORIGINAL VERTEX FETCH DONE ' + report['status'] + ' lane released\n')
    print(json.dumps({k: report.get(k) for k in ('status', 'probeCaseCount', 'componentsCompared')}))


if __name__ == '__main__': main()
