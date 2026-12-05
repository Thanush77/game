#!/usr/bin/env python3
"""Audit 843 saved handled calls after the captured vtable-object body.

This data-only dependency of original-scene preparation starts no game, compiler
or device. Historical contracts, source and sealed observations stay unchanged.
"""
import argparse
from collections import Counter
import copy
import json
from pathlib import Path
import sys

sys.dont_write_bytecode = True
import check_jsnow_constructor_batch_model as core
import check_jsnow_empty_format_api_tail as metadata
from audit_jsnow_known_api_tail import check as known_check, model
from jsnow_scalar_object_startup_prefix import compare as previous_compare
from jsnow_initializer_capacity_profile import (window_profile, PROFILE_METADATA, LEGACY_METADATA,
    PROFILE_SOURCE, CAPACITY_SOURCE)

ROOT, BASE, read, sha = core.ROOT, core.BASE, core.read, core.sha
FIRST, END = 36719, 37562
COUNTS = dict(EnterCriticalSection=132, LeaveCriticalSection=132,
              EncodePointer=230, DecodePointer=230, HeapSize=115,
              InitializeCriticalSectionAndSpinCount=4)
CYCLE = (('EnterCriticalSection', '0x141809e69'),
         ('DecodePointer', '0x1417f7ffd'), ('DecodePointer', '0x1417f800d'),
         ('HeapSize', '0x141803612'), ('EncodePointer', '0x1417f809b'),
         ('EncodePointer', '0x1417f80a8'), ('LeaveCriticalSection', '0x14180a025'))
AUXILIARY_PAIR = (('EnterCriticalSection', '0x1412df81d'), ('LeaveCriticalSection', '0x1412df8e4'))
SECOND_PAIR = (('EnterCriticalSection', '0x1412e1c43'), ('LeaveCriticalSection', '0x1412e1cb2'))
OUTER_PAIR = (('EnterCriticalSection', '0x1412e5612'), ('LeaveCriticalSection', '0x1412e7fa2'))
INIT = (('InitializeCriticalSectionAndSpinCount', '0x1412ddda5'),)
OBSERVED_ORDER = (CYCLE*12 + AUXILIARY_PAIR + SECOND_PAIR + CYCLE*4 + AUXILIARY_PAIR*3 +
    CYCLE*21 + AUXILIARY_PAIR + SECOND_PAIR + CYCLE*22 + AUXILIARY_PAIR*3 + CYCLE*6 +
    AUXILIARY_PAIR*3 + CYCLE*11 + OUTER_PAIR[:1] + AUXILIARY_PAIR*3 + OUTER_PAIR[1:] +
    CYCLE*7 + INIT + CYCLE*2 + INIT + CYCLE*23 + INIT + CYCLE*3 + INIT + CYCLE*4)
INITIALIZATIONS = {37335: '0x1426ab2b8', 37350: '0x1426abce8',
                   37512: '0x1427168d8', 37534: '0x1426b8d68'}
STATUS = 'ACTUAL_NEW_KNOWN_API_CONTRACTS_AND_IMPORT_TARGETS_AUDITED_NOT_GAMEPLAY'
CAPTURE_SHA256 = 'fa1d441d0c5779800bac8ee7feb8e10d4302090306ed9e05615f01495addd601'
CANDIDATE_SHA256 = 'cbce7d19695c25a2c2cdfc40142143439a55c5af0e2b90f8cf130675a749182f'
BEFORE_SHA256 = '6c28e4c1d59383c5c8db5b0236511cd77f542200e8f7a2b4f6fe24e4d643bfe6'
PRIOR_AUDIT_SHA256 = '4166da60e89e5913fb041781a068d67499d4224e458da79dc0bb67afc97cf88d'


INHERITED = ('offlineCompilerExtension', 'unsignedDiv32Extension', 'packedIntegerFloatSiteExtension',
             'packedDoubleIntegerExtension', 'memoryUnpackExtension', 'signedDivMemory32Extension',
             'capturedPackedIntFloatExtension', 'declaredRetTransferExtension', 'capturedSqrtPSExtension')
CONTINUATIONS = (0x140aa301c, 0x140aa3031)


PROFILE_ROOT = BASE / 'initializer-capacity-profile-qualified-v1'
PROFILE_SHA256 = '194019eff327465de9f152406b98d36a766a155d0f5b47556b2711d5bc3a92fc'


