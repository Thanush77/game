#!/usr/bin/env python3
"""Bind the reached GTA CPU query to actual state and its guarded candidate.

Read-only investigation. Candidate instructions after the 32 captured bytes
are not represented as executed. No CPU feature answers or game state are set.
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'jsnow/Compiler'))
from CompileBlocks import compile_block
from PrepareInstructions import special_instruction


def read(path):
    return json.loads(path.read_bytes())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('capture', 'analysis', 'prepared', 'decoder', 'output'):
        parser.add_argument('--' + name, type=Path, required=True)
    args = parser.parse_args()
    raw, analysis = read(args.capture), read(args.analysis)
    manifest = read(args.prepared / 'prepared/manifest.json')
    recipe = read(args.prepared / 'receipt.json')
    assert analysis['status'] == 'ACTUAL_GTA_REACHED_CONTEXT_PROGRESS_VERIFIED_NOT_GAMEPLAY'
    assert analysis['captureReceiptSHA256'] == sha(args.capture)
    assert analysis['manifestSHA256'] == raw['manifestSHA256'] == sha(args.prepared / 'prepared/manifest.json')
    assert raw['preparedReceiptSHA256'] == sha(args.prepared / 'receipt.json')
    assert recipe['manifestSHA256'] == raw['manifestSHA256']
    assert raw['status'] == 'INCOMPLETE' and raw['stage'] == 'reentry'
    assert raw['failure'] == analysis['rawReplayReportingFailure'] == "AssertionError: (203, {'raxAfter'})"
    assert analysis['rawNativeEvidenceVerified'] and analysis['rawReplayReportingFailurePreserved']
    assert read(args.capture.parent / 'reentry.stdout') == raw['result']
    result = raw['result']
    assert result['status'] == 9 and result['resumeAddress'] == '0x141809c9f'
    assert not result['observationWallLimitReached'] and not result['apiTraceTruncated']
    assert not result['interpreterInstructions'] and not result['missingFunction']
    final = result['sliceSamples'][-1]
    assert final['ip'] == result['resumeAddress'] and len(final['registers']) == 16
    leaf, subleaf = (int(final['registers'][i], 16) & 0xffffffff for i in (0, 1))
    assert (leaf, subleaf) == (1, 0)
    probe = result['finalCodeObservation']['imageProbes'][-1]
    assert probe['readable'] and probe['bytes'] == 32 and probe['address'] == final['ip']
    observed = bytes.fromhex(probe['hex'])
    assert len(observed) == 32 and observed[:2] == b'\x0f\xa2'
    assert observed[13:17] == bytes.fromhex('0fbae114')  # BT ECX,20.
    operation = manifest['operations'][str(0x1809c9f)]
    assert operation['bytes'] == operation['guardExpectedBytes'] == '0fa2'
    assert operation['control'] == 'unsupported' and operation['successors'] == []
    assert special_instruction(operation, int(final['ip'], 16)) is None
    try:
        compile_block(dict(address=int(final['ip'], 16), code='0fa2', operations=[operation]), 'cpuid_audit', 1)
    except ValueError as error:
        assert str(error) == 'Instruction outside native compiler subset'
        emission_error = str(error)
    else:
        raise AssertionError('The reached CPUID now has a lowering; reinvestigate this boundary')
    windows = read(args.prepared / 'execution-windows.json')
    metadata = [dict(rva=w['rva'], bytes=len(bytes.fromhex(w['hex'])),
        sha256=hashlib.sha256(bytes.fromhex(w['hex'])).hexdigest(),
        provenanceSHA256=w['provenanceSHA256']) for w in windows]
    assert metadata == manifest['executionCodeWindows']
    window = next(w for w in windows if w['rva'] <= 0x1809c9f < w['rva'] + len(bytes.fromhex(w['hex'])))
    candidate = bytes.fromhex(window['hex'])
    offset = 0x1809c9f - window['rva']
    assert candidate[offset:offset + 32] == observed
    assert sha(args.decoder) == manifest['decoderSHA256']
    # Decode only a bounded candidate prefix. It is not guest execution.
    first, end = 0x1809c7c, 0x1809d33
    process = subprocess.Popen([str(args.decoder), '--stream'], stdin=subprocess.PIPE,
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, bufsize=1)
    decoded = []
    try:
        position = first
        while position < end:
            offset = position - window['rva']
            data = candidate[offset:offset + 15]
            assert len(data) == 15
            process.stdin.write(data.hex() + '\n')
            process.stdin.flush()
            item = json.loads(process.stdout.readline())['operations'][0]
            length = item['length']
            assert 1 <= length <= 15
            decoded.append(dict(address=hex(0x140000000 + position), bytes=data[:length].hex(), decoded=item))
            position += length
        process.stdin.close()
        assert process.wait(timeout=5) == 0
        assert not process.stderr.read()
    finally:
        if process.poll() is None:
            process.kill()
            process.wait()
        process.stdout.close()
        process.stderr.close()
    calls = [v['address'] for v in decoded if v['bytes'] == '0fa2']
    assert calls == ['0x141809c9f', '0x141809ceb', '0x141809d0c', '0x141809d2e']
    assert len(result['apiTrace']) == 215 and result['apiCalls'] == 218
    records = result['apiTrace'][212:]
    assert [r['function'] for r in records] == ['HeapAlloc', 'EncodePointer', 'HeapAlloc']
    assert all(r['handled'] == 1 for r in records)
    names = ['Scripts/inspect_jsnow_cpuid_boundary.py', 'jsnow/Compiler/PreparePE.py',
             'jsnow/Compiler/CompileBlocks.py', 'jsnow/Compiler/PrepareInstructions.py',
             'jsnow/Compiler/PrepareFloatingInstructions.py', 'jsnow/Compiler/PrepareVectorInstructions.py',
             'jsnow/Windows/PreparedPE.c', 'jsnow/Windows/PreparedPE.h', 'jsnow/Windows/PreparedWin32.c']
    for name in names[1:]:
        assert sha(ROOT / name) == raw['sourceSHA256'][name]
    report = dict(status='ACTUAL_GTA_CPUID_LEAF1_BOUNDARY_IDENTIFIED_PROFILE_AND_LOWERING_REQUIRED_NOT_GAMEPLAY',
        captureReceiptSHA256=sha(args.capture), analysisSHA256=sha(args.analysis),
        manifestSHA256=raw['manifestSHA256'], windowsSHA256=sha(args.prepared / 'execution-windows.json'),
        decoderSHA256=sha(args.decoder), sourceSHA256={name: sha(ROOT / name) for name in names},
        actualAddress=final['ip'], actualInstruction='0fa2', leaf=leaf, subleaf=subleaf,
        actualCapturedBytes=32, actualObservedCodeHex=observed.hex(), finalRepresentativeState=final,
        previousPrefixVerifiedRecords=analysis['prefixComparison']['backendPrefixRecordsCompared'],
        additionalNativeBudgetUnits=analysis['nativeBudgetDelta'], additionalApiDispatches=analysis['apiDispatchDelta'],
        newHandledApiRecords=records, nativeEmitterError=emission_error,
        candidateInstructions=decoded, candidateLaterQueriesExecuted=False,
        candidateLaterQueries=[dict(address=calls[1], leaf=7, subleaf=0),
                               dict(address=calls[2], leaf=0, subleaf=0),
                               dict(address=calls[3], leaf=1, subleaf=0, conditionalIntelVendorPath=True)],
        rawReportingFailureRetained=raw['failure'], runtimeChanged=False, cpuFeatureResponseChosen=False,
        originalGamePatched=False, guestStateChanged=False, newOriginalEntryReplay=False,
        windowsBehaviorOracle=False, startupComplete=False, gameFrameProduced=False,
        phoneUsed=False, fps120Qualified=False, phone10PercentQualified=False, fiveHourHeatQualified=False)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open('x') as stream:
        stream.write(json.dumps(report, indent=2) + '\n')
    print(json.dumps({key: report[key] for key in ('status', 'actualAddress', 'leaf', 'subleaf', 'additionalNativeBudgetUnits')}))


if __name__ == '__main__':
    main()
