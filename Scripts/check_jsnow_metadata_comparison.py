#!/usr/bin/env python3
"""Reject changed evidence when extending only the metadata observation window."""
import argparse
import copy
import hashlib
import json
from pathlib import Path
from compare_jsnow_metadata_progress import compare_prefix
from prepare_jsnow_allocation_helper import verify

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'Reports/local/jsnow-gta-intake-20261109'
def read(p): return json.loads(Path(p).read_bytes())
def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    old_path = BASE / 'gta-allocation-helper-startup-v1/receipt.json'
    before = read(old_path)
    prepared = BASE / 'gta-allocation-metadata-code-v1'
    recipe = read(prepared / 'receipt.json')
    manifest = read(prepared / 'prepared/manifest.json')
    verify(old_path.parent, before)
    verify(prepared, recipe)
    baseline = read(BASE / 'gta-cpuid-startup-v1/receipt.json')
    anchor = read(BASE / 'gta-vm-forwarder-startup-v1/receipt.json')
    after = copy.deepcopy(before)
    after['targetFollowupInstructions'] = after['result']['followupInstructionLimit'] = 1000000
    after['observationWindowChange'] = dict(previousFollowup=100000, followup=1000000, records=32767,
        instructionsPerRecord=21, loopInstructionLowerBound=688107, globalAndWallBoundsUnchanged=True,
        reason='Original 32767-record initialization loop exceeds the earlier observation window')
    command = next(c for c in after['commands'] if Path(c[0]).name == 'caffeinate')
    command[-1] = '1000000'
    valid = compare_prefix(baseline, anchor, before, after, manifest)
    rejected = []
    for label in ('wrongDeclaredFollowup', 'wrongActualFollowup', 'wrongCommandFollowup',
                  'changedGlobalLimit', 'changedWallLimit', 'changedTargetCommand', 'changedTargetUnits',
                  'wrongLoopCount', 'wrongLoopInstructionCount', 'wrongReason',
                  'changedEarlierAPI', 'changedLastVMCall', 'changedCPUProfile', 'guestInstructionsSkipped'):
        bad = copy.deepcopy(after)
        if label == 'wrongDeclaredFollowup': bad['targetFollowupInstructions'] = 2000000
        elif label == 'wrongActualFollowup': bad['result']['followupInstructionLimit'] = 2000000
        elif label == 'wrongCommandFollowup': next(c for c in bad['commands'] if Path(c[0]).name == 'caffeinate')[-1] = '2000000'
        elif label == 'changedGlobalLimit': bad['instructionCeiling'] += 1
        elif label == 'changedWallLimit': bad['nativeWallSeconds'] += 1
        elif label == 'changedTargetCommand': next(c for c in bad['commands'] if Path(c[0]).name == 'caffeinate')[6] = '0'
        elif label == 'changedTargetUnits': bad['result']['targetInstructions'] += 1
        elif label == 'wrongLoopCount': bad['observationWindowChange']['records'] += 1
        elif label == 'wrongLoopInstructionCount': bad['observationWindowChange']['instructionsPerRecord'] -= 1
        elif label == 'wrongReason': bad['observationWindowChange']['reason'] = 'claim progress'
        elif label == 'changedEarlierAPI': bad['result']['apiTrace'][0]['raxAfter'] = '0x0'
        elif label == 'changedLastVMCall': bad['result']['apiTrace'][238]['raxAfter'] = '0x0'
        elif label == 'changedCPUProfile': bad['ownerCPUProfile'] = {}
        else: bad['originalGuestInstructionsSkipped'] = 1
        try: compare_prefix(baseline, anchor, before, bad, manifest)
        except AssertionError: rejected.append(label)
        else: raise AssertionError('Corrupt metadata comparison accepted: ' + label)
    record = dict(status='METADATA_OBSERVATION_WINDOW_AND_239_RECORD_PREFIX_COMPARISON_QUALIFIED_NOT_GAMEPLAY',
        captureReceiptSHA256=sha(old_path), preparationReceiptSHA256=sha(prepared / 'receipt.json'),
        validComparison=valid, alteredEvidenceRejected=rejected,
        fixturesAreComparisonCopiesNotNewExecution=True, rawEvidenceModified=False,
        sourceSHA256={name: sha(ROOT / name) for name in (
            'Scripts/check_jsnow_metadata_comparison.py', 'Scripts/compare_jsnow_metadata_progress.py',
            'Scripts/compare_jsnow_consumer_progress.py', 'Scripts/compare_jsnow_initializer_progress.py',
            'Scripts/compare_jsnow_pointer_encoding.py')})
    with args.output.open('x') as out: out.write(json.dumps(record, indent=2) + '\n')
    print(json.dumps(dict(status=record['status'], alteredEvidenceRejected=len(rejected))))


if __name__ == '__main__': main()
