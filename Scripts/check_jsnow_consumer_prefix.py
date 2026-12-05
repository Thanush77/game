#!/usr/bin/env python3
"""Qualify the fixed 233-record comparison before another original replay."""
import argparse
import copy
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
from compare_jsnow_consumer_progress import compare_prefix, late_relationships
from compare_jsnow_pointer_encoding import rol17

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'Reports/local/jsnow-gta-intake-20261109'
def read(p): return json.loads(p.read_bytes())
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output', type=Path, required=True)
    a = p.parse_args()
    capture_path = BASE / 'gta-consumer-arithmetic-startup-v1/receipt.json'
    analysis_path = BASE / 'consumer-state-investigation-v1.json'
    baseline_path = BASE / 'gta-cpuid-startup-v1/receipt.json'
    manifest_path = BASE / 'gta-vm-forwarder-code-v2/prepared/manifest.json'
    capture, analysis, baseline, manifest = map(read, (capture_path, analysis_path, baseline_path, manifest_path))
    assert analysis['captureReceiptSHA256'] == sha(capture_path) and len(analysis['alteredEvidenceRejected']) == 12
    assert analysis['status'] == 'ORIGINAL_GTA_CONSUMER_TABLE_AND_BSR_SELECTED_HEADER_WRITES_VERIFIED_NOT_GAMEPLAY'
    for n, d in analysis['sourceSHA256'].items(): assert sha(ROOT / n) == d, n
    result = compare_prefix(baseline, capture, capture, manifest)
    assert result['backendPrefixRecordsCompared'] == 233
    rejected = []
    for number in range(224, 234):
        for field, value in (('handled', 0), ('lastErrorAfter', 50), ('raxAfter', '0x123'),
                             ('stackPointer', '0x70000000')):
            bad = copy.deepcopy(capture)
            bad['result']['apiTrace'][number - 1][field] = value
            try: compare_prefix(baseline, capture, bad, manifest)
            except AssertionError: rejected.append(f'call-{number}-{field}')
            else: raise AssertionError('Altered established field admitted')
    for number in (228, 229, 231, 232):
        bad = copy.deepcopy(capture)
        bad['result']['apiTrace'][number - 1]['arguments'][0] = '0x0'
        try: compare_prefix(baseline, capture, bad, manifest)
        except AssertionError: rejected.append(f'call-{number}-wrong-pointer-argument')
        else: raise AssertionError('Altered pointer argument admitted')
    bad = copy.deepcopy(capture)
    bad['result']['apiTrace'][231]['raxBefore'] = '0x0'
    try: compare_prefix(baseline, capture, bad, manifest)
    except AssertionError: rejected.append('wrong-carried-encoded-result')
    else: raise AssertionError('Altered carried result admitted')
    for label in ('changedCPUProfile', 'changedBudget', 'shortTrace', 'changedInstruction', 'changedImport'):
        bad, m = copy.deepcopy(capture), copy.deepcopy(manifest)
        if label == 'changedCPUProfile': bad['ownerCPUProfile']['leaf1'][0] ^= 1
        elif label == 'changedBudget': bad['instructionCeiling'] += 1
        elif label == 'shortTrace': bad['result']['apiTrace'].pop()
        else:
            op = m['operations'][str(0x1417f809b - 0x140000000)]
            if label == 'changedInstruction': op['guardExpectedBytes'] = '90'
            else: m['imports'][str(op['importSlot'])]['name'] = 'UnknownPointerService'
        try: compare_prefix(baseline, capture, bad, m)
        except AssertionError: rejected.append(label)
        else: raise AssertionError('Altered context admitted: ' + label)
    # Controlled derived fixtures exercise this late-record helper with
    # different seeds. They are not represented as new original game runs.
    seeds = [0, 1, 0xffffffffffffffff, 0x8000000000000000, 0x123456789abcdef0]
    for seed in seeds:
        owned = copy.deepcopy(capture)
        trace = owned['result']['apiTrace']
        trace[30]['raxAfter'] = hex(seed)
        for number, addr in ((228, 0x72002260), (229, 0x72002268)):
            trace[number - 1]['arguments'][0] = hex(seed ^ rol17(addr))
        for number, addr in ((231, 0x141998ba0), (232, 0x72002270)):
            trace[number - 1]['raxAfter'] = hex(seed ^ rol17(addr))
        trace[231]['raxBefore'] = trace[230]['raxAfter']
        assert late_relationships(owned, manifest) == result['latePointerRelationships'][0]
    names = {__file__, str(ROOT / 'Scripts/compare_jsnow_consumer_progress.py')}
    sources = {str(Path(n).relative_to(ROOT)): sha(Path(n)) for n in names}
    # Retain all qualified comparator dependencies so a later edit cannot
    # silently change the meaning of a passed admission check.
    sources.update({n: d for n, d in analysis['sourceSHA256'].items() if n.startswith('Scripts/compare_jsnow_')})
    report = dict(status='CONSUMER_233_RECORD_COMPARISON_QUALIFIED_WITH_LATE_POINTER_RELATIONSHIPS_NOT_GAMEPLAY',
        createdUTC=datetime.now(timezone.utc).isoformat(), captureReceiptSHA256=sha(capture_path),
        captureAnalysisSHA256=sha(analysis_path), baselineReceiptSHA256=sha(baseline_path),
        manifestSHA256=sha(manifest_path), sourceSHA256=sources, identityComparison=result,
        alteredEvidenceRejected=rejected, derivedLateSeedFixtures=len(seeds),
        derivedFixturesAreOriginalGameRuns=False, originalGameExecuted=False, phoneUsed=False,
        gameplayQualified=False, fps120Qualified=False)
    a.output.resolve().relative_to(ROOT / 'Reports/local')
    with a.output.open('x') as f: f.write(json.dumps(report, indent=2) + '\n')
    print(json.dumps(dict(status=report['status'], rejected=len(rejected), derivedSeedFixtures=len(seeds))))


if __name__ == '__main__': main()
