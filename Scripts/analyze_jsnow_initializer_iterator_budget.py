#!/usr/bin/env python3
"""Seal actual supported-iterator state and a bounded diagnostic-only allowance proposal.

Reads existing original-code/capture evidence. No native execution, compilation,
runtime edits, guest writes, restored checkpoints or changed execution limits.
"""
import copy
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import struct

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'Reports/local/jsnow-gta-intake-20261109'
CURRENT = BASE / 'gta-initializer-startup-v1'
PRIOR = BASE / 'gta-initializer-decision-startup-v1'
PREPARED = BASE / 'gta-initializer-code-v1'
OUT = BASE / 'initializer-iterator-budget-v1'
IMAGE = 0x140000000


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def require(condition, message):
    if not condition:
        raise ValueError(message)


def prove(evidence, constants):
    result, final = evidence['result'], evidence['final']
    reg = [int(value, 16) for value in final['registers']]
    require(result['status'] == 5 and result['resumeAddress'] == '0x1400fc480'
            and not result['exited'] and not result['apiTraceTruncated'], 'supported-budget-stop')
    require(result['nativeInstructions'] - result['targetInstructions'] == 2000000
            and result['followupInstructionLimit'] == 2000000
            and not result['observationWallLimitReached'], 'exact-post-anchor-budget')
    require(evidence['bounds'] == dict(instructionCeiling=18000000000,
            nativeWallSeconds=1485, processDeadlineSeconds=1500, targetFollowupInstructions=2000000),
            'unchanged-global-bounds')
    require(reg[1] == reg[7] and reg[2] == reg[5] == constants['stride']
            and reg[6] == reg[9] == constants['callback'] and reg[8] == constants['innerCount'],
            'current-iterator-registers')
    stack = bytes.fromhex(final['stackMemory']['hex'])
    first = int(final['stackMemory']['address'], 16)
    rsp = reg[4]
    require(final['stackMemory']['readable'], 'readable-actual-stack')
    def word(offset):
        start = rsp + offset - first
        require(0 <= start <= len(stack) - 8, 'stack-range')
        return struct.unpack_from('<Q', stack, start)[0]
    require(word(0) == 0x14000179f and word(48) == 0x141957020
            and word(96) == 0x141804ff4 and word(104) == 0x1419b47c0,
            'three-real-returns-and-active-table-slot')
    array_base, outer_counter = word(56), word(40)
    delta = array_base - constants['outerBase']
    require(delta >= 0 and delta % constants['outerStride'] == 0, 'outer-array-base')
    outer_done = delta // constants['outerStride']
    require(outer_done < constants['outerCount']
            and outer_counter == constants['outerCount'] - outer_done - 1, 'outer-counter')
    inner_delta = reg[1] - array_base
    require(inner_delta >= 0 and inner_delta % constants['stride'] == 0, 'inner-element-address')
    inner_done = inner_delta // constants['stride']
    require(inner_done < constants['innerCount']
            and reg[3] == constants['innerCount'] - inner_done - 1, 'inner-counter')
    require(reg[0] == reg[1] - constants['stride'], 'previous-callback-return')
    # DEC EBX follows the previous successful callback and nonoverflowing pointer
    # ADD. At this captured element, 130 ->129 defines PF=1; CF remains zero.
    require(final['flags'] == 0x206, 'actual-iterator-flags')
    remaining_current = constants['innerCount'] - inner_done
    later_outer = constants['outerCount'] - outer_done - 1
    remaining_callbacks = remaining_current + later_outer * constants['innerCount']
    current_iterator = 8 + (remaining_current - 1) * 10 + 6
    full_iterator = 12 + constants['innerCount'] * 10 + 6
    full_outer = 5 + full_iterator + 4
    remaining_loop = current_iterator + 4 + later_outer * full_outer
    return dict(completedOuterIterations=outer_done, currentInnerElementIndex=inner_done,
        currentOuterArrayBase=hex(array_base), actualOuterCounter=outer_counter,
        actualInnerCounter=reg[3], remainingCurrentCallbacks=remaining_current,
        remainingLaterOuterIterations=later_outer, remainingCallbacks=remaining_callbacks,
        callbackInstructions=5, instructionsPerCallbackAndIteratorCycle=10,
        fullIteratorInstructions=full_iterator, fullOuterIterationInstructions=full_outer,
        remainingCurrentIteratorInstructions=current_iterator,
        remainingInstructionsThroughFinalOuterBranch=remaining_loop,
        remainingInstructionsThroughRegistrationHandoff=remaining_loop + 6,
        activeTableSlot=hex(word(104)), stalePreviousSlotBelowRSP=hex(word(-8)),
        allCountsConditionalOnUnchangedOriginalCodeAndSuccessfulCheckedAccess=True)


