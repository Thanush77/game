#!/usr/bin/env python3
"""Read-only investigation of the original post-scan startup processing phase.

No execution checkpoint is restored, no game data is decoded/exported, and no
guest result or original condition is replaced. The arithmetic model is a
conditional check of already recorded state, not a Windows loader oracle.
"""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import subprocess

from analyze_jsnow_startup_stream import varint

ROOT = Path(__file__).resolve().parents[1]
BASE = 0x140000000
MASK = 0xffffffff


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def round_model(left, right, total, key):
    left = (left + ((((right << 4) ^ (right >> 5)) + right) ^ (total + key[total & 3]))) & MASK
    total = (total + 0x9e3779b9) & MASK
    right = (right + ((((left << 4) ^ (left >> 5)) + left) ^ (total + key[(total >> 11) & 3]))) & MASK
    return left, right, total


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--observation', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    folder = args.observation.resolve()
    prepared = folder / 'prepared'
    receipt = json.loads((folder / 'receipt.json').read_text())
    manifest = json.loads((prepared / 'manifest.json').read_text())
    if receipt['status'] != 'ORIGINAL_OWNED_PE_NATIVE_STARTUP_OBSERVED' or receipt.get('failure'):
        raise ValueError('Completed original observation required')
    if sha(prepared / 'manifest.json') != receipt['manifestSHA256']:
        raise ValueError('Manifest changed')
    for name, digest in {**manifest['translationUnits'], **manifest['binaryAssets']}.items():
        if sha(prepared / name) != digest:
            raise ValueError('Prepared artifact changed: ' + name)
    image = (prepared / 'PreparedImage.bin').read_bytes()
    ops = {int(a): op for a, op in manifest['operations'].items()}

    def graph(start):
        todo, seen = [start], set()
        while todo:
            address = todo.pop()
            if address in seen:
                continue
            op = ops[address]
            if not op['allowed']:
                raise ValueError('Unqualified graph instruction')
            if image[address:address + op['length']].hex() != op['bytes']:
                raise ValueError('Original instruction identity differs')
            seen.add(address)
            todo.extend([address + op['length']] if op.get('control') == 'call' else op['successors'])
        return seen

    functions = {start: graph(start) for start in [0x31d985b, 0x3b24adf, 0x387fa1a]}
    if [len(functions[a]) for a in functions] != [70, 106, 169]:
        raise ValueError('Processing graph changed; re-investigate')
    sample = receipt['result']['sliceSamples'][-1]
    if sample['ip'] != '0x1431ff6a5':
        raise ValueError('Expected recorded arithmetic boundary')
    memory = bytes.fromhex(sample['stackMemory']['hex'])
    first = int(sample['stackMemory']['address'], 16)

    def read(address, count):
        index = address - first
        if not sample['stackMemory']['readable'] or index < 0 or index + count > len(memory):
            raise ValueError('Required frame not captured')
        return int.from_bytes(memory[index:index + count], 'little')

    frame = int(sample['registers'][5], 16)
    outer = read(frame + 0x30, 8)
    if read(frame, 8) != BASE + 0x369d801 or read(frame + 8, 8) != BASE + 0x3bd5830:
        raise ValueError('Different data operands')
    if read(frame + 0x38, 8) != BASE + 0xd8fe79:
        raise ValueError('Different original return site')
    descriptor = (read(outer, 4), read(outer + 4, 4))
    saved_descriptor = (read(outer + 8, 4), read(outer + 12, 4))
    consumed, written = read(outer + 0x30, 4), read(outer + 0x34, 4)
    cursor = read(outer + 0x60, 8) - BASE
    saved_cursor = read(outer + 0x18, 8) - BASE
    position, offset, length, total = 0x3774000, 0, 0, 0
    ranges, match = [], None
    while position < len(image):
        gap, position = varint(image, position)
        previous = offset + length
        offset = (previous + gap) & MASK
        if offset == MASK:
            break
        length, position = varint(image, position)
        if not length or offset < previous or offset + length > len(image):
            raise ValueError('Outside ordered range profile')
        if (offset, length, position) == (*descriptor, cursor):
            match = (len(ranges), total)
        ranges.append((offset, length))
        total += length
    else:
        raise ValueError('Missing termination descriptor')
    if match is None or saved_descriptor != descriptor or saved_cursor != cursor:
        raise ValueError('Reader/writer frame not matched to original table')
    index, prefix = match
    read_bytes, write_bytes = prefix + consumed, prefix + written
    if not 0 <= written <= consumed <= descriptor[1] or read_bytes - write_bytes != 8 or read_bytes % 8:
        raise ValueError('Eight-byte pipeline state differs')
    block = read_bytes // 8
    rounds = read(frame + 0x24, 4)
    if read(frame + 0x10, 4) != 64 or not 0 < rounds < 64:
        raise ValueError('Unexpected round boundary')
    key = struct.unpack_from('<4I', image, 0x369d801)
    left, right = struct.unpack_from('<2I', image, 0x3bd5830)
    # Only the eight-byte arithmetic state is modeled. Do not reconstruct the
    # rewritten image, supply this state to the guest, or patch a check.
    for number in range(block):
        accumulator = 0
        for _ in range(64 if number < block - 1 else rounds):
            left, right, accumulator = round_model(left, right, accumulator, key)
    actual = [read(frame + offset, 4) for offset in [0x18, 0x1c, 0x20]]
    if [left, right, accumulator] != actual:
        raise ValueError('Conditional arithmetic state does not match recorded frame')
    if int(sample['registers'][0], 16) != rounds or int(sample['registers'][2], 16) != 64:
        raise ValueError('Recorded comparison registers differ')
    per_round, address = 0, 0x31ff63d
    while address != 0x31ff6ad:
        per_round += 1
        address += ops[address]['length']
    blocks = (total + 7) // 8
    covered = sorted(a for a in ops if any(lo <= a < lo + n for lo, n in ranges))
    out = args.output.resolve()
    out.relative_to(ROOT / 'Reports/local')
    out.mkdir(parents=True, exist_ok=False)
    (out / Path(__file__).name).write_bytes(Path(__file__).read_bytes())
    # Save independent disassembly at known original instruction boundaries.
    selected = set().union(*functions.values())
    groups = []
    for address in sorted(selected):
        if groups and address == groups[-1][1]:
            groups[-1][1] += ops[address]['length']
        else:
            groups.append([address, address + ops[address]['length']])
    tool = ROOT / 'ThirdParty/downloads/llvm-mingw-20260421-ucrt-macos-universal/bin/llvm-objdump'
    disassembly = []
    for start, end in groups:
        result = subprocess.run([tool, '--disassemble', '--start-address=' + hex(BASE + start),
            '--stop-address=' + hex(BASE + end), prepared / 'PreparedOriginal.bin'],
            capture_output=True, text=True, timeout=15, check=True)
        disassembly.append(result.stdout)
    (out / 'original-phase.asm').write_text('\n'.join(disassembly))
    result = {
        'status': 'RECORDED_POST_SCAN_FRAME_MATCHES_BOUNDED_ORIGINAL_PROCESSING_MODEL_NOT_GAMEPLAY',
        'sourceSHA256': sha(Path(__file__)), 'observationReceiptSHA256': sha(folder / 'receipt.json'),
        'gameSHA256': receipt['gameSHA256'], 'manifestSHA256': receipt['manifestSHA256'],
        'disassemblySHA256': sha(out / 'original-phase.asm'),
        'functionInstructionCounts': {hex(BASE + a): len(s) for a, s in functions.items()},
        'recordedNativeInstructions': receipt['result']['nativeInstructions'],
        'recordedResumeAddress': sample['ip'], 'descriptorIndex': index,
        'readSelectedBytes': read_bytes, 'writtenSelectedBytes': write_bytes,
        'currentEightByteBlock': block, 'completedPriorBlocks': block - 1,
        'currentRound': rounds, 'roundLimit': 64,
        'actualAndModeledFrameValues': [hex(v) for v in actual],
        'modelScope': 'Original image constants plus original arithmetic predict the observed frame. Live initial constants/each intermediate image write are not separately captured.',
        'wholePhaseWork': {'selectedBytes': total, 'eightByteBlocks': blocks,
            'originalInstructionsPerRound': per_round,
            'roundInstructionsOnlyLowerBound': blocks * 64 * per_round,
            'derivedNotExecutedOrTimed': True},
        'preparedInstructionStartsWithinSelectedRanges': len(covered),
        'firstCoveredPreparedInstruction': hex(BASE + covered[0]),
        'changedInstructionActuallyExecuted': False,
        'nextRequirement': 'Qualify original arithmetic and scatter-writer independently. Later changed instruction bytes need supported preparation/code delivery, retaining guards.',
        'gameDataDecodedOrExported': False, 'guestStateInjected': False,
        'startupComplete': False, 'graphicsInitialized': False, 'gameplayQualified': False,
        'phoneUsed': False, 'fpsQualified': False, 'longSessionHeatQualified': False,
    }
    (out / 'analysis.json').write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps(result))


if __name__ == '__main__':
    main()