def context_contract(manifest, parent, profile):
    assert manifest['executionEntryRoots'] == parent['executionEntryRoots']
    assert all(manifest[name] == parent[name] for name in INHERITED)
    assert all(at in parent['returnSites'] for at in CONTINUATIONS)
    assert manifest['returnSites'] == parent['returnSites']
    extension = manifest['declaredRetTransferExtension']
    assert extension['globalReturnSitesUnchanged'] is True
    assert extension['admittedReturnSources'] == [0x140cf50c0]
    assert extension['returnSource'] == 0x140cf50c0 and extension['target'] == 0x1417f80e0
    assert extension['onlyExactSource'] is True
    assert extension['targetGuardOrder'] == 'after-ret-commit-next-dispatch'
    # This is a separately qualified offline compiler profile, not a runtime
    # quota/permission change or a new instruction/API implementation.
    assert manifest['additionalInitializerWindowProfile'] == parent['additionalInitializerWindowProfile'] == LEGACY_METADATA
    assert manifest['boundedInitializerWindowsProfile'] == PROFILE_METADATA
    assert 'boundedInitializerWindowsProfile' not in parent
    assert manifest['constructorIntakeStaticProfile'] == dict(parent['constructorIntakeStaticProfile'], maximumWindows=1024)
    assert manifest['sourceSHA256'] == dict(parent['sourceSHA256'],
        **{'jsnow/Compiler/PreparePE.py': profile['candidatePreparePESHA256']})
    assert manifest['maximumStaticInstructions'] == parent['maximumStaticInstructions'] == 131072


def context_controls(manifest, parent, profile):
    context_contract(manifest, parent, profile)
    # Shallow descriptor mutations share the large operation map read-only.
    canonical = core.digest(core.encoded({key: manifest[key] for key in
        (*INHERITED, 'returnSites', 'executionEntryRoots', 'additionalInitializerWindowProfile', 'boundedInitializerWindowsProfile', 'constructorIntakeStaticProfile', 'sourceSHA256', 'maximumStaticInstructions')}))
    rejected = []
    candidates = [
        ('entry-root-catalog', dict(manifest, executionEntryRoots=[])),
        ('missing-ordinary-continuation', dict(manifest, returnSites=[x for x in manifest['returnSites'] if x != CONTINUATIONS[0]])),
        ('extra-ordinary-return-token', dict(manifest, returnSites=sorted(set(manifest['returnSites']) | {0x140000001}))),
    ]
    for name in INHERITED:
        candidates.append(('changed-' + name, dict(manifest, **{name:dict(manifest[name], unqualifiedMutation=True)})))
    candidates += [
        ('unqualified-window-profile', dict(manifest, boundedInitializerWindowsProfile={})),
        ('changed-legacy-profile', dict(manifest, additionalInitializerWindowProfile={})),
        ('changed-static-cap', dict(manifest, maximumStaticInstructions=131073)),
        ('unqualified-compiler-delta', dict(manifest, sourceSHA256=dict(parent['sourceSHA256']))),
        ('changed-profile-geometry', dict(manifest, constructorIntakeStaticProfile=dict(manifest['constructorIntakeStaticProfile'], maximumWindows=1025))),
    ]
    for label, candidate in candidates:
        try:
            context_contract(candidate, parent, profile)
        except (AssertionError, KeyError, ValueError, TypeError):
            rejected.append(label)
        else:
            raise AssertionError('corrupt context descriptor accepted: ' + label)
    assert core.digest(core.encoded({key: manifest[key] for key in
        (*INHERITED, 'returnSites', 'executionEntryRoots', 'additionalInitializerWindowProfile', 'boundedInitializerWindowsProfile', 'constructorIntakeStaticProfile', 'sourceSHA256', 'maximumStaticInstructions')})) == canonical
    return dict(contextCorruptionControls=rejected, contextControlsPreserveInputDescriptors=True)



def prefix(raw, count):
    return dict(raw, apiTrace=raw['apiTrace'][:count])


def pointer_progression(raw):
    """Check live allocation/cursor history; no copied payload is observed here."""
    trace = raw['apiTrace']
    resize = next(c for c in reversed(trace[:FIRST]) if c['function'] == 'HeapReAlloc' and c['raxAfter'] != '0x0')
    assert resize['call'] == 36527
    assert resize['arguments'] == ['0x600000000010', '0x0', '0x72007160', '0x4000']
    assert resize['raxAfter'] == '0x7200a160'
    prior_end = next(c for c in reversed(trace[:FIRST]) if (c['function'],c['ip']) == CYCLE[5])
    base, cursor = metadata.word(resize['raxAfter']), metadata.word(prior_end['arguments'][0])
    assert cursor == 0x7200d238
    index, registrations = FIRST, 0
    while index < END:
        if (trace[index]['function'],trace[index]['ip']) != CYCLE[0]:
            index += 1
            continue
        assert metadata.word(trace[index+1]['raxAfter']) == base
        assert metadata.word(trace[index+2]['raxAfter']) == cursor
        assert list(map(metadata.word,trace[index+3]['arguments'][:3])) == [0x600000000010,0,base]
        assert metadata.word(trace[index+3]['raxAfter']) == 0x4000
        assert metadata.word(trace[index+5]['arguments'][0]) == cursor+8
        cursor += 8; registrations += 1; index += len(CYCLE)
    assert registrations == 115 and cursor == 0x7200d5d0 and cursor <= base+0x4000
    return dict(retainedResizeCall=36527,retainedLiveBase=hex(base),requestedBytes=0x4000,
        initialCursor='0x7200d238',finalCursor=hex(cursor),registrations=registrations,
        newAllocationOrResizeObserved=False,copiedPayloadQualified=False)


