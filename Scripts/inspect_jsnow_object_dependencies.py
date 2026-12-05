#!/usr/bin/env python3
"""Inspect matched original callee bytes and data without executing or preparing them."""
import argparse
import json
import math
from pathlib import Path
import struct
import subprocess
from jsnow_object_dependencies import ROOT, BASE, PLAN, sha, read, load_plan, validate_capture
import check_jsnow_constructor_batch_model as core

DECODER = ROOT / 'Reports/local/jsnow-m6-20261105/gta-startup-v13-page-tail/decode-pe'


def decode_one(data):
    """A page can end mid-instruction; decode one exact instruction at a time."""
    for count in range(1, min(len(data), 15) + 1):
        result = subprocess.run([str(DECODER), data[:count].hex()], capture_output=True, text=True, timeout=5)
        if result.returncode:
            continue
        try:
            operations = json.loads(result.stdout)['operations']
        except (json.JSONDecodeError, KeyError):
            continue
        if len(operations) == 1 and operations[0]['length'] == count:
            return operations[0]
    return None


def inspect_function(start, windows, maximum=256):
    """Bounded static control-flow inspection; calls are explicit handoff edges."""
    def lookup(at):
        for lo, data in windows:
            if lo <= at < lo + len(data):
                return data[at-lo:]
        return b''
    queue, seen, instructions, edges, stops, references, decoder_flags = [start], set(), [], [], [], [], []
    while queue and len(seen) < maximum:
        at = queue.pop(0)
        if at in seen:
            continue
        seen.add(at); data = lookup(at)
        op = decode_one(data)
        if op is None:
            stops.append(dict(rva=at, reason='uncaptured-or-undecoded', availablePrefix=data[:15].hex()))
            continue
        length = op['length']; end = at + length; opcode = op['opcode']
        instructions.append(dict(rva=at, hex=data[:length].hex(), operation=op))
        if not op.get('allowed', False):
            # The decoder's old whitelist is not the native emitter contract.
            # For example, existing native MOVSS emission accepts valid F3 moves.
            decoder_flags.append(dict(rva=at,hex=data[:length].hex(),nativeSupportNotEstablishedByThisFlag=True))
        if op.get('ripRelative'):
            references.append(dict(sourceRVA=at, targetRVA=end+op['displacement'], decoderReportedWidth=op['width'],
                                   opcode=op['opcode'],repeat=op['repeat']))
        if opcode in (0xe8, 0xe9, 0xeb) or 0x70 <= opcode <= 0x7f or 0x180 <= opcode <= 0x18f:
            target = end + op['displacement']
            kind = 'call-handoff-not-executed' if opcode == 0xe8 else 'jump' if opcode in (0xe9, 0xeb) else 'conditional'
            edges.append(dict(sourceRVA=at, targetRVA=target, kind=kind, captured=bool(lookup(target))))
            if opcode != 0xe8:
                queue.append(target)
            if opcode not in (0xe9, 0xeb):
                queue.append(end)
        elif opcode in (0xc2, 0xc3):
            stops.append(dict(rva=at, reason='return'))
        elif opcode == 0xff and op['reg'] in (2, 4):
            edges.append(dict(sourceRVA=at, kind='indirect-call' if op['reg'] == 2 else 'indirect-jump',
                              operation=op, targetNotEstablished=True))
            if op['reg'] == 2:
                queue.append(end)
        elif opcode in (0xcc,0xcd,0xf4,0x10b):
            stops.append(dict(rva=at, reason='trap-or-halt-instruction', hex=data[:length].hex()))
        else:
            queue.append(end)
    return dict(startRVA=start, instructions=sorted(instructions, key=lambda x:x['rva']),
                controlEdges=edges, dataReferences=references, terminalBoundaries=stops,
                decoderWhitelistFlags=decoder_flags,
                inspectionLimitReached=bool(queue), executed=False, admittedToPreparation=False)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--capture', type=Path, required=True); p.add_argument('--output', type=Path, required=True)
    p.add_argument('--validation',type=Path)
    args = p.parse_args(); folder=args.capture.resolve(); out=args.output.resolve()
    folder.relative_to(BASE); out.relative_to(BASE); assert not out.exists()
    receipt=read(folder/'receipt.json'); core.verify_files(folder,receipt)
    validation_sha=None
    if args.validation:
        validation_path=args.validation.resolve();validation_path.relative_to(BASE)
        validation=read(validation_path);core.verify_files(BASE,validation)
        assert validation['status']=='ORIGINAL_GTA_PAIRED_OBJECT_DEPENDENCIES_VALIDATED_NOT_GAMEPLAY'
        assert validation['captureReceiptSHA256']==sha(folder/'receipt.json')
        assert validation['comparison']['all27027PriorAPIRecordsCompared']
        validation_sha=sha(validation_path)
    else:
        assert receipt['status']=='ORIGINAL_GTA_PAIRED_OBJECT_DEPENDENCIES_CAPTURED_NOT_GAMEPLAY'
        assert receipt['comparison']['all27027PriorAPIRecordsCompared']
    raw=receipt['result']; assert raw==read(folder/'reentry.stdout')
    plan=load_plan(); captures=raw['objectResetDependenciesAtStop']
    assert all(validate_capture(captures,plan,sha(PLAN)))
    windows=[(r['rva'],bytes.fromhex(item['first']['hex']))
             for r,item in zip(plan['requests'],captures['ranges'],strict=True)]
    functions=[inspect_function(at,windows) for at in (0x1d45ac,0x13047d0)]
    values={hex(at):data for at,data in windows}
    scalars=[]
    for at in (0x19c4e98,0x19c4e78):
        value=struct.unpack('<f',values[hex(at)])[0]
        scalars.append(dict(rva=at,hex=values[hex(at)].hex(),
                            float32=value if math.isfinite(value) else str(value)))
    table=values['0x2c528b0']
    report=dict(status='MATCHED_ORIGINAL_OBJECT_DEPENDENCIES_INSPECTED_NOT_EXECUTED',
        captureReceiptSHA256=sha(folder/'receipt.json'),validationReceiptSHA256=validation_sha,
        planSHA256=sha(PLAN),decoderSHA256=sha(DECODER),
        sourceSHA256={'Scripts/inspect_jsnow_object_dependencies.py':sha(__file__),
                      'Scripts/jsnow_object_dependencies.py':sha(ROOT/'Scripts/jsnow_object_dependencies.py')},
        originalExecutionBoundary=raw['resumeAddress'],nativeBudgetDelta=0,apiDispatchDelta=0,
        bothScalarInputs=scalars,template40BytesHex=table.hex(),
        templateFive64BitValues=[hex(x) for x in struct.unpack('<5Q',table)],
        pairedCodePagesSHA256={hex(at):__import__('hashlib').sha256(data).hexdigest() for at,data in windows[:2]},
        candidateFunctions=functions,codeOrDataAdmittedToPreparation=False,
        actualCalleesExecuted=False,wholeWindowsOracle=False,gameFrameProduced=False,
        phoneUsed=False,fps120Qualified=False,phone10PercentQualified=False,fiveHourHeatQualified=False)
    out.write_text(json.dumps(report,indent=2,allow_nan=False)+'\n')
    print(json.dumps(dict(status=report['status'],scalars=scalars,
        functionInstructionCounts=[len(f['instructions']) for f in functions],
        functionTerminalBoundaries=[f['terminalBoundaries'] for f in functions])))


if __name__=='__main__': main()
