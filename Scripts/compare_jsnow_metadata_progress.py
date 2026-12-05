#!/usr/bin/env python3
"""Compare the established API prefix with an explicitly justified observation window."""
import copy
import hashlib
import json
from pathlib import Path
from compare_jsnow_consumer_progress import compare_prefix as consumer_prefix

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'Reports/local/jsnow-gta-intake-20261109'


def compare_prefix(baseline, anchor, before, after, manifest):
    assert anchor['previousStartupReceiptSHA256'] == hashlib.sha256(
        (BASE / 'gta-consumer-arithmetic-startup-v1/receipt.json').read_bytes()).hexdigest()
    assert len(anchor['result']['apiTrace']) == 235
    assert len(before['result']['apiTrace']) == 239 and len(after['result']['apiTrace']) >= 239
    for name in ('ownerCPUProfile', 'ownerHeapWordReads', 'ownerPrimaryModulePath', 'ownerRawCommandLine',
                 'ownerSelectedExtraArguments', 'ownerEnvironment', 'ownerEnvironmentUTF16Hex',
                 'ownerAnsiCodePage', 'explicitOwnerNlsProfile', 'instructionCeiling',
                 'nativeWallSeconds', 'processDeadlineSeconds'):
        assert anchor[name] == before[name] == after[name], name
    assert anchor['targetFollowupInstructions'] == before['targetFollowupInstructions'] == 100000
    assert after['targetFollowupInstructions'] == after['result']['followupInstructionLimit'] == 1000000
    old_command = next(c for c in before['commands'] if Path(c[0]).name == 'caffeinate')
    new_command = next(c for c in after['commands'] if Path(c[0]).name == 'caffeinate')
    assert old_command[:2] == new_command[:2] and old_command[3:-1] == new_command[3:-1]
    assert old_command[-1] == '100000' and new_command[-1] == '1000000'
    assert before['result']['targetInstructions'] == after['result']['targetInstructions']
    assert before['result']['observationStopRVA'] == after['result']['observationStopRVA']
    policy = after['observationWindowChange']
    assert policy == dict(previousFollowup=100000, followup=1000000, records=32767,
                         instructionsPerRecord=21, loopInstructionLowerBound=688107,
                         globalAndWallBoundsUnchanged=True,
                         reason='Original 32767-record initialization loop exceeds the earlier observation window')
    consumer = json.loads((BASE / 'gta-consumer-arithmetic-startup-v1/receipt.json').read_bytes())
    # Older prefix checkers require the old observation-policy label. Only after
    # proving the new command, bound, target and reason, adapt that one metadata
    # field in a comparison copy. No result, API or sample field is conditioned.
    view = copy.deepcopy(after)
    assert baseline['targetFollowupInstructions'] == 100000
    view['targetFollowupInstructions'] = 100000
    result = consumer_prefix(baseline, consumer, view, manifest)
    for index in (233, 234):
        assert before['result']['apiTrace'][index] == anchor['result']['apiTrace'][index]
    assert before['result']['apiTrace'][233:239] == after['result']['apiTrace'][233:239]
    return dict(consumerPrefix=result, backendPrefixRecordsCompared=239,
                additionalRecordsStrict=list(range(234, 240)),
                observationWindowChangeExplicitlyValidated=True,
                comparisonOnlyPolicyField='targetFollowupInstructions', rawEvidenceModified=False,
                terminalStateComparedAsEqual=False)
