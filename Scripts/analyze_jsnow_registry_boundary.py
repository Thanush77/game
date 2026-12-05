#!/usr/bin/env python3
"""Bind the reached registry import, exact W key and stack argument to evidence."""
import argparse
import json
from pathlib import Path
import sys

sys.dont_write_bytecode = True
import check_jsnow_constructor_batch_model as core
from jsnow_post_stop_requests import _paired_spans, _captured


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--capture', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    folder, output = args.capture.resolve(), args.output.resolve()
    for p in (folder, output):
        p.relative_to(core.BASE)
    assert not output.exists()
    receipt = core.read(folder/'receipt.json')
    assert receipt['stage'] == 'complete' and 'OBSERVED_NOT_GAMEPLAY' in receipt['status']
    core.verify_files(folder, receipt)
    raw = core.read(folder/'reentry.stdout')
    assert receipt['result'] == raw and raw['resumeAddress'] == '0x14184cbfe'
    manifest_path = Path(receipt['preparationDirectory'])/'prepared/manifest.json'
    assert core.sha(manifest_path) == receipt['manifestSHA256']
    manifest = core.read(manifest_path)
    token = int(raw['stopTarget'], 16)
    imports = [dict(rva=key, **entry) for key, entry in manifest['imports'].items()
               if 0x7fff00000000+entry['function'] == token]
    assert len(imports) == 1
    imported = imports[0]
    assert (imported['library'], imported['name']) == ('advapi32.dll', 'RegOpenKeyExW')
    snap = raw['sliceSamples'][-1]
    assert snap['ip'] == raw['resumeAddress']
    registers = list(map(lambda x: int(x, 16), snap['registers']))
    assert registers[1] == 0xffffffff80000002
    assert registers[8] == 0 and registers[9] == 0x20019
    responses = [json.loads(line) for line in (folder/'post-stop-responses.jsonl').read_text().splitlines()]
    assert responses[-1]['closed'] and responses[-1]['cpuResultAndSnapshotUnchanged']
    assert not responses[-1]['guestExecutionResumed']
    spans = _paired_spans(dict(postStopCodeBand=raw['postStopCodeBand'], responses=responses))
    encoded = _captured(spans, registers[2], 512)
    end = next(i for i in range(0, len(encoded)-1, 2) if encoded[i:i+2] == b'\0\0')
    encoded = encoded[:end+2]
    name = encoded[:-2].decode('utf-16-le')
    assert name == 'SOFTWARE\\Classes\\CLSID\\{A6519E67-7632-4375-AFDF-CAA889744403}\\ServerBinary'
    stack = snap['stackMemory'];assert stack['readable']
    data = bytes.fromhex(stack['hex']);base = int(stack['address'], 16)
    def word(address):
        offset = address-base
        assert 0 <= offset and offset+8 <= len(data)
        return int.from_bytes(data[offset:offset+8], 'little')
    # CALL's return was pushed before the backend rejection. Arg5 is RSP+40,
    # not RSP+32; the latter would read the caller's home space incorrectly.
    assert word(registers[4]) == 0x14184cc04
    output_address = word(registers[4]+40)
    assert output_address == 0x7000feb0 and word(output_address) == 0
    report = dict(status='ACTUAL_REGISTRY_IMPORT_ARGUMENTS_AND_W_KEY_CAPTURED_NOT_GAMEPLAY',
                  sourceSHA256={str(Path(__file__).relative_to(core.ROOT)): core.sha(Path(__file__))},
                  captureReceiptSHA256=core.sha(folder/'receipt.json'),
                  rawResultSHA256=core.sha(folder/'reentry.stdout'),
                  pairedReadsSHA256=core.sha(folder/'post-stop-responses.jsonl'),
                  manifestSHA256=receipt['manifestSHA256'], imported=imported,
                  snapshot=snap, requestedKey=name, exactKeyUTF16LE=encoded.hex(),
                  args=dict(hKey=hex(registers[1]), lpSubKey=hex(registers[2]), ulOptions=0,
                            samDesired=0x20019, phkResult=hex(output_address), initialResult=0),
                  apiReturned=False, apiSuccessInvented=False,
                  registryProfile='Unconfigured; explicitly sealed owner snapshot required',
                  likelyPurpose='Peripheral-lighting SDK discovery; inference from matching independent integration documentation',
                  references=[
                      'https://learn.microsoft.com/en-us/windows/win32/api/winreg/nf-winreg-regopenkeyexw',
                      'https://learn.microsoft.com/en-us/windows/win32/sysinfo/registry-key-security-and-access-rights',
                      'https://github.com/VRocker/LogiLed2Corsair',
                      'https://github.com/wine-mirror/wine/blob/master/dlls/kernelbase/registry.c',
                      'https://github.com/wine-mirror/wine/blob/master/dlls/advapi32/tests/registry.c'],
                  priorAPIRecordsCompared=receipt['comparison']['priorAPIRecordsCompared'],
                  nativeBudgetDelta=receipt['nativeBudgetDelta'],apiDispatchDelta=receipt['apiDispatchDelta'],
                  sharedSnapshotComparison=receipt['sharedSnapshotComparison'],
                  rankedBlockers=[
                      dict(rank=1, requirement='RegOpenKeyExW', minimum='Opt-in sealed read-only snapshot; checked UTF16 input and PHKEY; direct LSTATUS, no LastError replacement; absent key returns 2 and NULL'),
                      dict(rank=2, requirement='Original continuation after the registry response', minimum='Observe original branches; do not invent Query/LoadLibrary results or skip a helper'),
                      dict(rank=3, requirement='Actual files and renderer', minimum='Bind actual Telegram archive reads and original graphics resources/draws before first-scene publication')],
                  originalGamePatched=False, startupComplete=False, graphicsInitialized=False,
                  gameFrameProduced=False,phoneUsed=False)
    output.write_text(json.dumps(report, indent=2)+'\n')
    print(json.dumps(dict(status=report['status'],requestedKey=name,args=report['args'])))


if __name__ == '__main__':
    main()
