#!/usr/bin/env python3
"""Run the reviewed vtable-object preparation stages serially into fresh outputs.

This runner does not weaken child validation or execution bounds. A successful
pipeline is a bounded startup observation, never a playable-package admission.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import time

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'Reports/local/jsnow-gta-intake-20261109'
SOURCES = ('Scripts/plan_jsnow_stopped_vtable_object.py', 'Scripts/prepare_jsnow_vtable_object_batch.py',
           'Scripts/audit_jsnow_vtable_object_batch.py', 'Scripts/observe_jsnow_vtable_object_candidate.py')


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def stamp():return datetime.now(timezone.utc).isoformat()
def read(path):return json.loads(path.read_text())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--version', required=True)
    parser.add_argument('--frozen-sources', type=Path, required=True)
    args = parser.parse_args()
    assert re.fullmatch(r'v[1-9][0-9]*', args.version)
    freeze = args.frozen_sources.resolve();freeze.relative_to(BASE)
    expected = read(freeze);assert set(expected) == set(SOURCES)
    assert all(sha(ROOT / name) == value for name, value in expected.items())
    assert (ROOT / 'Reports/local/wine-pipeline.log').read_text().splitlines()[-1].endswith('lane released')
    parent, before = BASE / 'gta-observed-scalar-object-code-v1', BASE / 'gta-scalar-object-startup-v2'
    assert sha(parent / 'receipt.json') == '0618bad6ecf25ee6086bf282dbef476be225839d1b52523d13008508156684ea'
    assert sha(before / 'receipt.json') == '6c28e4c1d59383c5c8db5b0236511cd77f542200e8f7a2b4f6fe24e4d643bfe6'
    sqrt = BASE / 'packed-sqrt-qualified-v1'
    assert sha(sqrt / 'receipt.json') == '485947fb1c18076da34c1048003498c8b6d63ae3623de02d0605290e16c13b22'
    api = BASE / 'scalar-object-api-tail-audited-v1.json'
    api_record = read(api)
    assert api_record['status'] == 'ACTUAL_NEW_KNOWN_API_CONTRACTS_AND_IMPORT_TARGETS_AUDITED_NOT_GAMEPLAY'
    assert api_record['captureReceiptSHA256'] == sha(before / 'receipt.json')
    assert api_record['retainedPrefixRecords'] == 36719
    profile = BASE / 'initializer-capacity-profile-qualified-v1/receipt.json'
    assert sha(profile) == '194019eff327465de9f152406b98d36a766a155d0f5b47556b2711d5bc3a92fc'
    v = args.version
    outputs = dict(plan=BASE / ('observed-vtable-object-plan-' + v),
        prepare=BASE / ('gta-observed-vtable-object-code-' + v),
        audit=BASE / ('vtable-object-candidate-audit-' + v + '.json'),
        structure=BASE / ('observed-vtable-object-structure-' + v),
        bindings=BASE / ('observed-vtable-object-bindings-' + v + '.json'),
        observe=BASE / ('gta-vtable-object-startup-' + v))
    record = BASE / ('vtable-object-pipeline-' + v + '.json')
    logs = [BASE / ('vtable-object-pipeline-' + v + '-' + key + '.' + suffix)
            for key in outputs for suffix in ('stdout', 'stderr')]
    assert all(not p.exists() for p in (*outputs.values(), record, *logs)), 'Fresh outputs/logs required'
    splits = BASE / 'signed-div-memory32-qualified-v4'
    conversions = BASE / 'packed-int-float-destinations-qualified-v3'
    transfer = BASE / 'declared-ret-transfer-qualified-v1'
    old_structure = BASE / 'observed-scalar-object-structure-v1'
    original = BASE / 'local-source-v1/Source/GTA5.exe'
    common = ['--qualification', splits / 'receipt.json', '--conversions', conversions / 'receipt.json',
        '--structure', old_structure / 'receipt.json', '--transfer-qualification', transfer / 'receipt.json',
        '--sqrt-qualification', sqrt / 'receipt.json', '--window-profile-proof', profile, '--original', original]
    commands = [
        ('plan', SOURCES[0], ['--parent', parent, '--capture', before, *common, '--api-audit', api, '--output', outputs['plan']], 600),
        ('prepare', SOURCES[1], ['--parent', parent, '--plan', outputs['plan'], *common, '--output', outputs['prepare']], 900),
        ('audit', SOURCES[2], ['--candidate', outputs['prepare'], '--plan', outputs['plan'], '--output', outputs['audit']], 600),
        ('structure', 'Scripts/check_jsnow_captured_batch_structure.py',
         ['--candidate', outputs['prepare'], '--audit', outputs['audit'], '--output', outputs['structure']], 600),
        ('bindings', 'Scripts/audit_jsnow_structure_bindings.py', ['--candidate', outputs['prepare'], '--plan', outputs['plan'],
         '--audit', outputs['audit'], '--structure', outputs['structure'], '--output', outputs['bindings']], 600),
        ('observe', SOURCES[3], ['--candidate', outputs['prepare'], '--cache', before, '--before', before,
         '--structure', outputs['structure'], '--splits', splits, '--conversions', conversions,
         '--operand-requests', BASE / 'signed-div-input-requests-qualified-v1', '--transfer', transfer,
         '--sqrt', sqrt, '--window-profile-proof', profile, '--bindings', outputs['bindings'], '--output', outputs['observe']], 3000)]
    statuses = dict(plan='CURRENT_PARENT_CAPTURED_FRONTIERS_REBASED_NOT_PREPARED_OR_EXECUTED',
        prepare='CURRENT_CAPTURED_FRONTIERS_PRODUCTION_GRAPH_PREPARED_NOT_QUALIFIED_OR_EXECUTED',
        audit='BATCH_COVERAGE_PRIOR_SEMANTICS_AND_GUARDED_BYTES_AUDITED_NOT_RUNTIME_QUALIFIED',
        structure='BATCH_ROUTING_AND_ARM64_COMPILE_CHECKED_BODY_BEHAVIOR_UNQUALIFIED',
        bindings='STRUCTURE_AUDIT_SOURCE_AND_EVIDENCE_BINDINGS_CHECKED_NOT_GAMEPLAY',
        observe='BOUNDED_ORIGINAL_GTA_BATCH_OBSERVED_NOT_GAMEPLAY')
    frozen = dict(expected)
    frozen.update({name: sha(ROOT / name) for name in
        ('Scripts/run_jsnow_vtable_object_pipeline.py', 'Scripts/check_jsnow_captured_batch_structure.py', 'Scripts/audit_jsnow_structure_bindings.py', 'Scripts/jsnow_initializer_capacity_profile.py', 'Scripts/qualify_jsnow_initializer_capacity_profile.py', 'Scripts/jsnow_scalar_object_startup_prefix.py', 'Scripts/audit_jsnow_scalar_object_api_tail.py')})
    report = dict(status='INCOMPLETE', startedUTC=stamp(), frozenSourceSHA256=frozen,
        freezeFileSHA256=sha(freeze), sqrtQualificationSHA256=sha(sqrt / 'receipt.json'),
        retainedAPITailAuditSHA256=sha(api), windowProfileProofSHA256=sha(profile), stages=[], phoneUsed=False, gameplayQualified=False)
    def save():record.write_text(json.dumps(report, indent=2) + '\n')
    save()
    try:
        for stage, source, arguments, timeout in commands:
            assert all(sha(ROOT / name) == value for name, value in frozen.items())
            command = [sys.executable, '-u', '-B', str(ROOT / source), *map(str, arguments)]
            item = dict(stage=stage, status='RUNNING', startedUTC=stamp(), command=command)
            report['stages'].append(item);save();start = time.monotonic()
            stdout = BASE / ('vtable-object-pipeline-' + v + '-' + stage + '.stdout')
            stderr = BASE / ('vtable-object-pipeline-' + v + '-' + stage + '.stderr')
            with stdout.open('x') as out, stderr.open('x') as err:
                process = subprocess.run(command, cwd=ROOT, stdout=out, stderr=err, timeout=timeout)
            item.update(returncode=process.returncode, elapsedSeconds=time.monotonic()-start,
                finishedUTC=stamp(), stdoutSHA256=sha(stdout), stderrSHA256=sha(stderr))
            if process.returncode:item['status'] = 'FAILED'
            assert process.returncode == 0, stage + ' failed; preserved logs'
            receipt = outputs[stage] / 'receipt.json' if stage in ('plan', 'prepare', 'structure', 'observe') else outputs[stage]
            result = read(receipt);item.update(status=result['status'], receipt=str(receipt.relative_to(BASE)), receiptSHA256=sha(receipt))
            assert result['status'] == statuses[stage]
            assert all(sha(ROOT / name) == value for name, value in frozen.items())
            save();print(json.dumps(dict(stage=stage, status=item['status'], elapsedSeconds=item['elapsedSeconds'])), flush=True)
        report['status'] = 'ALL_BOUNDED_PIPELINE_STAGES_COMPLETED_NOT_GAMEPLAY'
    except BaseException as error:
        report['failure'] = type(error).__name__ + ': ' + str(error);raise
    finally:
        report['finishedUTC'] = stamp();save()
    print(json.dumps(dict(status=report['status'], receipt=str(record.relative_to(ROOT)))))


if __name__ == '__main__':main()