def validate(raw, manifest):
    trace = raw['apiTrace']
    assert len(trace) == END and raw['apiTraceTruncated'] is False
    assert dict(Counter(c['function'] for c in trace[FIRST:END])) == COUNTS
    assert [(c['function'],c['ip']) for c in trace[FIRST:END]] == list(OBSERVED_ORDER)
    proof = known_check(raw,manifest,FIRST,COUNTS)
    assert proof['criticalSectionEventsBalanced']
    assert trace[FIRST-1]['lastErrorAfterReadable']
    previous_error = trace[FIRST-1]['lastErrorAfter']
    initializations = []
    for call in trace[FIRST:END]:
        metadata.metadata(call,trace,manifest)
        metadata.word(call['raxBefore']);metadata.word(call['raxAfter'])
        for field in ('lastErrorBefore','lastErrorAfter'):
            assert type(call[field]) is int and 0 <= call[field] <= 0xffffffff
        assert call['lastErrorBefore'] == previous_error
        previous_error = call['lastErrorAfter']
        if call['function'] == 'InitializeCriticalSectionAndSpinCount':
            assert call['arguments'][0] == INITIALIZATIONS[call['call']]
            # Exact spin count, BOOL result, 40-byte pre/post state and absence
            # of an already-live critical section are checked by the old model.
            initializations.append(dict(record=call['call'],address=call['arguments'][0],
                spinCount=1000,structureBytes=40,zeroPreimageChecked=True,
                unlockedPostimageChecked=True,preservedLastError=call['lastErrorAfter']))
        else:
            assert call['outputBefore'] == call['outputAfter'] == metadata.EMPTY
    assert len(initializations) == 4
    return dict(**proof,encodedCursorProgression=pointer_progression(raw),
        criticalInitializations=initializations,importInstructionTargetsChecked=True,
        actualAllocationAndCriticalSectionHistoryChecked=True,
        auxiliaryAndNestedLockLifetimesChecked=True,observedCallOrderAndSitesChecked=True,
        lastErrorContinuityChecked=True,
        lockRAXPreservationIsRetainedPolicyNotWindowsReturnValue=True,rawEvidenceModified=False)


def records(before, after, manifest):
    assert all(len(raw['apiTrace']) >= END and raw['apiTraceTruncated'] is False for raw in (before,after))
    projected = [prefix(raw,END) for raw in (before,after)]
    proofs = [validate(raw,manifest) for raw in projected]
    assert proofs[0] == proofs[1]
    _,compare = model(FIRST,COUNTS)
    return dict(**proofs[0],knownRecordComparison=compare(*projected,manifest),
        requiredArgumentsAndResultsCompared=True,unusedRegistersAndStackValuesNotAPIInputs=True,
        laterRecordsAudited=False)


def unhandled_boundary(raw, manifest):
    """Bind the failed final dispatch separately; this does not implement Bink."""
    assert raw['status'] == 9 and raw['missingLibrary'] == 'bink2w64.dll'
    assert raw['missingFunction'] == 'BinkStartAsyncThread'
    assert raw['stopAddress'] == raw['resumeAddress'] == '0x140dbb7a2'
    assert raw['stopTarget'] == '0x7fff0000111f'
    operation = manifest['operations'][str(0xdbb7a2)]
    assert operation['opcode'] == 255 and operation['allowed'] is True
    assert operation['bytes'] == operation['guardExpectedBytes'] == 'ff157c95b100'
    entry = manifest['imports'][str(operation['importSlot'])]
    assert entry == dict(name='BinkStartAsyncThread',library='bink2w64.dll',function=0x111f)
    assert metadata.word(raw['stopTarget']) == 0x7fff00000000+entry['function']
    snapshot = raw['sliceSamples'][-1]
    assert snapshot['ip'] == raw['resumeAddress'] and snapshot['apiCalls'] == raw['apiCalls']
    assert snapshot['instructions'] == raw['nativeInstructions']
    assert snapshot['registers'][1:3] == ['0x1','0x0']
    assert not any(c['library'] == 'bink2w64.dll' for c in raw['apiTrace'])
    return dict(library=entry['library'],function=entry['name'],instruction=raw['resumeAddress'],
        target=raw['stopTarget'],RCX='0x1',RDX='0x0',handledRecordAbsent=True,
        dispatchAttemptObserved=True,implemented=False,returnValueInvented=False)