def validate_api_tail(tail, previous_tail, callback_targets):
    registration = ['EnterCriticalSection', 'DecodePointer', 'DecodePointer', 'HeapSize',
                    'EncodePointer', 'EncodePointer', 'LeaveCriticalSection']
    sequence = registration + ['timeGetTime'] * 2 + registration + ['QueryPerformanceCounter']
    sequence += registration + ['QueryPerformanceCounter'] + ['timeGetTime'] * 2 + registration
    sequence += registration * 5
    require(len(tail) == 69 and [item['function'] for item in tail] == sequence,
            'actual-69-call-sequence')
    base, end, capacity = 0x72005160, 0x72006580, 0x2000
    encoded_base = next(item['arguments'][0] for item in reversed(previous_tail)
                        if item['function'] == 'DecodePointer' and item['raxAfter'] == hex(base))
    encoded_end = next(item['raxAfter'] for item in reversed(previous_tail)
                       if item['function'] == 'EncodePointer' and item['arguments'][0] == hex(end))
    cursor, registered = 0, []
    for callback in callback_targets:
        while cursor < len(tail) and tail[cursor]['function'] != 'EnterCriticalSection':
            record = tail[cursor]
            require(record['handled'] == 1, 'handled-clock')
            if record['function'] == 'timeGetTime':
                require(record['library'] == 'winmm.dll' and int(record['raxAfter'], 16) <= 0xffffffff,
                        'multimedia-clock-width')
            else:
                output = record['outputAfter']
                require(record['function'] == 'QueryPerformanceCounter' and record['raxAfter'] == '0x1'
                        and output['readable'] and output['bytes'] == 8
                        and output['address'] == record['arguments'][0], 'actual-counter-output')
            cursor += 1
        group = tail[cursor:cursor + 7]
        require([item['function'] for item in group] == registration
                and all(item['handled'] == 1 for item in group), 'registration-seven-calls')
        args = [item['arguments'] for item in group]
        require(args[0][0] == args[6][0] == '0x142f76700', 'registration-lock')
        require(args[1][0] == encoded_base and group[1]['raxAfter'] == hex(base)
                and args[2][0] == encoded_end and group[2]['raxAfter'] == hex(end), 'pointer-chain')
        require(args[3][:3] == ['0x600000000010', '0x0', hex(base)]
                and group[3]['raxAfter'] == hex(capacity) and end + 8 - base <= capacity,
                'actual-registration-capacity')
        require(args[4][0] == hex(callback) and args[5][0] == hex(end + 8), 'callback-and-end-arguments')
        require(all(item['lastErrorBefore'] == item['lastErrorAfter'] for item in group),
                'registration-last-error-preserved')
        encoded_end = group[5]['raxAfter']; end += 8; cursor += 7
        registered.append(hex(callback))
    require(cursor == len(tail), 'tail-fully-consumed')
    return dict(successfulCalls=69, registrations=9, enterLeavePairs=9,
        pointerEncodes=18, pointerDecodes=18, heapSizeQueries=9,
        multimediaTicks=4, performanceCounterQueries=2, performanceFrequencyQueries=0,
        actualCallbacks=registered, base=hex(base), finalEnd=hex(end), capacity=capacity,
        pointerArrayContentsNotDirectlyCaptured=True)


