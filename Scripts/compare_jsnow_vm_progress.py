#!/usr/bin/env python3
"""Extend the qualified consumer prefix by the two actual VM API records."""
import hashlib
import json
from pathlib import Path
from compare_jsnow_consumer_progress import compare_prefix as consumer_prefix

ROOT = Path(__file__).resolve().parents[1]
CONSUMER = ROOT / 'Reports/local/jsnow-gta-intake-20261109/gta-consumer-arithmetic-startup-v1/receipt.json'


def compare_prefix(baseline, before, after, manifest):
    consumer = json.loads(CONSUMER.read_bytes())
    assert before['previousStartupReceiptSHA256'] == hashlib.sha256(CONSUMER.read_bytes()).hexdigest()
    assert len(before['result']['apiTrace']) == 235 and len(after['result']['apiTrace']) >= 235
    for name in ('ownerCPUProfile', 'ownerHeapWordReads', 'ownerPrimaryModulePath', 'ownerRawCommandLine',
                 'ownerSelectedExtraArguments', 'ownerEnvironment', 'ownerEnvironmentUTF16Hex',
                 'ownerAnsiCodePage', 'explicitOwnerNlsProfile', 'instructionCeiling', 'nativeWallSeconds',
                 'processDeadlineSeconds', 'targetFollowupInstructions'):
        assert before[name] == after[name], name
    result = consumer_prefix(baseline, consumer, after, manifest)
    for index, name, ip in ((233, 'VirtualAlloc', '0x1412e9c6b'), (234, 'VirtualProtect', '0x1412e9c8d')):
        old, new = before['result']['apiTrace'][index], after['result']['apiTrace'][index]
        assert old['call'] == index + 1 and old['function'] == name and old['ip'] == ip
        assert old['handled'] == 1 and old['lastErrorBefore'] == old['lastErrorAfter'] == 0
        assert old == new, index + 1
    return dict(consumerPrefix=result, backendPrefixRecordsCompared=235,
                additionalRecordsStrict=[234, 235], rawEvidenceModified=False,
                terminalStateComparedAsEqual=False)
