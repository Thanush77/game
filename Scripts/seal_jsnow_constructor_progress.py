#!/usr/bin/env python3
"""Seal current original-startup and vertex-input evidence without claiming play."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'Reports/local/jsnow-gta-intake-20261109'
GRAPHICS = ROOT / 'Reports/local/jsnow-bakery-20261110'
def read(p): return json.loads(p.read_bytes())
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output', type=Path, required=True)
    args = p.parse_args()
    paths = [BASE / n for n in (
        'consumer-prefix-comparison-v1.json', 'gta-vm-forwarder-startup-v1/receipt.json',
        'vm-forwarder-investigation-v1.json', 'vm-prefix-comparison-v1.json',
        'gta-zero-initializer-code-v1/receipt.json', 'gta-zero-initializer-startup-v1/receipt.json',
        'zero-initializer-investigation-v2.json', 'gta-adjacent-constructors-code-v2/receipt.json')]
    paths += [GRAPHICS / n / 'receipt.json' for n in (
        'vertex-input-bindings-v3', 'vertex-input-pipelines-v1', 'vertex-fetch-readback-v1')]
    frozen = BASE / 'vm-forwarder-driver-before-v2'
    index = read(frozen / 'manifest.json')
    driver = 'Scripts/replay_jsnow_vm_forwarder.py'
    records, resolutions = [], []
    for path in paths:
        record = read(path)
        for name, digest in record.get('artifactSHA256', {}).items(): assert sha(path.parent / name) == digest, name
        for name, digest in record['sourceSHA256'].items():
            current = sha(ROOT / name)
            if current == digest: continue
            assert name == driver and digest == index['filesSHA256'][driver]
            assert sha(frozen / name) == digest
            assert index['captureReceiptSHA256'] == sha(BASE / 'gta-vm-forwarder-startup-v1/receipt.json')
            resolutions.append(dict(receipt=str(path.relative_to(ROOT)), source=name,
                historicalSHA256=digest, currentSHA256=current, frozenManifestSHA256=sha(frozen / 'manifest.json')))
        records.append(dict(path=str(path.relative_to(ROOT)), sha256=sha(path), status=record['status'],
            artifactCount=len(record.get('artifactSHA256', {})), sourceCount=len(record['sourceSHA256'])))
    raw = read(BASE / 'gta-vm-forwarder-startup-v1/receipt.json')
    assert raw['status'] == 'INCOMPLETE' and raw['failure'] == "KeyError: 'finishedUTC'"
    latest = read(BASE / 'gta-zero-initializer-startup-v1/receipt.json')
    assert latest['status'] == 'ORIGINAL_GTA_ZERO_INITIALIZER_CONTINUATION_OBSERVED_NOT_GAMEPLAY'
    assert latest['nativeBudgetDelta'] == 17 and latest['apiDispatchDelta'] == 0
    assert latest['result']['nativeInstructions'] == 14500594054 and len(latest['result']['apiTrace']) == 235
    assert latest['result']['resumeAddress'] == '0x1412ddf9c'
    assert not latest['result']['observationWallLimitReached'] and not latest['result']['interpreterInstructions']
    next_recipe = read(BASE / 'gta-adjacent-constructors-code-v2/receipt.json')
    manifest = read(BASE / 'gta-adjacent-constructors-code-v2/prepared/manifest.json')
    assert next_recipe['status'] == 'ACTUAL_GTA_TWO_ADJACENT_CONSTRUCTORS_PREPARED_NOT_EXECUTED'
    assert next_recipe['windows'] == len(manifest['executionCodeWindows']) == 59
    assert next_recipe['capturedBytes'] == sum(w['bytes'] for w in manifest['executionCodeWindows']) == 65214
    assert not next_recipe['actualConstructorsExecuted'] and not next_recipe['earlierPreparationReportingQualified']
    for folder in ('zero-initializer-analysis-before-v2', 'adjacent-constructors-preparer-before-v2'):
        before = BASE / folder
        for name, digest in read(before / 'manifest.json')['filesSHA256'].items(): assert sha(before / name) == digest
    pipeline = read(GRAPHICS / 'vertex-input-pipelines-v1/receipt.json')
    fetch = read(GRAPHICS / 'vertex-fetch-readback-v1/receipt.json')
    assert pipeline['pipelineInterfacesAccepted'] == 40 and len(pipeline['negativeControlsRejected']) == 2
    assert fetch['status'] == 'ORIGINAL_MESH_VERTEX_FETCH_AND_COMPONENT_EXPANSION_READ_BACK_NOT_GAMEPLAY'
    assert fetch['probeCaseCount'] == 405 and fetch['componentsCompared'] == 484996
    assert len(fetch['alteredExpectationsRejected']) == 2 and not fetch['originalShaderExecuted']
    original = Path(latest['localInputBinding']['files'][0]['localPreparationFile'])
    assert sha(original) == latest['gameSHA256']
    out = args.output.resolve();out.relative_to(ROOT / 'Reports/local')
    report = dict(status='ORIGINAL_GTA_INITIALIZER_AND_MESH_FETCH_EVIDENCE_SEALED_NOT_GAMEPLAY',
        sealedUTC=datetime.now(timezone.utc).isoformat(), records=records, historicalSourceResolutions=resolutions,
        originalGameSHA256=latest['gameSHA256'], latestActualStop='0x1412ddf9c',
        latestNativeBudgetUnits=14500594054, latestHandledAPIRecords=235,
        rawPostRunReportingFailureRetained=raw['failure'],
        earlierZeroInspectorAssumptionFailureRetained=True, earlierConstructorPreparationReportUnqualified=True,
        nextTwoConstructorsPreparedNotExecuted=True, metalOriginalPipelineLayouts=40,
        originalMeshFetchCases=405, fetchedNumericComponentsCompared=484996,
        originalGamePatched=False, runtimeChanged=False, rawEvidenceModified=False,
        startupComplete=False, graphicsInitialized=False, firstOriginalSceneOnMacComplete=False,
        gameFrameProduced=False, gameplayQualified=False, phoneUsed=False, fps120Qualified=False,
        phone10PercentQualified=False, fiveHourHeatQualified=False,
        sourceSHA256={str(Path(__file__).resolve().relative_to(ROOT)): sha(Path(__file__).resolve())})
    with out.open('x') as f: f.write(json.dumps(report, indent=2) + '\n')
    print(json.dumps(dict(status=report['status'], sealedRecords=len(records), latestActualStop=report['latestActualStop'])))


if __name__ == '__main__': main()
