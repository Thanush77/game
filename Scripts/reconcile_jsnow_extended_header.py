#!/usr/bin/env python3
"""Audit saved child output after the observer was interrupted during finalization.

Preserve the interrupted receipt. A complete diagnostic closure is evidence of
the recorded guest stop, not evidence of an unrecorded process exit or timing.
"""
import argparse
from collections import Counter
import copy
from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess

import check_jsnow_constructor_batch_model as core
from replay_jsnow_initializer_followup import compare_prefix
from check_jsnow_initializer_followup_api_tail import records as compare253
from check_jsnow_field_reset_api_tail import records as compare56
from check_jsnow_record_array_api_tail import records as compare593
from audit_jsnow_known_api_tail import check, model

ROOT, BASE, read, sha = core.ROOT, core.BASE, core.read, core.sha


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    out = parser.parse_args().output.resolve()
    out.relative_to(BASE)
    interrupted = BASE/'gta-extended-header-startup-v1'
    prior = BASE/'gta-header-initializer-startup-v1'
    prepared = BASE/'gta-extended-header-code-v1'
    receipt, before = read(interrupted/'receipt.json'), read(prior/'receipt.json')
    assert receipt['stage'] == 'guest-stopped-post-stop-diagnostics'
    assert receipt['finishedUTC'] is None and not receipt.get('failure')
    assert receipt['status'] == 'RUNNING_ORIGINAL_GTA_EXTENDED_HEADER_CONTINUATION'
    core.verify_files(prior, before)
    core.verify_files(interrupted, receipt)
    assert receipt['previousStartupReceiptSHA256'] == sha(prior/'receipt.json')
    assert receipt['manifestSHA256'] == sha(prepared/'prepared/manifest.json')
    assert receipt['preparedReceiptSHA256'] == sha(prepared/'receipt.json')
    manifest = read(prepared/'prepared/manifest.json')
    with (interrupted/'host.stdout').open('rb') as stream:
        first = stream.readline(67108865)
        assert first.endswith(b'\n') and len(first) <= 67108864
        trailing = stream.read(1048577)
        assert len(trailing) <= 1048576
    assert first == (interrupted/'reentry.stdout').read_bytes()
    assert trailing == (interrupted/'post-stop-responses.jsonl').read_bytes()
    raw = json.loads(first)
    assert raw == receipt['result']
    assert raw['status'] == 9 and raw['resumeAddress'] == raw['stopAddress'] == '0x141959042'
    assert not raw['interpreterInstructions'] and not raw['apiTraceTruncated']
    assert not raw['observationWallLimitReached']
    assert raw['instructionCeiling'] == 18000000000 and raw['followupInstructionLimit'] == 4000000
    plan = read(interrupted/'post-stop-request-plan.json')
    from jsnow_post_stop_requests import validate_requests
    validate_requests(plan['requests'])
    responses = [json.loads(line) for line in trailing.splitlines()]
    closure = responses[-1]
    assert closure == dict(postStopReadsClosure=True, pumpStatus=0, requests=5,
                          capturedBytesCharged=40960, closed=True,
                          cpuResultAndSnapshotUnchanged=True, guestExecutionResumed=False)
    reads = [row for row in responses if row.get('accepted')]
    assert len(reads) == len(plan['requests']) == closure['requests']
    assert responses[-2] == dict(accepted=False, sequence=5, error='eof', closed=True)
    charged = 0
    for sequence, (request, response) in enumerate(zip(plan['requests'], reads, strict=True), 1):
        assert response['sequence'] == sequence and response['requestAdmitted']
        assert response['matchedReadableCopies'] and response['first'] == response['second']
        view = response['first']
        assert view['address'] == hex(request['address']) and view['bytes'] == request['bytes']
        assert view['readable'] and len(bytes.fromhex(view['hex'])) == view['bytes']
        charged += 2*view['bytes']
    assert charged == closure['capturedBytesCharged']
    prefix = lambda value, count: dict(value, apiTrace=value['apiTrace'][:count])
    old_raw = before['result']
    seven = read(BASE/'header-initializer-api-tail-qualified-v1.json')
    _, compare7 = model(30556, seven['functionCounts'])
    comparisons = dict(earlier29654=compare_prefix(old_raw, raw, manifest),
        next253=compare253(prefix(old_raw,29907),prefix(raw,29907),manifest),
        next56=compare56(prefix(old_raw,29963),prefix(raw,29963),manifest),
        next593=compare593(prefix(old_raw,30556),prefix(raw,30556),manifest),
        next7=compare7(prefix(old_raw,30563),prefix(raw,30563),manifest),
        all30563PriorAPIRecordsCompared=True)
    counts = dict(Counter(call['function'] for call in raw['apiTrace'][30563:]))
    tail = check(raw,manifest,30563,counts)
    rejected = []
    for field, value in (('handled',0),('target','0x0'),('nativeLookupCall',1),
                         ('lastErrorAfter',1),('function','UnqualifiedNewAPI')):
        bad = dict(raw,apiTrace=raw['apiTrace'][:30563]+copy.deepcopy(raw['apiTrace'][30563:]))
        bad['apiTrace'][30563][field] = value
        try: check(bad,manifest,30563,counts)
        except (AssertionError,ValueError,KeyError,TypeError): rejected.append(field)
        else: raise AssertionError('Altered API tail accepted: '+field)
    for name, digest in receipt['compiledRuntimeSourceSHA256'].items():
        assert sha(Path(receipt['actualCompiledSourceRoot'])/name) == digest
    for name, digest in {**receipt['builtTranslationObjectsSHA256'],
                         **receipt['reusedTranslationObjectsSHA256']}.items():
        assert sha(Path(name)) == digest
    assert sha(interrupted/'owned-startup') == receipt['hostSHA256']
    assert sha(Path(receipt['backendObjectPath'])) == receipt['backendObjectSHA256']
    original = Path(receipt['localInputBinding']['files'][0]['localPreparationFile'])
    assert sha(original) == receipt['gameSHA256'] == manifest['inputSHA256']
    out.mkdir(exist_ok=False)
    for name in ('reentry.stdout','post-stop-responses.jsonl','post-stop-request-plan.json'):
        subprocess.run(['cp','-pc',interrupted/name,out/name],check=True)
    result = dict(receipt)
    result.update(status='RECOVERED_ORIGINAL_GTA_EXTENDED_HEADER_CONTINUATION_OBSERVED_NOT_GAMEPLAY',
        stage='complete',reconciledUTC=datetime.now(timezone.utc).isoformat(),
        interruptedReceiptPath=str(interrupted/'receipt.json'),
        interruptedReceiptSHA256=sha(interrupted/'receipt.json'),
        interruptedReceiptPreserved=True, originalProcessExitStatusKnown=False,
        originalObserverElapsedSecondsKnown=False, reentryElapsedSeconds=None,
        originalObserverFinalizationCompleted=False, recordedChildClosureValidated=True,
        comparison=comparisons, knownTailProof=tail, knownTailRejectedControls=rejected,
        nativeBudgetDelta=raw['nativeInstructions']-old_raw['nativeInstructions'],
        apiDispatchDelta=raw['apiCalls']-old_raw['apiCalls'],
        additionalBackendRecords=raw['apiTrace'][30563:],
        additionalNativeExecutionObserved=True, newExecutionProgress=True,
        postStopReads=dict(closure=closure, matchedReadableRanges=len(reads),
            responseSHA256=sha(out/'post-stop-responses.jsonl'),
            planSHA256=sha(out/'post-stop-request-plan.json'),actualGuestStateResumed=False),
        interruptedArtifactsSHA256={str(p.relative_to(interrupted)):sha(p)
            for p in interrupted.rglob('*') if p.is_file()},
        sourceSHA256=dict(receipt['sourceSHA256'], **{'Scripts/reconcile_jsnow_extended_header.py':sha(Path(__file__))}))
    result['artifactSHA256'] = {p.name:sha(p) for p in out.iterdir() if p.is_file()}
    (out/'receipt.json').write_text(json.dumps(result,indent=2)+'\n')
    assert sha(interrupted/'receipt.json') == result['interruptedReceiptSHA256']
    with (ROOT/'Reports/local/wine-pipeline.log').open('a') as log:
        log.write('\nJSNOW EXTENDED HEADER saved child closure and original-entry result reconciled; '
                  'observer was interrupted before finalization; no process exit or run timing inferred; lane idle\n')
    print(json.dumps({key:result[key] for key in ('status','nativeBudgetDelta','apiDispatchDelta','knownTailProof')}))


if __name__ == '__main__':
    main()
