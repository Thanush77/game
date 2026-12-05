#!/usr/bin/env python3
"""Join all qualified original shader passes to the preserved original materials.

Extends the earlier default-only recipe with the qualified grass/sky cohorts.
No new material parser, invented constants, zero-filled buffers or GPU draw.
"""
import argparse
from dataclasses import asdict
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'Reports/local/jsnow-bakery-20261110'
sys.path.insert(0, str(ROOT / 'jsnow/Bakery'))
from rpf_archive import UnsupportedRPF
from rpf_material import Material, Parameter
from rpf_material_binding import binding_plan
from rage_fxc_effect import name_hash
from check_jsnow_original_materials import serialise
def read(p): return json.loads(p.read_bytes())
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()


def restore(row):
    values = {k: v for k, v in row.items() if k != 'resource'}
    values['raw_shader'] = bytes.fromhex(values['raw_shader'])
    parameters = []
    for source in values['parameters']:
        value = dict(source)
        for key in ('raw_descriptor', 'vector_bits'): value[key] = bytes.fromhex(value[key])
        parameters.append(Parameter(**value))
    values['parameters'] = tuple(parameters)
    material = Material(**values)
    assert dict(resource=row['resource'], **serialise(asdict(material))) == row
    return material


def verify(folder, receipt):
    for name, digest in receipt['sourceSHA256'].items(): assert sha(ROOT / name) == digest, name
    for name, digest in receipt.get('artifactSHA256', {}).items(): assert sha(folder / name) == digest, name


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output', type=Path, required=True)
    args = p.parse_args()
    materials_path = BASE / 'original-static-materials-v2/receipt.json';materials = read(materials_path)
    prior_path = BASE / 'original-material-bindings-v2/receipt.json';prior = read(prior_path)
    assert prior['materialReceiptSHA256'] == sha(materials_path) and len(prior['controls']) == 8
    verify(materials_path.parent, materials);verify(prior_path.parent, prior)
    inputs, layouts, proofs = [], {}, [materials_path, prior_path]
    for source_name, layout_name in (('original-draw-inputs-v1', 'original-draw-layout-v2'),
                                      ('material-draw-inputs-v2', 'material-draw-layout-v2')):
        ip, lp = BASE / source_name / 'receipt.json', BASE / layout_name / 'receipt.json'
        source, layout = read(ip), read(lp)
        verify(ip.parent, source);verify(lp.parent, layout)
        assert layout['inputsReceiptSHA256'] == sha(ip)
        assert source['intakeReceiptSHA256'] == materials['intakeReceiptSHA256']
        inputs.extend(source['passes']);proofs.extend((ip, lp))
        for entry in layout['programs']:
            key = entry['programSHA256']
            if key in layouts: assert layouts[key] == entry['layout']
            layouts[key] = entry['layout']
    passes = {}
    for entry in inputs: passes.setdefault(name_hash(Path(entry['fxc']).stem), []).append(entry)
    old = {(v['resource'], v['materialAddress'], v['programSHA256']): v['plan'] for v in prior['plans']}
    out = args.output.resolve();out.relative_to(ROOT / 'Reports/local');out.mkdir(parents=True, exist_ok=False);out.chmod(0o700)
    names = {name for path in proofs for name in read(path)['sourceSHA256']}
    names.add('Scripts/prepare_jsnow_all_material_bindings.py')
    report = dict(status='INCOMPLETE', startedUTC=datetime.now(timezone.utc).isoformat(),
        inputReceiptSHA256={str(path.relative_to(ROOT)): sha(path) for path in proofs},
        sourceSHA256={name: sha(ROOT / name) for name in sorted(names)}, plans=[], rejectedBindings=[],
        missingShaderFamilies=[], legacyDefaultPlansCompared=0, qualificationReusedNotRerun=True,
        materialParserChanged=False, bindingModuleChanged=False, originalAssetsModified=False,
        gameValuesInvented=False, unboundConstantBuffersZeroFilled=False, constantBuffersAssembled=False,
        actualRuntimeTechniqueSelectionQualified=False, gpuDrawIssued=False, sceneQualified=False,
        phoneUsed=False, fps120Qualified=False, phone10PercentQualified=False)
    try:
        legacy_seen = set()
        for row in materials['materials']:
            material = restore(row)
            if material.shader_hash not in passes:
                report['missingShaderFamilies'].append(dict(resource=row['resource'], materialAddress=material.address,
                                                            shaderHash=material.shader_hash));continue
            for entry in passes[material.shader_hash]:
                for binding in entry['bindings']:
                    identity = dict(resource=row['resource'], materialAddress=material.address,
                        shaderHash=material.shader_hash, effect=entry['fxc'], technique=entry['technique'],
                        passIndex=entry['passIndex'], programSHA256=binding['sha256'], stage=binding['stage'])
                    assert binding['sha256'] in layouts
                    try: plan = binding_plan(material, entry, layouts[binding['sha256']])
                    except UnsupportedRPF as error:
                        report['rejectedBindings'].append(dict(**identity, reason=str(error)));continue
                    report['plans'].append(dict(**identity, plan=plan))
                    key = row['resource'], material.address, binding['sha256']
                    if key in old:
                        assert old[key] == plan
                        legacy_seen.add(key)
        assert legacy_seen == set(old) and len(legacy_seen) == 128
        report['legacyDefaultPlansCompared'] = len(legacy_seen)
        report['shaderFamiliesPrepared'] = sorted({v['shaderHash'] for v in report['plans']})
        report['knownConstantSpans'] = sum(len(v['plan']['knownConstantSpans']) for v in report['plans'])
        report['runtimeConstantRequirements'] = sum(len(v['plan']['requiredRuntimeConstants']) for v in report['plans'])
        report['uniqueRuntimeConstantFields'] = sorted({(c['buffer'], c['name']) for v in report['plans'] for c in v['plan']['requiredRuntimeConstants']})
        assert all(not v['plan']['completeDrawReady'] and not v['plan']['constantBuffersAssembled'] for v in report['plans'])
        assert all(sha(ROOT / name) == digest for name, digest in report['sourceSHA256'].items())
        report['status'] = 'ORIGINAL_THREE_FAMILY_MATERIAL_PASSES_BOUND_DYNAMIC_INPUTS_EXPLICIT_NOT_RENDERED'
    except BaseException as error:
        report['failure'] = type(error).__name__ + ': ' + str(error);raise
    finally:
        report['finishedUTC'] = datetime.now(timezone.utc).isoformat()
        (out / 'receipt.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(dict(status=report['status'], plans=len(report['plans']),
        rejected=len(report['rejectedBindings']), missing=len(report['missingShaderFamilies']),
        shaderFamilies=report.get('shaderFamiliesPrepared'), knownSpans=report.get('knownConstantSpans'),
        uniqueRuntimeFields=len(report.get('uniqueRuntimeConstantFields', [])))))


if __name__ == '__main__': main()
