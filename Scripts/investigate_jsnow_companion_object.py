#!/usr/bin/env python3
"""Inspect the captured companion object constructor without executing or admitting it."""
import argparse
import json
from pathlib import Path
import subprocess
import check_jsnow_constructor_batch_model as core

ROOT, BASE, read, sha = core.ROOT, core.BASE, core.read, core.sha
START, LENGTH = 0x333f10, 153


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    out = parser.parse_args().output.resolve(); out.relative_to(BASE)
    assert not out.exists()
    folder = BASE/'gta-byte-flags-startup-v1'
    receipt = read(folder/'receipt.json'); core.verify_files(folder, receipt)
    result = receipt['result']; assert result == read(folder/'reentry.stdout')
    assert result['status'] == 10 and result['resumeAddress'] == '0x140333e70'
    assert result['postStopCodeBandCPUResultAndSnapshotUnchanged']
    page = next(p for p in result['postStopCodeBand']['pages']
                if int(p['first']['address'], 16) <= START+0x140000000
                and START+0x140000000+LENGTH <= int(p['first']['address'], 16)+4096)
    assert page['requestAdmitted'] and page['first'] == page['second'] and page['first']['readable']
    offset = START+0x140000000-int(page['first']['address'], 16)
    data = bytes.fromhex(page['first']['hex'])[offset:offset+LENGTH]
    decoder = ROOT/'Reports/local/jsnow-m6-20261105/gta-startup-v13-page-tail/decode-pe'
    decoded = subprocess.run([str(decoder), data.hex()], capture_output=True, text=True, check=True, timeout=5)
    operations = json.loads(decoded.stdout)['operations']; at = START; instructions = []; edges = []
    for operation in operations:
        n = operation['length']; raw = data[at-START:at-START+n]
        instructions.append(dict(rva=at, hex=raw.hex(), decode=operation))
        if operation['opcode'] == 0xe8:
            edges.append(dict(kind='call-handoff-not-executed', sourceRVA=at,
                              targetRVA=at+n+operation['displacement']))
        at += n
    assert at == START+LENGTH and len(instructions) == 29 and operations[-1]['opcode'] == 0xc3
    assert [e['targetRVA'] for e in edges] == [0x129c674]
    manifest = read(BASE/'gta-captured-startup-code-v1/prepared/manifest.json')
    callees = []
    for start, count in ((0x129c674, 11),):
        at = start; ops = []
        for _ in range(count):
            op = manifest['operations'][str(at)]
            assert op['bytes'] == op['guardExpectedBytes']
            ops.append(dict(rva=at, hex=op['bytes'], operation=op)); at += op['length']
        assert ops[-1]['operation']['control'] == 'return'
        callees.append(dict(rva=start, bytes=at-start, instructions=ops,
                            source='Prior guarded preparation; current live version is not presumed'))
    for caller in (0x33729d, 0x3372bc):
        assert manifest['operations'][str(caller)]['callTarget'] == START
    assert manifest['operations'][str(START)].get('codeWindowRequired')
    report = dict(status='CAPTURED_ORIGINAL_COMPANION_OBJECT_CONSTRUCTOR_INSPECTED_NOT_EXECUTED',
        captureReceiptSHA256=sha(folder/'receipt.json'), decoderSHA256=sha(decoder),
        sourceSHA256={'Scripts/investigate_jsnow_companion_object.py':sha(__file__)},
        originalSHA256=manifest['inputSHA256'], selectedOriginalCode=[dict(rva=START, hex=data.hex())],
        decodedFunction=dict(instructions=instructions, controlEdges=edges), existingGuardedCallees=callees,
        finalRegisters=result['sliceSamples'][-1]['registers'],
        expectedBehavior='Initialize original object fields and its nested record; preserve all other bytes and registers according to x64 semantics.',
        whyStopped='The current parent contains an explicit code-window stop at this captured direct callee; this companion has not been reached in execution.',
        actualReachedAddress=result['resumeAddress'],
        originalCallerReferences=[dict(sourceRVA=0x33729d, targetRVA=START), dict(sourceRVA=0x3372bc, targetRVA=START)],
        originalCompanionCallExecuted=False,
        actualObjectRangeNotCaptured=True, unknownAccessMustStop=True, originalPatched=False,
        runtimeChanged=False, gameFrameProduced=False, wholeWindowsOracle=False)
    out.parent.mkdir(exist_ok=False)
    out.write_text(json.dumps(report, indent=2)+'\n')
    print(json.dumps(dict(status=report['status'], originalConstructorBytes=len(data), originalConstructorInstructions=len(instructions))))


if __name__ == '__main__': main()
