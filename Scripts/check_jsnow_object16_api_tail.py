#!/usr/bin/env python3
"""Audit a completed Object16 v2 API tail; never repair truncated v1 evidence.

Counts come from the completed, untruncated trace. Only the existing closed API
contracts are admitted. Earlier records supply state and retain their previous
qualification; this is not an independent Windows execution oracle.
"""
import argparse
from collections import Counter
import copy
import hashlib
import json
from pathlib import Path
import sys

sys.dont_write_bytecode = True
import check_jsnow_constructor_batch_model as core
import audit_jsnow_known_api_tail as known
import check_jsnow_virtual_range_api_tail as retained
from reconcile_jsnow_object16_prefix import complete_prefix

ROOT, BASE = core.ROOT, core.BASE
CAPTURE = BASE/'gta-object16-startup-v2'
PREVIOUS = BASE/'gta-leap-year-startup-v2'
TRUNCATED = BASE/'gta-object16-startup-v1'
PREPARED = BASE/'gta-object16-code-v1'
OUTPUT = BASE/'object16-api-tail-qualified-v1.json'
FIRST = 32506
MASK = (1 << 64)-1
EMPTY = dict(address='0x0', bytes=0, readable=False, hex='')
STATUS = 'OBJECT16_FULL_NEW_API_TAIL_CONTRACTS_AUDITED_NOT_GAMEPLAY'


def require(value, reason):
    if not value:
        raise ValueError(reason)


def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def word(value):
    require(type(value) is str, 'hex-word-string')
    number = int(value,16)
    require(0 <= number <= MASK and value == hex(number), 'canonical-uint64-word')
    return number


def check(raw, manifest, counts):
    """Use a private retained validator with this exact observed inventory."""
    count = sum(counts.values())
    require(type(raw.get('apiTraceTruncated')) is bool and raw['apiTraceTruncated'] is False,
            'untruncated-audit-view-required')
    require(type(raw.get('apiTrace')) is list and len(raw['apiTrace']) == FIRST+count,
            'exact-tail-extent')
    require(count > 0 and set(counts) <= known.KNOWN, 'new-independent-api-contract-required')
    proof = known.check(raw,manifest,FIRST,counts)
    for call in raw['apiTrace'][FIRST:]:
        require(type(call['call']) is int and call['call'] > FIRST and len(call['arguments']) == 4,
                'numbered-four-register-observation')
        for field in ('ip','target','stackPointer','raxBefore','raxAfter'):
            word(call[field])
        for argument in call['arguments']:
            word(argument)
        require(call['lastErrorBeforeReadable'] is True and call['lastErrorAfterReadable'] is True and
                type(call['lastErrorBefore']) is int and type(call['lastErrorAfter']) is int and
                call['lastErrorBefore'] == call['lastErrorAfter'] == 0,
                'observed-success-last-error-variant')
        require(call['nativeLookupCall'] == 0 and call['nativeModule'] == '0x0', 'static-import-provenance')
        for slot in call['stackArgumentSlots']:
            word(slot['value'])
            require(slot['readable'] is True and slot['overflow'] is False, 'candidate-stack-slot-readable')
        if call['function'] not in ('InitializeCriticalSectionAndSpinCount','QueryPerformanceCounter'):
            require(call['outputBefore'] == call['outputAfter'] == EMPTY, 'no-invented-output-window')
    return dict(**proof, exactImportTargetsAndLibrariesChecked=True,
                requiredArgumentsAndObservedVariantsChecked=True,
                candidateStackValuesUsedAsExtraArguments=False,
                historicalAllocationAndLockEventsUsedAsState=True,
                historicalAPIsNewlyIndependentlyQualified=False,
                enterLeaveRAXPreservationIsRetainedPolicyNotWindowsReturnValue=True)