def main():
    raw, prior = read(CURRENT/'reentry.stdout'), read(PRIOR/'reentry.stdout')
    receipt = read(CURRENT/'receipt.json')
    require(raw == receipt['result'], 'bound-actual-result')
    manifest_path = PREPARED/'prepared/manifest.json'; manifest = read(manifest_path)
    require(sha(manifest_path) == receipt['manifestSHA256'], 'bound-prepared-manifest')
    ops = {int(at): op for at, op in manifest['operations'].items()}
    expected = {0x1956ffa:'bfff010000', 0x195700d:'ba0c000000', 0x1957012:'41b896000000',
        0x1957027:'4881c310070000', 0x179d:'ffd6', 0xfc480:'832100',
        0xfc483:'83610800', 0xfc487:'488bc1', 0xfc48a:'c7410496000000', 0xfc491:'c3',
        0x46255a:'48832300', 0x46255e:'488363f800', 0x462563:'488b0b',
        0x462566:'4885c9', 0x462569:'740c', 0x46256e:'e899c0bbff'}
    for at, data in expected.items():
        require(ops[at]['bytes'] == ops[at]['guardExpectedBytes'] == data, 'original-code-witness')
    lea = lambda at: IMAGE + at + ops[at]['length'] + ops[at]['displacement']
    constants = dict(outerBase=lea(0x1956fff), outerStride=ops[0x1957027]['immediate'],
        outerCount=ops[0x1956ffa]['immediate'] + 1, innerCount=ops[0x1957012]['immediate'],
        stride=ops[0x195700d]['immediate'], callback=lea(0x1957006))
    require(constants == dict(outerBase=0x1420bd104, outerStride=0x710,
        outerCount=512, innerCount=150, stride=12, callback=0x1400fc480), 'derived-loop-constants')
    evidence = dict(result={key:raw[key] for key in ('status','resumeAddress','nativeInstructions',
        'targetInstructions','followupInstructionLimit','observationWallLimitReached','exited','apiTraceTruncated')},
        final=raw['sliceSamples'][-1], bounds={key:receipt[key] for key in
            ('instructionCeiling','nativeWallSeconds','processDeadlineSeconds','targetFollowupInstructions')})
    state = prove(evidence, constants)
    require(state['remainingCallbacks'] == 40780
            and state['remainingInstructionsThroughFinalOuterBranch'] == 415125, 'remaining-work-arithmetic')
    callbacks = [0x14199c864,0x14199c934,0x14199c94c,0x14199c96c,0x14199c980,
                 0x14199c984,0x14199c9a4,0x14199c978,0x14199c97c]
    tail = raw['apiTrace'][len(prior['apiTrace']):]
    api = validate_api_tail(tail, raw['apiTrace'][:len(prior['apiTrace'])], callbacks)
    rejections = []
    mutations = [('wrong-ip',lambda e:e['result'].update(resumeAddress='0x14001e60c')),
        ('wrong-budget-total',lambda e:e['result'].update(nativeInstructions=e['result']['nativeInstructions']-1)),
        ('wrong-budget-anchor',lambda e:e['result'].update(targetInstructions=e['result']['targetInstructions']+1)),
        ('wrong-global-limit',lambda e:e['bounds'].update(instructionCeiling=18000000001)),
        ('wrong-wall-limit',lambda e:e['bounds'].update(nativeWallSeconds=1486)),
        ('wrong-current-address',lambda e:e['final']['registers'].__setitem__(1,'0x142127100')),
        ('wrong-inner-counter',lambda e:e['final']['registers'].__setitem__(3,'0x80')),
        ('wrong-stride',lambda e:e['final']['registers'].__setitem__(5,'0x10')),
        ('wrong-callback',lambda e:e['final']['registers'].__setitem__(6,'0x1400fc483')),
        ('wrong-previous-return',lambda e:e['final']['registers'].__setitem__(0,'0x1421270f4')),
        ('wrong-flags',lambda e:e['final'].update(flags=0x202))]
    for offset in (0,40,48,56,96,104):
        def mutate(e, offset=offset):
            final=e['final']; memory=final['stackMemory']; data=bytearray.fromhex(memory['hex'])
            index=int(final['registers'][4],16)+offset-int(memory['address'],16)
            data[index]^=1; memory['hex']=data.hex()
        mutations.append(('wrong-stack-offset-'+str(offset),mutate))
    for label, change in mutations:
        altered=copy.deepcopy(evidence);change(altered)
        try: prove(altered,constants)
        except ValueError as error: rejections.append(dict(rejected=label,reason=str(error)))
        else: raise AssertionError('Corrupted state admitted: '+label)
    for label, change in [('wrong-callback-api',lambda t:t[4]['arguments'].__setitem__(0,'0x14199c865')),
        ('wrong-heap-size',lambda t:t[3].update(raxAfter='0x1000')),
        ('missing-api-record',lambda t:t.pop()),
        ('wrong-pointer-chain',lambda t:t[2]['arguments'].__setitem__(0,'0x0'))]:
        altered=copy.deepcopy(tail);change(altered)
        try: validate_api_tail(altered,raw['apiTrace'][:len(prior['apiTrace'])],callbacks)
        except ValueError as error: rejections.append(dict(rejected=label,reason=str(error)))
        else: raise AssertionError('Corrupted API tail admitted: '+label)
    paths=[CURRENT/'receipt.json',CURRENT/'reentry.stdout',PRIOR/'receipt.json',PRIOR/'reentry.stdout',
           PREPARED/'receipt.json',manifest_path,BASE/'initializer-next64-coverage-v1/plan.json']
    report=dict(status='ACTUAL_SUPPORTED_NESTED_ITERATOR_STATE_AND_REMAINING_FIXED_WORK_EXPLAIN_DIAGNOSTIC_BUDGET_NOT_GAMEPLAY',
        createdUTC=datetime.now(timezone.utc).isoformat(), sourceSHA256={str(Path(__file__).relative_to(ROOT)):sha(Path(__file__))},
        evidenceSHA256={str(p.relative_to(ROOT)):sha(p) for p in paths}, originalCodeWitnesses=expected,
        derivedConstants=constants, actualStateProof=state, actualNewAPITail=api,
        newAPIRecords=tail, corruptedEvidenceRejected=rejections,
        accounting=dict(currentCallbackAndLoopTail=8, remainingOtherCurrentCallbacks=129,
            iteratorEpilogue=6, currentOuterSuffix=4, laterOuterIterations=271,
            fullLaterOuterInstructionCount=1527, finalRegistrationHandoffInstructions=6,
            formula='8 +129*10 +6 +4 +271*1527 =415125; +6 reaches existing registration handoff'),
        staticFrontierRefinement=dict(previousPlanImmutable=True,
            address='0x14001e60c', actuallyReached=False,
            originalSequence=['AND QWORD[RBX],0','AND QWORD[RBX-8],0','MOV RCX,[RBX]','TEST RCX,RCX','JZ 0x140462577'],
            conclusion='The call at14046256e is skipped after those successful original stores/reads; it is not the next actual blocker.'),
        proposal=dict(applied=False, previousPostAnchorUnits=2000000, proposedPostAnchorUnits=4000000,
            additionalDiagnosticUnits=2000000, knownRemainingLoopAndHandoffUnits=415131,
            remainingAdditionalObservationAfterKnownHandoff=1584869,
            instructionCeiling=18000000000,nativeWallSeconds=1485,processDeadlineSeconds=1500,
            runtimeOrInstructionSemanticsChange=False, skipGuestInstructions=False, checkpointRestore=False,
            reason='The actual2M post-anchor allowance ends at a supported callback in a fixed original512-by150 construction loop. Independent stack/register/counter witnesses identify40780 remaining callbacks. Extra allowance covers415131 known units through its registration handoff, then a bounded observation window; later behavior stays unknown.',
            wallTimeGuarantee=False, theoreticalLaterInitializationCompletionGuarantee=False),
        currentOriginalRunSeconds=receipt.get('reentryElapsedSeconds'),
        runtimeChanged=False, preparedCodeChanged=False, originalAssetsChanged=False,
        guestExecutionPerformedByThisAnalysis=False, phoneUsed=False, gameFrameProduced=False,
        gameplayQualified=False,fps120Qualified=False,phone10PercentQualified=False,fiveHourHeatQualified=False)
    OUT.mkdir(exist_ok=False)
    (OUT/'analysis.json').write_text(json.dumps(report,indent=2)+'\n')
    (OUT/Path(__file__).name).write_bytes(Path(__file__).read_bytes())
    print(json.dumps(dict(path=str(OUT/'analysis.json'),remainingCallbacks=40780,
        remainingLoopUnits=415125,remainingThroughRegistrationHandoff=415131,
        independentlyAuditedNewAPIRecords=69,rejectedEvidenceCases=len(rejections))))


if __name__ == '__main__':
    main()
