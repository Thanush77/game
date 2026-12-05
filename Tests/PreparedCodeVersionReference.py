#!/usr/bin/env python3
"""Independently check the bounded actually executed rewritten GTA prologue.

This is an isolated CPU check, not another full game run. Vector inputs were not
captured, so vector-dependent stack data is explicitly excluded from comparison.
"""
import argparse
import hashlib
import json
from pathlib import Path
import unicorn as uc
from unicorn import x86_const as x

ROOT = Path(__file__).resolve().parents[1]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--native', type=Path, required=True)
    p.add_argument('--prepared', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    args = p.parse_args()
    native = json.loads(args.native.read_text())
    prepared = args.prepared.resolve()
    manifest = json.loads((prepared / 'manifest.json').read_text())
    if native.get('failure') or native['status'] != 'ACTUAL_ORIGINAL_NATIVE_CODE_VERSION_EXECUTED_TO_EXPLICIT_BOUNDARY_NOT_GAMEPLAY':
        raise ValueError('Actual native execution of guarded code version required')
    if sha(prepared / 'manifest.json') != native['manifestSHA256'] or manifest['preparedInstructionGuardVersion'] != 2:
        raise ValueError('Different exact code-version preparation')
    for name, digest in manifest['translationUnits'].items():
        if sha(prepared / name) != digest:
            raise ValueError('Prepared translation changed')
    result = native['result']
    entries = [s for s in result['sliceSamples'] if s['ip'] == '0x14382abbb' and s['instructions'] == result['targetInstructions']]
    if len(entries) != 1:
        raise ValueError('Actual before-instruction entry snapshot required')
    entry, final = entries[0], result['sliceSamples'][-1]
    first, last = int(entry['ip'], 16), int(final['ip'], 16)
    operations = {0x140000000 + int(a): op for a, op in manifest['operations'].items()}
    if not first < last <= first + 64:
        raise ValueError('Outside bounded prologue profile')
    engine = uc.Uc(uc.UC_ARCH_X86, uc.UC_MODE_64)
    engine.mem_map(first & ~4095, 4096, uc.UC_PROT_READ | uc.UC_PROT_EXEC)
    address = first
    while address < last:
        op = operations[address]
        if 'guardExpectedBytes' not in op or op.get('control') == 'unsupported':
            raise ValueError('Executed unqualified code-version node')
        engine.mem_write(address, bytes.fromhex(op['guardExpectedBytes']))
        address += op['length']
    if address != last:
        raise ValueError('Native final state not on a prepared instruction boundary')
    engine.mem_map(0x70000000, 65536, uc.UC_PROT_READ | uc.UC_PROT_WRITE)
    window = entry['stackMemory']
    if window['readable']:
        engine.mem_write(int(window['address'], 16), bytes.fromhex(window['hex']))
    regs = [getattr(x, 'UC_X86_REG_' + n) for n in ['RAX', 'RCX', 'RDX', 'RBX', 'RSP', 'RBP', 'RSI', 'RDI'] + ['R' + str(i) for i in range(8, 16)]]
    for reg, value in zip(regs, entry['registers']):
        engine.reg_write(reg, int(value, 16))
    engine.reg_write(x.UC_X86_REG_EFLAGS, entry['flags'])
    count, current, pushes = 0, first, []
    def code(cpu, address, size, context):
        nonlocal count, current
        op = operations.get(address)
        if not op or op.get('control') == 'unsupported' or bytes(cpu.mem_read(address, size)).hex() != op['guardExpectedBytes']:
            raise ValueError('Independent CPU escaped exact prepared bytes')
        current = address
        count += 1
    def write(cpu, access, address, size, value, context):
        if operations[current].get('control') == 'push':
            pushes.append((address, int(value & ((1 << (size * 8)) - 1)).to_bytes(size, 'little')))
    engine.hook_add(uc.UC_HOOK_CODE, code)
    engine.hook_add(uc.UC_HOOK_MEM_WRITE, write)
    engine.emu_start(first, last, timeout=1000000, count=1000)
    actual_regs = [hex(engine.reg_read(reg)) for reg in regs]
    if engine.reg_read(x.UC_X86_REG_RIP) != last or actual_regs != final['registers'] or engine.reg_read(x.UC_X86_REG_EFLAGS) != final['flags']:
        raise ValueError('Independent prologue registers/flags/PC differ')
    if count != result['nativeInstructions'] - result['targetInstructions']:
        raise ValueError('Independent prologue count differs')
    recorded = final['stackMemory']
    data, start = bytes.fromhex(recorded['hex']), int(recorded['address'], 16)
    matched_push_bytes = 0
    for address, value in pushes:
        for i, byte in enumerate(value):
            index = address + i - start
            if recorded['readable'] and 0 <= index < len(data):
                if data[index] != byte:
                    raise ValueError('Recorded PUSH data differs')
                matched_push_bytes += 1
    out = args.output.resolve()
    out.relative_to(ROOT / 'Reports/local')
    out.mkdir(parents=True, exist_ok=False)
    (out / Path(__file__).name).write_bytes(Path(__file__).read_bytes())
    proof = {'status': 'ACTUALLY_EXECUTED_CODE_VERSION_PROLOGUE_MATCHES_INDEPENDENT_X86_NOT_GAMEPLAY',
        'sourceSHA256': sha(Path(__file__)), 'nativeReceiptSHA256': sha(args.native), 'manifestSHA256': sha(prepared / 'manifest.json'),
        'engineVersion': uc.__version__, 'librarySHA256': sha(Path(uc.__file__).parent / 'lib/libunicorn.2.dylib'),
        'actualNativeCodeVersionInstructions': count, 'finalPC': hex(last), 'all16GeneralRegistersAndFlagsMatch': True,
        'recordedPushBytesMatched': matched_push_bytes, 'vectorStateCapturedOrCompared': False,
        'unobservedInputMemoryInventedAsEvidence': False, 'fullGameRun': False,
        'gameplayQualified': False, 'phoneUsed': False}
    (out / 'receipt.json').write_text(json.dumps(proof, indent=2) + '\n')
    print(json.dumps(proof))


if __name__ == '__main__':
    main()