def history_summary(raw):
    """Describe the state used by the retained checks, without a new API model."""
    allocations, locks = {}, {}
    events = Counter()
    inherited_locks = None
    for index, call in enumerate(raw['apiTrace']):
        require(type(call['call']) is int and call['call'] == index+1, 'contiguous-full-records')
        name, args, value = call['function'], list(map(word,call['arguments'])), word(call['raxAfter'])
        if index == FIRST:
            inherited_locks = dict(locks)
        if name == 'HeapAlloc' and value:
            allocations[value] = args[2];events[name] += 1
        elif name == 'HeapReAlloc' and value:
            require(args[2] in allocations, 'resize-history-live-allocation')
            del allocations[args[2]];allocations[value] = args[3];events[name] += 1
        elif name == 'HeapFree' and value and args[2]:
            require(args[2] in allocations, 'free-history-live-allocation')
            del allocations[args[2]];events[name] += 1
        if name in ('InitializeCriticalSection','InitializeCriticalSectionEx','InitializeCriticalSectionAndSpinCount'):
            require(args[0] not in locks, 'lock-initialized-once-while-live');locks[args[0]] = 0
        elif name == 'EnterCriticalSection':
            require(args[0] in locks, 'enter-initialized-lock');locks[args[0]] += 1
        elif name == 'LeaveCriticalSection':
            require(locks.get(args[0],0) > 0, 'leave-held-lock');locks[args[0]] -= 1
        elif name == 'DeleteCriticalSection':
            require(locks.get(args[0]) == 0, 'delete-unheld-lock');del locks[args[0]]
    require(inherited_locks is not None, 'actual-new-tail-required')
    return dict(historicalSuccessfulHeapEventsUsedAsState=dict(events), liveAllocationsAtStop=len(allocations),
                inheritedLockDepths={hex(a):n for a,n in inherited_locks.items()},
                finalLockDepths={hex(a):n for a,n in locks.items()},
                allFinalRecordedLocksUnheld=all(n == 0 for n in locks.values()),
                traceEndingInsideHeldLockWouldRemainExplicit=True,
                heapPayloadCopyOrResizeContentsObserved=False)


def altered(raw,index,edit):
    trace = raw['apiTrace'].copy()
    trace[index] = copy.deepcopy(trace[index])
    edit(trace[index])
    return dict(raw,apiTrace=trace)