def controls(raw, before, manifest):
    """Target new initialization/nesting/progression, retaining older proof edges."""
    trace = raw['apiTrace'];enter=FIRST;decode=FIRST+1;heap=FIRST+3;encode=FIRST+4
    inits=[n for n in range(FIRST,END) if trace[n]['function'] == INIT[0][0]]
    outer=next(n for n in range(FIRST,END) if (trace[n]['function'],trace[n]['ip']) == OUTER_PAIR[0])
    second=next(n for n in range(FIRST,END) if (trace[n]['function'],trace[n]['ip']) == SECOND_PAIR[0])
    allocation=36526;outer_history=923;auxiliary_history=223
    assert trace[outer_history]['arguments'][0] == trace[outer]['arguments'][0] == '0x142c52a00'
    assert trace[auxiliary_history]['arguments'][0] == trace[second]['arguments'][0] == '0x141f1b498'
    seed=metadata.word(trace[30]['raxAfter'])
    from compare_jsnow_pointer_encoding import rol17
    def decode_value(call,value):
        call['arguments'][0]=hex(seed^rol17(value));call['raxAfter']=hex(value)
    def encode_value(call,value):
        call['arguments'][0]=hex(value);call['raxAfter']=hex(seed^rol17(value))
    cases=[]
    for n in inits:
        for label,mutate in (
            ('spin',lambda c:c['arguments'].__setitem__(1,'0x0')),
            ('BOOL-result',lambda c:c.update(raxAfter='0x0')),
            ('nonzero-preimage',lambda c:c['outputBefore'].update(hex='01'+'00'*39)),
            ('locked-postimage',lambda c:c['outputAfter'].update(hex='00'*40)),
            ('target',lambda c:c.update(target='0x0')),
            ('last-error',lambda c:c.update(lastErrorAfter=1)),
        ):cases.append(('init-'+str(n+1)+'-'+label,n,mutate))
    cases += [
        ('init-reuses-prior-live-lock',inits[0],lambda c:c['arguments'].__setitem__(0,trace[enter]['arguments'][0])),
        ('init-output-address',inits[0],lambda c:c['outputAfter'].update(address='0x0')),
        ('init-output-width',inits[0],lambda c:c['outputBefore'].update(bytes=39)),
        ('init-output-unreadable',inits[-1],lambda c:c['outputAfter'].update(readable=False)),
        ('outer-enter-unknown-lock',outer,lambda c:c['arguments'].__setitem__(0,'0x0')),
        ('outer-leave-wrong-known-lock',outer+7,lambda c:c['arguments'].__setitem__(0,trace[enter]['arguments'][0])),
        ('outer-VOID-RAX-policy',outer,lambda c:c.update(raxAfter='0x0')),
        ('outer-lock-initialization-history',outer_history,lambda c:c['arguments'].__setitem__(0,'0x0')),
        ('second-site-initialization-history',auxiliary_history,lambda c:c['arguments'].__setitem__(0,'0x0')),
        ('second-site-import-provenance',second,lambda c:c.update(nativeLookupCall=1)),
        ('coherent-stale-base-decode',decode,lambda c:decode_value(c,0x72007160)),
        ('coherent-skipped-cursor-decode',decode+1,lambda c:decode_value(c,0x7200d240)),
        ('coherent-skipped-cursor-encode',encode+1,lambda c:encode_value(c,0x7200d248)),
        ('heap-handle',heap,lambda c:c['arguments'].__setitem__(0,'0x0')),
        ('heap-flags',heap,lambda c:c['arguments'].__setitem__(1,'0x8')),
        ('heap-live-base',heap,lambda c:c['arguments'].__setitem__(2,'0x72007160')),
        ('last-live-size',END-4,lambda c:c.update(raxAfter='0x3000')),
        ('first-call-ordinal',enter,lambda c:c.update(call=0)),
        ('pointer-seed-history',30,lambda c:c.update(raxAfter='0x0')),
        ('prior-last-error-continuity',FIRST-1,lambda c:c.update(lastErrorAfter=1)),
        ('init-stack-position',inits[0],lambda c:c['stackArgumentSlots'][0].update(position=6)),
    ]
    rejected=[]
    def reject(label,bad,candidate=manifest):
        try:validate(bad,candidate)
        except (AssertionError,KeyError,ValueError,TypeError):rejected.append(label)
        else:raise AssertionError('corrupt vtable-object API evidence accepted: '+label)
    for label,n,mutate in cases:
        bad=dict(raw,apiTrace=list(trace));bad['apiTrace'][n]=copy.deepcopy(trace[n]);mutate(bad['apiTrace'][n]);reject(label,bad)
    reject('missing-tail-record',dict(raw,apiTrace=trace[:-1]))
    reject('truncated-trace',dict(raw,apiTraceTruncated=True))
    assert trace[decode]['function'] == trace[decode+1]['function'] == 'DecodePointer'
    for label,a,b in (('same-function-decode-sites-reordered',decode,decode+1),
                      ('nested-outer-leave-before-enter',outer,outer+7),
                      ('same-site-initializations-reordered',inits[0],inits[1])):
        bad=dict(raw,apiTrace=list(trace))
        bad['apiTrace'][a]=dict(trace[b],call=a+1);bad['apiTrace'][b]=dict(trace[a],call=b+1)
        reject(label,bad)
    for n in (inits[0],second,outer):
        key=str(metadata.word(trace[n]['ip'])-0x140000000)
        for field,value in (('guardExpectedBytes','00'),('allowed',False)):
            candidate=dict(manifest,operations=dict(manifest['operations']))
            candidate['operations'][key]=dict(candidate['operations'][key],**{field:value})
            reject('prepared-'+str(n+1)+'-'+field,raw,candidate)
        slot=str(manifest['operations'][key]['importSlot'])
        candidate=dict(manifest,imports=dict(manifest['imports']))
        candidate['imports'][slot]=dict(candidate['imports'][slot],function=0)
        reject('prepared-'+str(n+1)+'-import-target',raw,candidate)
    retained=[]
    for n in (30,auxiliary_history,outer_history,allocation,FIRST-1):
        bad=prefix(raw,FIRST);bad['apiTrace'][n]=dict(trace[n],call=0)
        try:previous_compare(before,bad,manifest)
        except (AssertionError,KeyError,ValueError,TypeError):retained.append(dict(record=n+1,corruption='call-ordinal'))
        else:raise AssertionError('corrupt retained record accepted: '+str(n+1))
    unused=dict(raw,apiTrace=list(trace))
    required=dict(EnterCriticalSection=1,LeaveCriticalSection=1,EncodePointer=1,DecodePointer=1,
                  HeapSize=3,InitializeCriticalSectionAndSpinCount=2)
    for n in range(FIRST,END):
        call=copy.deepcopy(trace[n]);unused['apiTrace'][n]=call
        for argument in range(required[call['function']],4):call['arguments'][argument]='0xdeadbeef12345678'
        call['raxBefore']='0x123456789abcdef0'
        if call['function'] in ('EnterCriticalSection','LeaveCriticalSection'):call['raxAfter']=call['raxBefore']
        for slot in call['stackArgumentSlots']:slot['value']='0xffffffffffffffff'
    unused_proof=records(raw,unused,manifest)
    assert unused_proof['knownRecordComparison']['recordsWithRawDifferences'] == END-FIRST
    # Bink metadata is a separate failed dispatch, never a handled-call model.
    boundary_rejections=[]
    for field,value in (('missingLibrary','kernel32.dll'),('missingFunction','UnqualifiedBinkStub'),
                        ('stopTarget','0x0'),('status',0)):
        try:unhandled_boundary(dict(raw,**{field:value}),manifest)
        except (AssertionError,KeyError,ValueError,TypeError):boundary_rejections.append(field)
        else:raise AssertionError('corrupt unhandled boundary accepted: '+field)
    return dict(rejectedControls=rejected,retainedPrefixCorruptionControls=retained,
        unhandledBoundaryCorruptionControls=boundary_rejections,
        historicalAllocationAndLockCorruptionsRejected=True,
        ownedUnusedArgumentsStackAndVoidRAXAccepted=unused_proof,
        ownedPointerVectorsAreNotCapturedGameOutcomes=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    output = parser.parse_args().output.resolve(); output.relative_to(BASE)
    assert not output.exists(), 'Never overwrite failed or successful evidence'
    capture, prior = BASE/'gta-vtable-object-startup-v1', BASE/'gta-scalar-object-startup-v2'
    candidate, context = BASE/'gta-observed-vtable-object-code-v1', BASE/'gta-observed-scalar-object-code-v1'
    prior_audit, profile_path = BASE/'scalar-object-api-tail-audited-v1.json', PROFILE_ROOT/'receipt.json'
    transfer_root, sqrt_root = BASE/'declared-ret-transfer-qualified-v1', BASE/'packed-sqrt-qualified-v1'
    protected = (capture, prior, candidate, context, PROFILE_ROOT, transfer_root, sqrt_root,
                 BASE/'initializer-window-profile-qualified-v1', BASE/'registry-runtime-v2',
                 BASE/'local-source-v1', BASE/'constructor-complete-profile-design-v1')
    assert all(output != path and path not in output.parents for path in protected)
    sources = ('Scripts/audit_jsnow_vtable_object_api_tail.py', 'Scripts/jsnow_vtable_object_startup_prefix.py',
        'Scripts/check_jsnow_constructor_batch_model.py', 'Scripts/check_jsnow_virtual_range_api_tail.py',
        'Scripts/check_jsnow_empty_format_api_tail.py', 'Scripts/audit_jsnow_known_api_tail.py',
        'Scripts/compare_jsnow_pointer_encoding.py', 'Scripts/jsnow_scalar_object_startup_prefix.py',
        'Scripts/audit_jsnow_scalar_object_api_tail.py', CAPACITY_SOURCE, PROFILE_SOURCE)
    inputs = [capture/'receipt.json', capture/'reentry.stdout', prior/'receipt.json', prior/'reentry.stdout',
        candidate/'receipt.json', candidate/'prepared/manifest.json', context/'receipt.json',
        context/'prepared/manifest.json', prior_audit, profile_path]
    report = dict(status='INCOMPLETE', firstNewRecord=FIRST+1, retainedPrefixRecords=END,
        records=END-FIRST, functionCounts=COUNTS, captureReceiptSHA256=sha(inputs[0]),
        priorReceiptSHA256=sha(inputs[2]), preparationReceiptSHA256=sha(inputs[4]), manifestSHA256=sha(inputs[5]),
        retainedHistorical139TailAuditSHA256=sha(prior_audit), windowProfileProofSHA256=sha(profile_path),
        sourceSHA256={name:sha(ROOT/name) for name in sources},
        inputSHA256={str(path.relative_to(ROOT)):sha(path) for path in inputs},
        newAPIImplemented=False, binkImplemented=False, newHandledRecords=843, newDispatchAttempts=844,
        finalUnhandledDispatches=1, genericKnownSetChanged=False, globalHistoricalModelMutated=False,
        actualResizePayloadCaptured=False, copiedPayloadQualified=False, newResizeObserved=False,
        gameRerun=False, gameFrameProduced=False, phoneUsed=False)
    try:
        assert (sha(inputs[0]),sha(inputs[4]),sha(inputs[2]),sha(prior_audit),sha(profile_path)) == (
            CAPTURE_SHA256,CANDIDATE_SHA256,BEFORE_SHA256,PRIOR_AUDIT_SHA256,PROFILE_SHA256)
        current, previous, recipe, parent_receipt = [read(path) for path in (inputs[0],inputs[2],inputs[4],inputs[6])]
        for folder, receipt in ((capture,current),(prior,previous),(candidate,recipe),(context,parent_receipt)):
            core.verify_files(folder,receipt)
            for name in ('inputSHA256','evidenceSHA256'):
                assert all(sha(ROOT/path) == value for path,value in receipt.get(name,{}).items())
        assert current['stage'] == previous['stage'] == 'complete'
        assert current['status'] == previous['status'] == 'BOUNDED_ORIGINAL_GTA_BATCH_OBSERVED_NOT_GAMEPLAY'
        assert recipe['status'] == 'CURRENT_CAPTURED_FRONTIERS_PRODUCTION_GRAPH_PREPARED_NOT_QUALIFIED_OR_EXECUTED'
        assert current['previousStartupReceiptSHA256'] == sha(inputs[2])
        assert current['preparedReceiptSHA256'] == sha(inputs[4])
        assert Path(current['preparationDirectory']).resolve() == candidate
        assert current['gameSHA256'] == previous['gameSHA256']
        assert recipe['specificCapturedVtableObjectOnly'] and recipe['capturedVtableObjectInstructions'] == 8
        assert recipe['capturedVtableObjectBytes'] == 26 and recipe['runtimeChanged'] is False
        assert recipe['instructionEmittersChanged'] is recipe['emitterScopesChanged'] is False
        assert recipe['existingCompilerSourcesChanged'] and recipe['compilerPreparationProfileChanged'] and recipe['onlyPreparePECompilerSourceChanged']
        assert recipe['executionBoundsChanged'] is False
        assert recipe['ordinaryCallContinuationsAdded'] == current['ordinaryCallContinuationsAdded'] == []
        assert recipe['globalReturnSitesByteIdentical'] is current['globalReturnSitesByteIdentical'] is True
        assert recipe['captureReceiptSHA256'] == sha(inputs[2])
        assert recipe['previousPreparationReceiptSHA256'] == previous['preparedReceiptSHA256'] == sha(inputs[6])
        assert Path(recipe['preparationParentPath']).resolve() == context
        raw, before, manifest, parent = [read(path) for path in (inputs[1],inputs[3],inputs[5],inputs[7])]
        assert current['result'] == raw and previous['result'] == before
        assert current['artifactSHA256']['reentry.stdout'] == sha(inputs[1])
        assert previous['artifactSHA256']['reentry.stdout'] == sha(inputs[3])
        assert current['manifestSHA256'] == recipe['manifestSHA256'] == report['manifestSHA256']
        assert recipe['artifactSHA256']['prepared/manifest.json'] == report['manifestSHA256']
        assert parent_receipt['manifestSHA256'] == previous['manifestSHA256'] == sha(inputs[7])
        assert manifest['inputSHA256'] == current['gameSHA256']
        assert current['localInputBinding'] == previous['localInputBinding']
        assert len(before['apiTrace']) == FIRST and current['additionalBackendRecords'] == raw['apiTrace'][FIRST:]
        report['unhandledFinalImport'] = unhandled_boundary(raw,manifest)
        assert current['apiDispatchDelta'] == raw['apiCalls']-before['apiCalls'] == 844
        assert len(raw['apiTrace'])-len(before['apiTrace']) == 843
        assert current['nativeBudgetDelta'] == raw['nativeInstructions']-before['nativeInstructions'] == 275154
        assert raw['nativeInstructions'] == 14505003984 and raw['apiCalls'] == 37566
        assert not raw['interpreterInstructions'] and raw['observationWallLimitReached'] is False
        limits = ('instructionCeiling','nativeWallSeconds','processDeadlineSeconds','targetFollowupInstructions')
        assert tuple(current[key] for key in limits) == (18000000000,1485,1500,4000000)
        assert all(current[key] == previous[key] for key in limits)
        assert current['compiledRuntimeChanged'] is False
        assert current['compiledRuntimeSourceSHA256'] == previous['compiledRuntimeSourceSHA256']
        runtime = Path(current['actualCompiledSourceRoot']).resolve()
        assert runtime == BASE/'registry-runtime-v2'
        assert all(sha(runtime/name) == value for name,value in current['compiledRuntimeSourceSHA256'].items())
        roots = read(candidate/'execution-entry-roots.json')
        assert roots == manifest['executionEntryRoots'] == parent['executionEntryRoots'] == read(context/'execution-entry-roots.json')
        assert read(candidate/'options.json')['execution_entry_roots'] == roots
        profile = read(profile_path); compiler_tree = window_profile(profile,profile_path,parent)
        assert current['windowProfileProofSHA256'] == recipe['windowProfileProofSHA256'] == sha(profile_path)
        assert Path(current['windowProfileProofPath']).resolve() == Path(recipe['windowProfileProofPath']).resolve() == profile_path
        assert Path(current['compilerTree']).resolve() == Path(recipe['compilerTree']).resolve() == compiler_tree
        context_contract(manifest,parent,profile); report.update(context_controls(manifest,parent,profile))
        assert current['allNineInheritedExtensionsByteIdentical'] and recipe['allNineInheritedExtensionsByteIdentical']
        assert recipe['inheritedExtensionMetadata'] == {name:manifest[name] for name in INHERITED}
        assert manifest['capturedSqrtPSExtension'] == recipe['capturedSqrtPSExtension'] == current['capturedSqrtPSExtension']
        windows, old_windows = read(candidate/'execution-windows.json'), read(context/'execution-windows.json')
        assert len(windows) == 514 and len(old_windows) == 513
        assert [row for row in windows if row['rva'] != 0xbc48a0] == old_windows
        assert [row for row in windows if row['rva'] == 0xbc48a0] == [dict(rva=0xbc48a0,
            hex=''.join(row['bytes'] for row in read(Path(recipe['planningPath'])/'code-provenance.json')['instructions']),
            provenanceSHA256=read(Path(recipe['planningPath'])/'receipt.json')['provenanceSHA256'])]
        assert sum(len(bytes.fromhex(row['hex'])) for row in windows) == 1695927
        assert all(sum(bool(op.get('preparationScopeStop')) for op in value['operations'].values()) == 10 for value in (manifest,parent))
        transfer_path = Path(recipe['declaredReturnQualificationPath']).resolve()
        assert transfer_path == transfer_root/'receipt.json'
        transfer = read(transfer_path);core.verify_files(transfer_root,transfer)
        assert transfer['status'] == 'EXACT_DECLARED_RET_TRANSFER_MATCHES_INTEL_AND_CORE_WITH_SITE_LOCAL_POLICY_NOT_GAMEPLAY'
        extension = manifest['declaredRetTransferExtension']
        assert extension == recipe['declaredRetTransferExtension'] == parent['declaredRetTransferExtension']
        assert sha(transfer_path) == recipe['declaredReturnQualificationSHA256'] == current['declaredReturnQualificationSHA256'] == extension['qualificationSHA256']
        assert extension['sourceSHA256'] == transfer['sourceSHA256'][extension['source']] == sha(ROOT/extension['source'])
        assert current['declaredReturnBinding'] == recipe['declaredReturnBinding']
        sqrt_path = sqrt_root/'receipt.json';sqrt = read(sqrt_path);core.verify_files(sqrt_root,sqrt)
        assert sha(sqrt_path) == recipe['sqrtQualificationSHA256'] == current['sqrtQualificationSHA256'] == manifest['capturedSqrtPSExtension']['qualificationSHA256']
        originals = []
        for item in current['localInputBinding']['files']:
            path = Path(item['localPreparationFile']).resolve();path.relative_to(BASE)
            assert sha(path) == item['sha256'] and path.stat().st_size == item['bytes'];originals.append(path)
        extra = [context/'execution-entry-roots.json',context/'options.json',context/'execution-windows.json',
            candidate/'execution-entry-roots.json',candidate/'options.json',candidate/'execution-windows.json',
            Path(recipe['planningPath'])/'receipt.json',Path(recipe['planningPath'])/'code-provenance.json',transfer_path,sqrt_path,*originals,
            *(runtime/name for name in current['compiledRuntimeSourceSHA256']),
            *(compiler_tree/name for name in profile['candidateTreeSHA256'])]
        report['inputSHA256'].update({str(path.relative_to(ROOT)):sha(path) for path in extra})
        report.update(nineInheritedExtensionsUnchanged=True,qualifiedExtensionCount=9,ordinaryReturnCatalogByteIdentical=True,
            historicalLocalRetPolicyUnchanged=True,unchangedCompiledRuntimeAndExecutionBoundsBound=True,
            offlineWindowProfileQualifiedSeparately=True,offlineWindowProfileIsNotRuntimeAdmission=True,
            onlyQualifiedPreparePECompilerSourceDelta=True,priorWindowsByteIdentical=True,
            originalLocalInputsBoundWithoutFullGameIntegrityClaim=True)
        retained_audit = read(prior_audit);core.verify_files(prior_audit.parent,retained_audit)
        assert retained_audit['status'] == STATUS and retained_audit['records'] == 139
        assert retained_audit['retainedPrefixRecords'] == FIRST
        assert current['retainedAPITailAuditSHA256'] == sha(prior_audit)
        assert retained_audit['captureReceiptSHA256'] == sha(prior/'receipt.json')
        assert all(sha(ROOT/name) == digest for name,digest in retained_audit['inputSHA256'].items())
        canonical = core.digest(core.encoded(raw))
        report['proof'] = validate(raw,manifest)
        report['isolatedSelfComparison'] = records(raw,raw,manifest)
        report['prior36719RecordsCompared'] = previous_compare(before,prefix(raw,FIRST),manifest)
        assert json.loads(json.dumps(report['prior36719RecordsCompared'],allow_nan=False)) == current['comparison']
        report.update(controls(raw,before,manifest))
        assert core.digest(core.encoded(raw)) == canonical
        assert all(sha(ROOT/name) == value for name,value in report['sourceSHA256'].items())
        assert all(sha(ROOT/name) == value for name,value in report['inputSHA256'].items())
        window_profile(profile,profile_path,parent)
        report.update(status=STATUS,rawCanonicalSHA256=canonical,rawEvidenceModified=False,
            historical139TailAuditRetainedThroughCurrentFullComparison=True,wholeWindowsOracle=False,
            inventoryCountsNotAnExpectedGameSequence=True)
    except BaseException as error:
        report['failure'] = type(error).__name__+': '+str(error);raise
    finally:
        output.write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(dict(status=report['status'],records=report['records'],functionCounts=COUNTS,
        rejections=len(report['rejectedControls']),retainedRejections=len(report['retainedPrefixCorruptionControls']))))


if __name__ == '__main__':main()
