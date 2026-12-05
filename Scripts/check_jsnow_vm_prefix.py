#!/usr/bin/env python3
"""Qualify the actual 235-record prefix, retaining all earlier pointer checks."""
import argparse
import copy
import hashlib
import json
from pathlib import Path
from compare_jsnow_vm_progress import compare_prefix

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'Reports/local/jsnow-gta-intake-20261109'
def read(p): return json.loads(p.read_bytes())
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output', type=Path, required=True)
    a = p.parse_args()
    capture_path = BASE / 'gta-vm-forwarder-startup-v1/receipt.json'
    analysis_path = BASE / 'vm-forwarder-investigation-v1.json'
    baseline_path = BASE / 'gta-cpuid-startup-v1/receipt.json'
    manifest_path = BASE / 'gta-zero-initializer-code-v1/prepared/manifest.json'
    capture, analysis, baseline, manifest = map(read, (capture_path, analysis_path, baseline_path, manifest_path))
    assert analysis['captureReceiptSHA256'] == sha(capture_path) and len(analysis['alteredEvidenceRejected']) == 10
    assert analysis['status'] == 'ACTUAL_GTA_SECOND_VM_ALLOCATION_AND_PRIOR_CONSUMER_STATE_VERIFIED_NOT_GAMEPLAY'
    for n, d in analysis['sourceSHA256'].items(): assert sha(ROOT / n) == d, n
    result = compare_prefix(baseline, capture, capture, manifest)
    assert result['backendPrefixRecordsCompared'] == 235
    rejected = []
    for number in (234, 235):
        for field, value in (('handled', 0), ('lastErrorAfter', 50), ('raxAfter', '0x123'),
                             ('stackPointer', '0x70000000'), ('arguments', ['0x0'] * 4)):
            bad = copy.deepcopy(capture)
            bad['result']['apiTrace'][number - 1][field] = value
            try: compare_prefix(baseline, capture, bad, manifest)
            except AssertionError: rejected.append(f'call-{number}-{field}')
            else: raise AssertionError('Altered VM field admitted')
    for label in ('changedEarlierPointer', 'changedBudget', 'shortTrace', 'changedOldProtection'):
        bad = copy.deepcopy(capture)
        if label == 'changedEarlierPointer': bad['result']['apiTrace'][231]['arguments'][0] = '0x0'
        elif label == 'changedBudget': bad['instructionCeiling'] += 1
        elif label == 'shortTrace': bad['result']['apiTrace'].pop()
        else: bad['result']['apiTrace'][234]['outputAfter']['hex'] = '01000000'
        try: compare_prefix(baseline, capture, bad, manifest)
        except AssertionError: rejected.append(label)
        else: raise AssertionError('Altered prefix admitted: ' + label)
    sources = {n: d for n, d in analysis['sourceSHA256'].items() if n.startswith('Scripts/compare_jsnow_')}
    for n in ('Scripts/check_jsnow_vm_prefix.py', 'Scripts/compare_jsnow_vm_progress.py'):
        sources[n] = sha(ROOT / n)
    report = dict(status='VM_235_RECORD_COMPARISON_QUALIFIED_NOT_GAMEPLAY',
        captureReceiptSHA256=sha(capture_path), captureAnalysisSHA256=sha(analysis_path),
        baselineReceiptSHA256=sha(baseline_path), manifestSHA256=sha(manifest_path),
        sourceSHA256=sources, identityComparison=result, alteredEvidenceRejected=rejected,
        originalGameExecuted=False, phoneUsed=False, gameplayQualified=False, fps120Qualified=False)
    a.output.resolve().relative_to(ROOT / 'Reports/local')
    with a.output.open('x') as f: f.write(json.dumps(report, indent=2) + '\n')
    print(json.dumps(dict(status=report['status'], rejected=len(rejected))))


if __name__ == '__main__': main()