def controls(raw,manifest,counts):
    """Copy one altered record per rejection, never deep-copy the 32K prefix."""
    rejected = []
    def reject(label,value):
        try:
            check(value,manifest,counts)
        except (ValueError,AssertionError,KeyError,TypeError,OverflowError):
            rejected.append(label)
        else:
            raise AssertionError('altered trace admitted:'+label)
    first = FIRST
    reject('truncated-full-trace',dict(raw,apiTraceTruncated=True))
    reject('short-full-tail',dict(raw,apiTrace=raw['apiTrace'][:-1]))
    for label,field,value in [
        ('gapped-new-record','call',FIRST+2),('unhandled','handled',0),
        ('wrong-import-target','target','0x0'),('wrong-import-library','library',''),
        ('unobserved-name-source','nameSource','unobserved'),('native-lookup','nativeLookupCall',1),
        ('native-module','nativeModule','0x1'),('last-error','lastErrorAfter',1),
        ('unreadable-last-error','lastErrorBeforeReadable',False),
        ('uint64-result-overflow','raxAfter','0x10000000000000000')]:
        reject(label,altered(raw,first,lambda c,f=field,v=value:c.update({f:v})))
    reject('candidate-stack-address',altered(raw,first,
           lambda c:c['stackArgumentSlots'][0].update(address='0x0')))
    absent = next((i for i in range(FIRST,len(raw['apiTrace']))
                   if raw['apiTrace'][i]['function'] not in ('InitializeCriticalSectionAndSpinCount','QueryPerformanceCounter')),None)
    if absent is not None:
        reject('invented-output-window',altered(raw,absent,
               lambda c:c['outputAfter'].update(readable=True)))
    find = lambda name:next(i for i in range(FIRST,len(raw['apiTrace'])) if raw['apiTrace'][i]['function'] == name)
    cases = []
    if 'HeapSize' in counts:
        i = find('HeapSize')
        cases += [('heap-handle',i,lambda c:c['arguments'].__setitem__(0,'0x0')),
                  ('heap-flags',i,lambda c:c['arguments'].__setitem__(1,'0x8')),
                  ('heap-pointer',i,lambda c:c['arguments'].__setitem__(2,'0x0')),
                  ('heap-size-result',i,lambda c:c.update(raxAfter=hex(word(c['raxAfter'])+1)))]
        address = raw['apiTrace'][i]['arguments'][2]
        origin = next((j for j in range(i-1,-1,-1) if raw['apiTrace'][j]['function'] in ('HeapAlloc','HeapReAlloc') and
                       raw['apiTrace'][j]['raxAfter'] == address),None)
        require(origin is not None, 'queried-allocation-origin')
        position = 2 if raw['apiTrace'][origin]['function'] == 'HeapAlloc' else 3
        cases.append(('allocation-history-size',origin,
                      lambda c,p=position:c['arguments'].__setitem__(p,hex(word(c['arguments'][p])+1))))
    for name in ('EncodePointer','DecodePointer'):
        if name in counts:
            cases.append((name+'-arithmetic',find(name),lambda c:c.update(raxAfter=hex(word(c['raxAfter'])^1))))
    if {'EncodePointer','DecodePointer'} & set(counts):
        cases.append(('historical-process-secret',30,lambda c:c.update(raxAfter=hex(word(c['raxAfter'])^1))))
    for name in ('EnterCriticalSection','LeaveCriticalSection'):
        if name in counts:
            cases.append((name+'-uninitialized-object',find(name),lambda c:c['arguments'].__setitem__(0,'0x0')))
    if 'InitializeCriticalSectionAndSpinCount' in counts:
        i = find('InitializeCriticalSectionAndSpinCount')
        cases += [('unobserved-spin-count',i,lambda c:c['arguments'].__setitem__(1,'0x3e9')),
                  ('critical-init-result',i,lambda c:c.update(raxAfter='0x0')),
                  ('critical-init-before',i,lambda c:c['outputBefore'].update(hex='01'+c['outputBefore']['hex'][2:])),
                  ('critical-init-after',i,lambda c:c['outputAfter'].update(hex='00'+c['outputAfter']['hex'][2:]))]
    if 'QueryPerformanceCounter' in counts:
        i = find('QueryPerformanceCounter')
        cases += [('counter-result',i,lambda c:c.update(raxAfter='0x0')),
                  ('counter-window-address',i,lambda c:c['outputAfter'].update(address='0x0'))]
    if 'timeGetTime' in counts:
        cases.append(('tick-over-DWORD',find('timeGetTime'),lambda c:c.update(raxAfter='0x100000000')))
    for label,index,edit in cases:
        reject(label,altered(raw,index,edit))
    # Unused R9/candidate stack values and VOID-return observations are not
    # Windows arguments/results. Preserve every required argument and identity.
    trace = raw['apiTrace'].copy()
    for index in range(FIRST,len(trace)):
        call = copy.deepcopy(trace[index]);trace[index] = call
        call['arguments'][3] = '0xdeadbeef'
        for slot in call['stackArgumentSlots']:
            slot['value'] = '0xcafebabe'
        if call['function'] in ('EnterCriticalSection','LeaveCriticalSection'):
            call['raxBefore'] = call['raxAfter'] = hex(word(call['raxAfter'])^0x1234)
        if call['function'] == 'timeGetTime':
            call['raxAfter'] = hex((word(call['raxAfter'])+1)&0xffffffff)
        if call['function'] == 'QueryPerformanceCounter':
            window = call['outputAfter'];value = int.from_bytes(bytes.fromhex(window['hex']),'little')
            window['hex'] = (value+1).to_bytes(8,'little').hex()
    variation = dict(raw,apiTrace=trace)
    check(variation,manifest,counts)
    compare = known.model(FIRST,counts)[1]
    accepted = compare(raw,variation,manifest)
    return dict(rejectedControls=rejected, acceptedUnusedRegistersStackAndVoidReturnVariation=accepted,
                copiesLimitedToOneRecordPerRejection=True, fullPrefixDeepCopiesPerformed=0)


