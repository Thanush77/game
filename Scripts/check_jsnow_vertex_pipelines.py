#!/usr/bin/env python3
"""Check original interleaved recipes against the actual Mac Metal driver.

Creates pipeline states, never a command buffer or a draw. Resource values,
original render state, format readback and real scene execution remain separate.
"""
import argparse
import copy
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import plistlib
import subprocess
import time

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'Reports/local/jsnow-bakery-20261110'
def read(p): return json.loads(p.read_bytes())
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--recipes', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    a = p.parse_args()
    recipes = read(a.recipes)
    assert recipes['status'] == 'ORIGINAL_MESH_VERTEX_OFFSETS_INDEX_BOUNDS_AND_SHADER_INPUT_RECIPES_BOUND_NOT_RENDERED'
    for n, d in recipes['sourceSHA256'].items(): assert sha(ROOT / n) == d, n
    cohorts = [(BASE / 'original-draw-inputs-v1', BASE / 'original-draw-layout-v2', BASE / 'original-draw-resource-candidates-v1'),
               (BASE / 'material-draw-inputs-v2', BASE / 'material-draw-layout-v2', BASE / 'material-draw-resource-candidates-v2')]
    original_passes, layouts = [], {}
    for inputs, layout, libraries in cohorts:
        ip, lp, libs = [read(d / 'receipt.json') for d in (inputs, layout, libraries)]
        assert libs['status'] == 'ACTUAL_ORIGINAL_GTA_DRAW_STAGES_COMPILED_AND_RESOURCE_REGISTERS_CHECKED_NOT_RENDERED'
        assert libs['inputsReceiptSHA256'] == lp['inputsReceiptSHA256'] == sha(inputs / 'receipt.json')
        assert libs['layoutReceiptSHA256'] == sha(layout / 'receipt.json')
        assert recipes['inputReceiptSHA256'][inputs.name] == sha(inputs / 'receipt.json')
        assert recipes['inputReceiptSHA256'][layout.name] == sha(layout / 'receipt.json')
        for directory, proof in ((inputs, ip), (layout, lp), (libraries, libs)):
            for n, d in proof['sourceSHA256'].items(): assert sha(ROOT / n) == d, n
            for n, d in proof.get('artifactSHA256', {}).items(): assert sha(directory / n) == d, n
        original_passes.extend((entry, libraries) for entry in ip['passes'])
        for row in lp['programs']:
            key = row['programSHA256']
            if key in layouts: assert layouts[key] == row
            layouts[key] = row
    groups = {}
    for index, row in enumerate(recipes['plans']):
        matches = [(entry, libs) for entry, libs in original_passes if entry['fxc'] == row['effect']
                   and entry['technique'] == row['technique'] and entry['passIndex'] == row['passIndex']
                   and any(b['stage'] == 'vertex' and b['sha256'] == row['vertexProgramSHA256'] for b in entry['bindings'])]
        assert len(matches) == 1
        entry, libs = matches[0]
        vs = next(b['sha256'] for b in entry['bindings'] if b['stage'] == 'vertex')
        ps = next(b['sha256'] for b in entry['bindings'] if b['stage'] == 'pixel')
        recipe = row['plan']
        signature = dict(vs=vs, ps=ps, stride=recipe['vertexStride'], attributes=recipe['attributes'],
                         unused=recipe['unusedMissingAttributes'], system=recipe['systemInputs'])
        key = hashlib.sha256(json.dumps(signature, sort_keys=True).encode()).hexdigest()
        if key not in groups:
            groups[key] = dict(fxc=entry['fxc'], technique=entry['technique'], passIndex=entry['passIndex'],
                bindings=entry['bindings'], recipeKey=key, vertexRecipe=recipe, sourcePlanIndices=[], control=False,
                vertexLibraryPath=str((libs / 'macos' / (vs + '.metallib')).resolve()),
                pixelLibraryPath=str((libs / 'macos' / (ps + '.metallib')).resolve()))
        groups[key]['sourcePlanIndices'].append(index)
    candidates = list(groups.values())
    # Negative controls use the exact same original stages, with a missing
    # consumed position or an impossible one-byte stride. No substitute shader.
    control_base = next(row for row in candidates if any(v['semantic'] == 'POSITION' and v['consumedMask'] for v in row['vertexRecipe']['attributes']))
    for name in ('missing-consumed-position', 'impossible-stride'):
        row = copy.deepcopy(control_base)
        row['control'], row['recipeKey'], row['sourcePlanIndices'] = True, name, []
        if name == 'missing-consumed-position':
            row['vertexRecipe']['attributes'] = [v for v in row['vertexRecipe']['attributes'] if v['semantic'] != 'POSITION']
        else: row['vertexRecipe']['vertexStride'] = 1
        candidates.append(row)
    busy = {'clang', 'clang++', 'ld', 'make', 'cmake', 'xcodebuild', 'swiftc', 'swift-frontend', 'owned-startup'}
    assert not any(Path(n.strip()).name in busy for n in subprocess.check_output(['ps', '-Ao', 'comm='], text=True).splitlines())
    out = a.output.resolve()
    out.relative_to(ROOT / 'Reports/local')
    out.mkdir(parents=True, exist_ok=False)
    source_names = ['Scripts/check_jsnow_vertex_pipelines.py', 'jsnow/Bakery/ShaderOriginalVertexPipelineProof.mm']
    report = dict(status='INCOMPLETE', startedUTC=datetime.now(timezone.utc).isoformat(),
        sourceSHA256={n: sha(ROOT / n) for n in source_names}, recipesSHA256=sha(a.recipes),
        originalMeshRecipeCount=len(recipes['plans']), uniquePipelineCount=len(groups), commands=[],
        gpuDrawIssued=False, gameFrameProduced=False, vertexFormatConversionExecuted=False,
        originalRenderStatesQualified=False, phoneUsed=False, gameplayQualified=False, fps120Qualified=False)
    (out / 'inputs.json').write_text(json.dumps(dict(passes=candidates), indent=2) + '\n')
    (out / 'layouts.json').write_text(json.dumps(dict(programs=list(layouts.values())), indent=2) + '\n')
    def run(command, label):
        report['commands'].append(list(map(str, command)))
        with (out / (label + '.stdout')).open('w') as so, (out / (label + '.stderr')).open('w') as se:
            subprocess.run(command, stdout=so, stderr=se, cwd=ROOT, check=True, timeout=120)
    lane = ROOT / 'Reports/local/wine-pipeline.log'
    with lane.open('a') as f: f.write('\nJSNOW ORIGINAL VERTEX INPUT sole Mac build lane ' + out.name + '\n')
    try:
        app = out / 'OriginalVertexPipelineProof.app'
        app.mkdir()
        exe = app / 'OriginalVertexPipelineProof'
        run(['xcrun', 'clang++', '-std=c++20', '-target', 'x86_64-apple-macos14.0', '-O2', '-fobjc-arc',
             '-fblocks', '-Wall', '-Wextra', '-Werror', ROOT / source_names[1],
             '-framework', 'AppKit', '-framework', 'Metal', '-framework', 'Foundation', '-o', exe], 'build')
        (app / 'Info.plist').write_bytes(plistlib.dumps(dict(CFBundleIdentifier='local.JsnowOriginalVertexPipelines',
            CFBundleExecutable=exe.name, CFBundleName='Original Vertex Pipeline Proof', CFBundlePackageType='APPL',
            CFBundleVersion='1', CFBundleShortVersionString='1.0', LSMinimumSystemVersion='14.0', LSUIElement=True)))
        run(['codesign', '--force', '--sign', '-', '--timestamp=none', app], 'sign')
        dest = out / 'driver.json'
        run(['open', '-n', app, '--args', '--libraries', str(BASE.resolve()), '--inputs', str((out / 'inputs.json').resolve()),
             '--layouts', str((out / 'layouts.json').resolve()), '--output', str(dest.resolve())], 'launch')
        deadline = time.monotonic() + 60
        while not dest.exists() and time.monotonic() < deadline: time.sleep(.25)
        assert dest.exists(), 'No bounded Metal driver report'
        driver = read(dest)
        report['driverResult'] = driver
        assert len(driver['pipelines']) == len(candidates)
        controls = [row for row in driver['pipelines'] if row['control']]
        assert len(controls) == 2 and all(not row['passed'] for row in controls)
        normal = [row for row in driver['pipelines'] if not row['control']]
        report['pipelineInterfacesAccepted'] = sum(row['passed'] for row in normal)
        report['negativeControlsRejected'] = [row['recipeKey'] for row in controls]
        report['status'] = ('ORIGINAL_INTERLEAVED_VERTEX_PIPELINES_ACCEPTED_BY_METAL_NOT_DRAWN' if all(row['passed'] for row in normal)
                            else 'ORIGINAL_INTERLEAVED_VERTEX_PIPELINE_DRIVER_BOUNDARIES_RETAINED_NOT_DRAWN')
        assert not driver['gameDrawIssued'] and not driver['gameFrameProduced'] and not driver['vertexFormatConversionExecuted']
        assert all(sha(ROOT / n) == d for n, d in report['sourceSHA256'].items())
    except BaseException as error:
        report['failure'] = type(error).__name__ + ': ' + str(error)
        raise
    finally:
        report['finishedUTC'] = datetime.now(timezone.utc).isoformat()
        report['artifactSHA256'] = {str(p.relative_to(out)): sha(p) for p in out.rglob('*') if p.is_file() and p.name != 'receipt.json'}
        (out / 'receipt.json').write_text(json.dumps(report, indent=2) + '\n')
        with lane.open('a') as f: f.write('JSNOW ORIGINAL VERTEX INPUT DONE ' + report['status'] + ' lane released\n')
    print(json.dumps({k: report.get(k) for k in ('status', 'originalMeshRecipeCount', 'uniquePipelineCount', 'pipelineInterfacesAccepted', 'negativeControlsRejected')}))


if __name__ == '__main__': main()
