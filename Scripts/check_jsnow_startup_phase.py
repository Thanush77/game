#!/usr/bin/env python3
"""Qualify original arithmetic/scatter-writer on owned isolated fixture data.

Independent x86 instructions, a separate arithmetic/scatter model, and actual
generated native units are compared. No game check is skipped, no decoded game
is exported, and no fixture is used as an actual startup checkpoint.
"""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import unicorn as uc
from unicorn import x86_const as x

ROOT = Path(__file__).resolve().parents[1]
BASE, STACK = 0x140000000, 0x70000000
ADDRESSES = [0x50000000, 0x60000000, 0x62000000]
KEY, SEED = BASE + 0x369d801, BASE + 0x3bd5830
REGS = [getattr(x, 'UC_X86_REG_' + name) for name in
    ['RAX', 'RCX', 'RDX', 'RBX', 'RSP', 'RBP', 'RSI', 'RDI'] + ['R' + str(i) for i in range(8, 16)]]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def encode(value):
    data = bytearray()
    while value >= 128:
        data.append((value & 127) | 128)
        value >>= 7
    data.append(value)
    return data


def transform(left, right, key):
    total = 0
    for _ in range(64):
        left = (left + ((((right << 4) ^ (right >> 5)) + right) ^ (total + key[total & 3]))) & 0xffffffff
        total = (total + 0x9e3779b9) & 0xffffffff
        right = (right + ((((left << 4) ^ (left >> 5)) + left) ^ (total + key[(total >> 11) & 3]))) & 0xffffffff
    return left, right


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--observation', type=Path, required=True)
    parser.add_argument('--cached-objects', type=Path, required=True)
    parser.add_argument('--object-evidence', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    busy = {'clang', 'clang++', 'make', 'cmake', 'xcodebuild', 'swiftc', 'swift-frontend', 'ld'}
    if any(Path(p.strip()).name in busy for p in subprocess.check_output(['ps', '-Ao', 'comm='], text=True).splitlines()):
        raise ValueError('Build lane occupied')
    observation = args.observation.resolve()
    prepared = observation / 'prepared'
    r = json.loads((observation / 'receipt.json').read_text())
    manifest = json.loads((prepared / 'manifest.json').read_text())
    objects = json.loads(args.object_evidence.read_text())
    cached = args.cached_objects.resolve()
    if r['status'] != 'ORIGINAL_OWNED_PE_NATIVE_STARTUP_OBSERVED' or r.get('failure'):
        raise ValueError('Completed original observation required')
    if objects['status'] != 'TARGET_OBSERVER_BASELINE_REPRODUCED_WITH_MEASURED_OVERHEAD':
        raise ValueError('Source-bound cached objects required')
    if objects['sourceReceiptSHA256'] != sha(cached / 'receipt.json'):
        raise ValueError('Cached receipt identity changed')
    if r['manifestSHA256'] != sha(prepared / 'manifest.json') or r['manifestSHA256'] != sha(cached / 'prepared/manifest.json'):
        raise ValueError('Prepared manifest identity changed')
    for name, digest in {**manifest['translationUnits'], **manifest['binaryAssets']}.items():
        if sha(prepared / name) != digest or sha(cached / 'prepared' / name) != digest:
            raise ValueError('Prepared asset changed: ' + name)
    for name, digest in objects['nativeObjectsSHA256'].items():
        if sha(cached / name) != digest:
            raise ValueError('Cached object changed: ' + name)
    image = (prepared / 'PreparedImage.bin').read_bytes()
    out = args.output.resolve()
    out.relative_to(ROOT / 'Reports/local')
    out.mkdir(parents=True, exist_ok=False)
    tracked = ['Scripts/check_jsnow_startup_phase.py', 'Tests/PreparedStartupPhaseChecks.c',
        'jsnow/Windows/PreparedPE.c', 'jsnow/Windows/PreparedPE.h',
        'jsnow/Windows/PreparedAddressSpace.h', 'jsnow/Windows/PreparedCallbacks.h']
    for name in tracked:
        if name.startswith('jsnow/') and sha(ROOT / name) != r['sourceSHA256'][name]:
            raise ValueError('Actual runtime differs from observed runtime')
        copy = out / 'sources' / name
        copy.parent.mkdir(parents=True, exist_ok=True)
        copy.write_bytes((ROOT / name).read_bytes())
    proof = {'status': 'INCOMPLETE', 'sourceSHA256': {n: sha(ROOT / n) for n in tracked},
        'observationReceiptSHA256': sha(observation / 'receipt.json'), 'gameSHA256': r['gameSHA256'],
        'cachedObjectsReceiptSHA256': sha(args.object_evidence), 'nativeObjectsSHA256': objects['nativeObjectsSHA256'],
        'independentCPU': {'name': 'Unicorn', 'version': uc.__version__,
            'librarySHA256': sha(Path(uc.__file__).parent / 'lib/libunicorn.2.dylib')},
        'originalCodeUnchanged': True, 'originalStartupRun': False, 'guestCheckpointRestored': False,
        'decodedGameExported': False, 'phoneUsed': False, 'gameplayQualified': False, 'cases': [], 'commands': []}
    fixtures = bytearray(b'JNPHASE1' + b'\0' * 4)

    def case(name, kind=0, key=(0, 0, 0, 0), seed=(0, 0), repetitions=1,
             modes=(2, 4, 4), ranges=(8,), size=8, destination_mode=4, bad_source=False):
        engine = uc.Uc(uc.UC_ARCH_X86, uc.UC_MODE_64)
        image_bytes = (len(image) + 4095) & ~4095
        engine.mem_map(BASE, image_bytes, uc.UC_PROT_READ | uc.UC_PROT_EXEC)
        engine.mem_write(BASE, image)
        engine.mem_map(STACK, 65536, uc.UC_PROT_READ | uc.UC_PROT_WRITE)
        pages = [bytearray(4096) for _ in ADDRESSES]
        page_modes = [destination_mode, 4, 4]
        regs = [0x11110000 + i for i in range(16)]
        regs[4] = STACK + 0xff08
        arguments = [0] * 7
        if kind == 0:
            entry, return_site = BASE + 0x31d985b, BASE + 0xd8fe79
            engine.mem_write(KEY, struct.pack('<4I', *key))
            engine.mem_write(SEED, struct.pack('<2I', *seed))
            for address, mode in [(KEY, modes[0]), (SEED, modes[1])]:
                engine.mem_protect(address & ~4095, 4096, {1: 0, 2: uc.UC_PROT_READ, 4: uc.UC_PROT_READ | uc.UC_PROT_WRITE}[mode])
        else:
            entry, return_site = BASE + 0x3b24adf, BASE + 0x3761ced
            previous, table, offsets = 0, bytearray(), []
            for i, length in enumerate(ranges):
                offset = 32 + i * 64
                offsets.append(offset)
                table.extend(encode(offset - previous))
                table.extend(encode(length))
                previous = offset + length
            table.extend(encode((0xffffffff - previous) & 0xffffffff))
            pages[1][256:256 + len(table)] = table
            struct.pack_into('<Q', pages[1], 8, ADDRESSES[1] + 256 + len(encode(32)) + len(encode(ranges[0])))
            struct.pack_into('<II', pages[1], 16, 32, ranges[0])
            pages[2][:64] = bytes(range(1, 65))
            regs[1:3] = [ADDRESSES[0], ADDRESSES[1] + 8]
            regs[8:10] = [0x63000000 if bad_source else ADDRESSES[2], size]
            arguments[5:7] = [ADDRESSES[1] + 16, ADDRESSES[1] + 32]
        arguments[0] = return_site
        initial = b''.join(pages)
        for i, address in enumerate(ADDRESSES):
            engine.mem_map(address, 4096, uc.UC_PROT_READ | (uc.UC_PROT_WRITE if page_modes[i] == 4 else 0))
            engine.mem_write(address, bytes(pages[i]))
        engine.mem_protect(STACK + 0xf000, 4096, uc.UC_PROT_READ | (uc.UC_PROT_WRITE if modes[2] == 4 else 0))
        instructions, invalid = 0, []

        def code(cpu, address, length, user):
            nonlocal instructions
            if address < BASE or address - BASE + length > len(image):
                raise ValueError('Function escaped original code')
            if bytes(cpu.mem_read(address, length)) != image[address - BASE:address - BASE + length]:
                raise ValueError('Original instruction modified')
            instructions += 1

        def fault(cpu, access, address, count, value, user):
            invalid.append({'access': access, 'address': hex(address), 'bytes': count})
            return False

        engine.hook_add(uc.UC_HOOK_CODE, code)
        engine.hook_add(uc.UC_HOOK_MEM_INVALID, fault)
        failure, calls = None, 0
        for _ in range(repetitions):
            for register, value in zip(REGS, regs):
                engine.reg_write(register, value)
            engine.reg_write(x.UC_X86_REG_EFLAGS, 0x202)
            engine.mem_write(regs[4], struct.pack('<7Q', *arguments))
            before = instructions
            try:
                engine.emu_start(entry, return_site, timeout=2000000, count=20000)
            except uc.UcError as error:
                failure = str(error)
            calls += 1
            if failure:
                break
            if engine.reg_read(x.UC_X86_REG_RIP) != return_site or instructions - before >= 20000:
                raise ValueError('Function did not return within limit')
        final_pages = b''.join(bytes(engine.mem_read(address, 4096)) for address in ADDRESSES)
        final_seed = bytes(engine.mem_read(SEED, 8)) if kind == 0 else b'\0' * 8
        exhausted = kind == 1 and size > 0 and (repetitions - 1) * size >= sum(ranges)
        rejected = (modes[0] == 1 or modes[1] != 4 or modes[2] != 4) if kind == 0 else (destination_mode != 4 or bad_source or exhausted)
        assert bool(failure) == bool(rejected)
        if kind == 0:
            wanted = seed
            if not rejected:
                for _ in range(repetitions):
                    wanted = transform(*wanted, key)
            assert final_seed == struct.pack('<2I', *wanted)
        elif not rejected or exhausted:
            wanted = bytearray(initial[:4096])
            available = [(offset + j) for offset, n in zip(offsets, ranges) for j in range(n)]
            stream = list(range(1, size + 1)) * repetitions
            for address, value in zip(available, stream):
                wanted[address] = value
            assert final_pages[:4096] == wanted
        else:
            assert final_pages[:4096] == initial[:4096]
        final_regs = [engine.reg_read(register) for register in REGS]
        ip, flags = engine.reg_read(x.UC_X86_REG_RIP), engine.reg_read(x.UC_X86_REG_EFLAGS)
        record = {'name': name, 'kind': 'arithmetic' if kind == 0 else 'scatter-writer',
            'requestedCalls': repetitions, 'calls': calls, 'originalInstructionsAttempted': instructions,
            'completedOriginalInstructions': instructions - int(bool(failure)),
            'returned': not failure, 'fault': failure, 'invalidAccesses': invalid,
            'finalIP': hex(ip), 'registers': [hex(v) for v in final_regs], 'flags': flags,
            'finalState': final_seed.hex() if kind == 0 else None,
            'dataSHA256': hashlib.sha256(final_pages).hexdigest()}
        proof['cases'].append(record)
        fixtures.extend(struct.pack('<8I', kind, repetitions, *modes, *page_modes))
        fixtures.extend(struct.pack('<4I2I2Q16Q7Q', *key, *seed, entry, return_site, *regs, *arguments))
        fixtures.extend(initial)
        fixtures.extend(struct.pack('<I2Q16QI', int(bool(failure)), ip, instructions - int(bool(failure)), *final_regs, flags))
        fixtures.extend(final_seed + final_pages)

    lane = ROOT / 'Reports/local/wine-pipeline.log'
    with lane.open('a') as f:
        f.write('\nJSNOW POST-SCAN FIXTURES sole sequential native lane ' + out.name + '\n')

    def run(command, name):
        command = list(map(str, command))
        proof['commands'].append(command)
        result = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, timeout=120)
        (out / (name + '.log')).write_text(result.stdout + result.stderr)
        result.check_returncode()
        return result.stdout

    try:
        case('zero')
        case('all-one-bits', key=(0xffffffff,) * 4, seed=(0xffffffff,) * 2)
        case('high-bits-and-overflow', key=(0x80000000, 0x7fffffff, 1, 0xffffffff), seed=(0x80000000, 0x7fffffff))
        case('patterned', key=(0x12345678, 0x9abcdef0, 0xabcdef01, 0x10203040), seed=(0x13579bdf, 0x2468ace0))
        case('two-stateful-calls', key=(1, 2, 3, 4), seed=(0xffffffff, 0), repetitions=2)
        case('355-stateful-calls', key=(0x1234, 0x5678, 0x9abc, 0xdef0), seed=(0xcafebabe, 0xdeadbeef), repetitions=355)
        case('no-key-access', modes=(1, 4, 4))
        case('readonly-state', modes=(2, 2, 4))
        case('no-state-access', modes=(2, 1, 4))
        case('readonly-stack', modes=(2, 4, 2))
        case('write-within', kind=1, ranges=(16,))
        case('write-exact-range', kind=1, ranges=(8,))
        case('write-cross-two', kind=1, ranges=(3, 10))
        case('write-cross-many', kind=1, ranges=(1, 2, 1, 8))
        case('write-tail-one', kind=1, ranges=(9,), repetitions=2)
        case('write-tail-three', kind=1, ranges=(3,))
        case('write-zero', kind=1, ranges=(3,), size=0)
        case('write-bad-source', kind=1, bad_source=True)
        case('write-readonly-destination', kind=1, destination_mode=2)
        case('write-after-sentinel', kind=1, ranges=(8,), repetitions=2)
        # The final case intentionally performs one request after exhaustion.
        # Its expected failure is checked separately from ordinary valid calls.
        struct.pack_into('<I', fixtures, 8, len(proof['cases']))
        (out / 'cases.bin').write_bytes(fixtures)
        executable = out / 'phase-checks'
        run(['xcrun', 'clang', '-std=c11', '-O1', '-Wall', '-Wextra', '-Werror',
            '-fsanitize=address,undefined', '-I', ROOT / 'jsnow/Windows',
            out / 'sources/Tests/PreparedStartupPhaseChecks.c',
            *[cached / n for n in objects['nativeObjectsSHA256']], '-o', executable], 'build')
        proof['nativeResult'] = json.loads(run([executable, out / 'cases.bin'], 'native-run'))
        if any(sha(ROOT / n) != digest for n, digest in proof['sourceSHA256'].items()):
            raise ValueError('Sources changed while checking')
        proof['status'] = 'ORIGINAL_POST_SCAN_FUNCTIONS_MATCH_MODELS_AND_NATIVE_WITH_ACCESS_REJECTIONS_NOT_GAMEPLAY'
        proof['artifactSHA256'] = {n: sha(out / n) for n in ['cases.bin', 'phase-checks', 'build.log', 'native-run.log']}
    except BaseException as error:
        proof['failure'] = type(error).__name__ + ': ' + str(error)
        raise
    finally:
        (out / 'receipt.json').write_text(json.dumps(proof, indent=2) + '\n')
        with lane.open('a') as f:
            f.write('JSNOW POST-SCAN FIXTURES DONE ' + proof['status'] + ' lane released\n')
    print(json.dumps({'status': proof['status'], 'nativeResult': proof['nativeResult']}))


if __name__ == '__main__':
    main()