def retained_prefix_comparison(before,after,manifest):
    """Only numbered stored records, with truncation clearing explicitly scoped."""
    require(before['apiTraceTruncated'] is True and len(before['apiTrace']) == 32768,
            'retained-v1-truncation-must-stay-explicit')
    count = len(before['apiTrace'])-FIRST
    require(count == 262 and len(after['apiTrace']) >= FIRST+count, 'retained-v1-prefix-extent')
    left = complete_prefix(before,FIRST+count,True)
    right = complete_prefix(after,FIRST+count,False)
    counts = dict(Counter(c['function'] for c in left['apiTrace'][FIRST:]))
    check(left,manifest,counts);check(right,manifest,counts)
    comparison = known.model(FIRST,counts)[1](left,right,manifest)
    require(before['apiTraceTruncated'] is True, 'raw-v1-flag-preserved')
    return dict(firstRecord=FIRST+1,lastRecord=FIRST+count,comparedRecords=count,comparison=comparison,
                projectionOnly=True,sourceV1TraceTruncated=True,validatorViewTraceTruncated=False,
                completeWithinRetainedPrefixOnly=True,v1FullTraceComplete=False,
                v1UncapturedValuesOrCountInferred=False,v1MissingTailReconstructed=False,
                v2RecordsAfterThisPrefixComparedToV1=False)


def bind_sources(capture,prefix):
    sources,bindings = {},{}
    for module in list(sys.modules.values()):
        filename = getattr(module,'__file__',None)
        if not filename:
            continue
        path = Path(filename).resolve()
        if not path.is_relative_to(ROOT/'Scripts') or path.suffix != '.py':
            continue
        name = str(path.relative_to(ROOT));digest = sha(path);sources[name] = digest
        if path == Path(__file__).resolve():
            continue
        if name in prefix['sourceSHA256']:
            require(digest == prefix['sourceSHA256'][name], 'prefix-retained-source:'+name)
            bindings[name] = 'prefixReconciliation.sourceSHA256'
        elif name in capture['sourceSHA256']:
            require(digest == capture['sourceSHA256'][name], 'capture-retained-source:'+name)
            bindings[name] = 'capture.sourceSHA256'
        else:
            key = 'runtime-sources/'+name
            require(digest == capture['artifactSHA256'][key] == sha(CAPTURE/key), 'frozen-contract-source:'+name)
            bindings[name] = 'capture.artifactSHA256/'+key
    return sources,bindings


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,default=OUTPUT)
    output = parser.parse_args().output.resolve()
    require(output == OUTPUT and not output.exists(), 'fresh-fixed-audit-output-required')
    # An active or failed replay is not an audit input. Do not create a receipt
    # before the completed run and its full raw result exist.
    capture = core.read(CAPTURE/'receipt.json')
    require(capture['status'] == 'ORIGINAL_GTA_OBJECT16_CONTINUATION_OBSERVED_NOT_GAMEPLAY' and
            capture['stage'] == 'complete' and capture['comparison']['all32506PriorAPIRecordsCompared'] and
            not capture.get('failure'), 'completed-v2-and-full-prior-comparison-required')
    report = dict(status='INCOMPLETE',firstNewRecord=FIRST+1,fullNewTailAudited=False,
                  sourceSHA256={str(Path(__file__).resolve().relative_to(ROOT)):sha(__file__)},
                  observedCountsAreNotAnExpectedGameSequence=True,newAPIImplemented=False,
                  historicalModelsChanged=False,rawEvidenceModified=False,gameRerun=False,
                  gameFrameProduced=False,gameplayQualified=False,phoneUsed=False,
                  wholeWindowsOracle=False,nativeWindowsOracleExecuted=False,
                  heapPayloadCopyOrResizeContentsQualified=False)
    evidence = {}
    def load(path,expected=None):
        data = path.read_bytes();digest = hashlib.sha256(data).hexdigest()
        require(expected is None or digest == expected,'input-digest:'+str(path))
        evidence[str(path.relative_to(ROOT))] = digest
        return json.loads(data)
    try:
        receipt = load(CAPTURE/'receipt.json')
        require(receipt == capture,'completed-capture-stable')
        del capture
        before = load(PREVIOUS/'receipt.json',receipt['previousStartupReceiptSHA256'])
        recipe = load(PREPARED/'receipt.json',receipt['preparedReceiptSHA256'])
        require(recipe['status'] == 'MATCHED_CURRENT_OBJECT16_WITH_EXISTING_EMITTERS_PREPARED_NOT_EXECUTED' and
                receipt['manifestSHA256'] == recipe['manifestSHA256'] and
                before['status'] == 'ORIGINAL_GTA_LEAP_YEAR_CONTINUATION_OBSERVED_NOT_GAMEPLAY' and before['stage'] == 'complete',
                'calendar-and-preparation-identities')
        raw = load(CAPTURE/'reentry.stdout',receipt['artifactSHA256']['reentry.stdout'])
        require(raw == receipt.pop('result'),'exact-current-main-result')
        require(raw['apiTraceTruncated'] is False and raw['interpreterInstructions'] == 0 and
                raw['observationWallLimitReached'] is False and len(raw['apiTrace']) > FIRST and
                len(raw['apiTrace']) <= receipt['diagnosticObserverCapacity'] == 40960,
                'complete-untruncated-observation')
        counts = dict(Counter(c['function'] for c in raw['apiTrace'][FIRST:]))
        report.update(records=len(raw['apiTrace'])-FIRST,functionCounts=counts,
                      fullTraceRecords=len(raw['apiTrace']),fullTraceTruncated=False)
        require(raw['instructionCeiling'] == 18000000000 and raw['followupInstructionLimit'] == 4000000 and
                (receipt['nativeWallSeconds'],receipt['processDeadlineSeconds']) == (1485,1500), 'unchanged-global-bounds')
        require(len(before['result']['apiTrace']) == FIRST and before['result']['apiTraceTruncated'] is False,
                'full-calendar-baseline')
        # The completed replay already compared the calendar prefix. Retain its
        # receipt identity without keeping a second complete 32K trace in RAM.
        del before['result']
        calendar = load(BASE/'leap-year-api-tail-qualified-v2.json',receipt['previousCalendarTailQualificationSHA256'])
        require(calendar['captureReceiptSHA256'] == receipt['previousStartupReceiptSHA256'] and calendar['records'] == 585,
                'previous-calendar-tail-proof')
        incomplete = load(TRUNCATED/'receipt.json',receipt['incompleteObject16AttemptReceiptSHA256'])
        require(incomplete['status'] == 'INCOMPLETE' and incomplete.get('failure'), 'v1-failure-preserved')
        truncated = load(TRUNCATED/'reentry.stdout',incomplete['artifactSHA256']['reentry.stdout'])
        require(truncated == incomplete.pop('result'),'exact-truncated-main-result')
        prefix = load(BASE/'object16-prefix-reconciliation-v1.json',receipt['prefixOnlyReconciliationSHA256'])
        require(prefix['status'] == 'PRIOR_PREFIX_ONLY_COMPARED_FULL_TRACE_INCOMPLETE_NOT_GAMEPLAY' and
                prefix['all32506PriorAPIRecordsComparedWithinExplicitPrefix'] and
                prefix['rawTraceTruncated'] is True and prefix['fullTraceValidationPassed'] is False,
                'prefix-only-reconciliation-identity')
        require(prefix['evidenceSHA256'][str((TRUNCATED/'receipt.json').relative_to(ROOT))] ==
                evidence[str((TRUNCATED/'receipt.json').relative_to(ROOT))], 'prefix-binds-this-v1')
        manifest = load(PREPARED/'prepared/manifest.json',receipt['manifestSHA256'])
        require(manifest['inputSHA256'] == receipt['gameSHA256'] == before['gameSHA256'] and
                incomplete['preparedReceiptSHA256'] == receipt['preparedReceiptSHA256'], 'same-title-and-object16-code')
        sources,bindings = bind_sources(receipt,prefix)
        report.update(sourceSHA256=sources,retainedContractSourceBindings=bindings)
        require(set(counts) <= known.KNOWN, 'new-independent-api-contract-required:'+','.join(sorted(set(counts)-known.KNOWN)))
        globals_before = (retained.FIRST,retained.COUNT,dict(retained.EXPECTED),dict(retained.REQUIRED))
        tail_digest = hashlib.sha256(json.dumps(raw['apiTrace'][FIRST:],sort_keys=True).encode()).hexdigest()
        report['proof'] = check(raw,manifest,counts)
        report['allocationAndLockHistory'] = history_summary(raw)
        report['retainedV1TailPrefixComparison'] = retained_prefix_comparison(truncated,raw,manifest)
        report['controls'] = controls(raw,manifest,counts)
        require(globals_before == (retained.FIRST,retained.COUNT,dict(retained.EXPECTED),dict(retained.REQUIRED)),
                'retained-validator-global-mutation')
        require(tail_digest == hashlib.sha256(json.dumps(raw['apiTrace'][FIRST:],sort_keys=True).encode()).hexdigest() and
                raw['apiTraceTruncated'] is False and truncated['apiTraceTruncated'] is True, 'in-memory-source-evidence-mutated')
        require(bind_sources(receipt,prefix)[0] == sources, 'source-closure-changed')
        require(all(sha(ROOT/name) == value for name,value in sources.items()), 'sources-changed-during-audit')
        require(all(sha(ROOT/name) == value for name,value in evidence.items()), 'evidence-changed-during-audit')
        report.update(status=STATUS,captureReceiptSHA256=evidence[str((CAPTURE/'receipt.json').relative_to(ROOT))],
            priorReceiptSHA256=receipt['previousStartupReceiptSHA256'],preparationReceiptSHA256=receipt['preparedReceiptSHA256'],
            manifestSHA256=receipt['manifestSHA256'],records=len(raw['apiTrace'])-FIRST,functionCounts=counts,
            fullTraceRecords=len(raw['apiTrace']),fullNewTailAudited=True,fullTraceTruncated=False,
            all32506PriorAPIRecordsComparedByCompletedReplay=True,observedTailCanonicalSHA256=tail_digest,
            v1ReceiptRemainsIncomplete=True,v1TraceTruncated=True,v1MissingTailReconstructed=False,
            v1UncapturedRecordValues=None,v1UncapturedRecordCount=None,
            v2RecordsBeyondV1Retention=len(raw['apiTrace'])-len(truncated['apiTrace']),
            laterV2RecordsAreNewRunEvidenceNotReconstructedV1=True,
            boundary=dict(status=raw['status'],resumeAddress=raw['resumeAddress'],nativeInstructions=raw['nativeInstructions'],apiCalls=raw['apiCalls']),
            sourceSHA256=sources,retainedContractSourceBindings=bindings,evidenceSHA256=evidence)
    except BaseException as error:
        report['failure'] = type(error).__name__+': '+str(error)
        report['evidenceSHA256'] = evidence
        raise
    finally:
        output.write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({k:report[k] for k in ('status','records','functionCounts')}))


if __name__ == '__main__':
    main()
