#!/usr/bin/env python3
"""Join connected x64 blocks into signed build-time routines.

No runtime compiler, downloaded native code, provider, or game modification.
Memory reads require an explicit compiler option and checked borrowed views.
No memory stores, calls, stack/base-pointer changes or SIMD are admitted.
Inputs are independently re-decoded; profile register/memory samples are ignored.
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

from CompileBlocks import C, HELPERS64, compile_block, destination, emitted_effects, is_branch, legacy


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def eligible(block, checked_memory=False):
    ops = block['operations']
    if not 2 <= len(ops) <= 64:
        return False
    for op in ops:
        if not op['allowed']:
            return False
        if is_branch(op):
            continue
        kind = op['kind']
        if kind not in (1, 2, 3, 4, 5, 6, 11, 12, 13):
            return False
        to_reg, no_store, dest = destination(op)
        if kind not in (12, 13) and not op['registerOperand']:
            if not checked_memory or (not to_reg and not no_store):
                return False
        if kind == 11:
            no_store, dest = False, op['rm']
        if not no_store and (to_reg or op['registerOperand'] or kind == 13) and dest in (4, 5):
            return False
    return True


def successors(block):
    result, offset = set(), 0
    for op in block['operations']:
        offset += op['length']
        if is_branch(op):
            result.add(block['address'] + offset + op['displacement'])
            if op['opcode'] in (0xe9, 0xeb):
                return result
    result.add(block['address'] + offset)
    return result


def choose_regions(blocks, maximum=8):
    # Never compose incompatible snapshots of an address. Byte overlaps with
    # identical values are fine (a profile can contain a shorter entry prefix).
    ambiguous = set()
    by_address = {}
    for b in blocks:
        address = b['address']
        if address in by_address and by_address[address]['code'] != b['code']:
            ambiguous.add(address)
        by_address[address] = b
    by_address = {a: b for a, b in by_address.items() if a not in ambiguous}
    result = []
    for entry in sorted(by_address):
        pending, selected, code_bytes = [entry], {}, {}
        while pending and len(selected) < maximum:
            address = pending.pop(0)
            if address in selected or address not in by_address:
                continue
            block = by_address[address]
            if abs(address - entry) > 65536:
                continue
            data = bytes.fromhex(block['code'])
            if any(address+i in code_bytes and code_bytes[address+i] != v for i, v in enumerate(data)):
                continue
            selected[address] = block
            code_bytes.update((address+i, v) for i, v in enumerate(data))
            pending.extend(sorted(successors(block)))
        if len(selected) >= 2:
            result.append([selected[entry]] + [selected[a] for a in sorted(selected) if a != entry])
    return result


def emit_region(blocks, index):
    entry = blocks[0]['address']
    bodies, refs, reads = [], [], []
    for i, block in enumerate(blocks):
        name = f'r{index}_b{i}'
        source = compile_block(block, name)
        # The per-block batch helpers are unnecessary: one region owns state.
        source = source[:source.index(f'static unsigned batch_{name}(')]
        fixed_marker = 'static inline __attribute__((always_inline)) int fixed_'
        if fixed_marker in source:
            source = source[:source.index(fixed_marker)]
        bodies.append(source)
        bodies.append(legacy.array(f'code_{name}', bytes.fromhex(block['code'])))
        refs.append('{%s,code_%s,%d,%d}' % (C(block['address']), name,
                    len(bytes.fromhex(block['code'])), len(block['operations'])))
        offset = 0
        for op in block['operations']:
            offset += op['length']
            if not is_branch(op) and op['kind'] not in (12, 13) and not op['registerOperand']:
                reads.append('{%s,(int64_t)%s,%d,%d,%d,%d,%d}' % (
                    C(block['address']+offset), C(op['displacement']), op['base'], op['index'],
                    op['scale'], op['ripRelative'], op['width']))
    effects = emitted_effects('\n'.join(bodies))
    lines = [f'static unsigned region_{index}(PCAotReplayState *out,unsigned budget,unsigned *blocks) {{',
             '    if(!out || !blocks)return 0;*blocks=0;out->completed=0;',
             f'    if(out->ip!={C(entry)})return 0;',
             '    PCAotReplayState local=*out;unsigned total=0,full=0;',
             '    while(total<budget) {', '        local.completed=0;', '        switch(local.ip) {']
    for i, block in enumerate(blocks):
        lines += [f'        case {C(block["address"])}:',
                  f'            if(budget-total<{len(block["operations"])})goto publish;',
                  f'            if(block_{"r%d_b%d" % (index, i)}(&local))full++;',
                  '            break;']
    lines += ['        default:goto publish;', '        }',
              '        if(!local.completed)break;', '        total+=local.completed;', '    }', 'publish:']
    for r in range(16):
        if effects['writtenRegisters'] >> r & 1:
            lines.append(f'    out->reg[{r}]=local.reg[{r}];')
    if effects['writesFlags']:
        lines.append('    out->flags=local.flags;')
    lines += ['    out->ip=local.ip;out->completed=total;*blocks=full;return total;', '}']
    bodies += ['\n'.join(lines), f'static const PCJsnowRegionPiece pieces_{index}[]={{' + ','.join(refs) + '};']
    if reads:
        bodies.append(f'static const PCJsnowRegionRead reads_{index}[]={{' + ','.join(reads) + '};')
    record = '{%s,pieces_%d,%d,%d,%s,{%d,%d,%d},region_%d}' % (
        C(entry), index, len(blocks), len(reads), f'reads_{index}' if reads else 'NULL',
        effects['accessedRegisters'], effects['writtenRegisters'],
        effects['writesFlags'], index)
    return '\n'.join(bodies), record, effects


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--block-manifest', type=Path, required=True)
    p.add_argument('--decoder', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    p.add_argument('--maximum-pieces', type=int, default=8)
    p.add_argument('--checked-memory', action='store_true', help='Admit checked guest reads; never stores')
    p.add_argument('--entry', type=lambda s: int(s, 0), action='append', help='Restrict region entry addresses')
    args = p.parse_args()
    if not 2 <= args.maximum_pieces <= 8:
        raise ValueError('A region must have between two and eight pieces')
    raw = json.loads(args.block_manifest.read_text())
    admitted, rejected = [], []
    for source in raw['selectedBlocks']:
        # Ignore all supplied operand metadata and captured player state.
        run = subprocess.run([str(args.decoder.resolve()), source['code']], check=True,
                             capture_output=True, text=True, timeout=10)
        block = {'address': source['address'], 'code': source['code'],
                 'operations': json.loads(run.stdout)['operations']}
        if eligible(block, args.checked_memory):
            compile_block(block, 'checked')
            admitted.append(block)
        else:
            rejected.append(block['address'])
    regions = choose_regions(admitted, args.maximum_pieces)
    if args.entry:
        regions = [r for r in regions if r[0]['address'] in args.entry]
    if not regions:
        raise ValueError('No connected original blocks qualify; no region fabricated')
    args.output.mkdir(parents=True, exist_ok=False)
    bodies, records, descriptions = [], [], []
    for i, region in enumerate(regions):
        body, record, effects = emit_region(region, i)
        bodies.append(body)
        records.append(record)
        descriptions.append({'entry': region[0]['address'], 'pieces': region, 'effects': effects})
    generated = args.output / 'SignedRegions.c'
    generated.write_text('// SPDX-License-Identifier: GPL-2.0-or-later\n#include "SignedRegions.h"\n' +
        legacy.HELPERS.replace('static inline ', 'static inline __attribute__((unused)) ') + HELPERS64 +
        '\n'.join(bodies) + '\nconst PCJsnowSignedRegion pc_jsnow_signed_regions[]={' + ','.join(records) + '};\n' +
        f'const size_t pc_jsnow_signed_region_count={len(regions)};\n')
    manifest = {'scope': 'First-party build-time connected-region compiler; not gameplay or phone budget proof',
        'regions': descriptions, 'rejectedAddresses': rejected, 'capturedPlayerStateIncluded': False,
        'runtimeCodeGeneration': False, 'gameExecuted': False, 'phoneUsed': False,
        'checkedMemoryReads': args.checked_memory, 'guestMemoryStoresAllowed': False,
        'sourceSHA256': {str(f.resolve()): sha(f) for f in [Path(__file__), args.block_manifest,
            args.decoder, Path(__file__).with_name('CompileBlocks.py'), Path(__file__).with_name('SignedRegions.h'),
            Path(__file__).with_name('SignedBlocks.h'), Path(__file__).resolve().parents[2]/'Scripts/generate_aot_block_replay.py']},
        'generatedSourceSHA256': sha(generated)}
    (args.output / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
    print(json.dumps({'compiledRegions': len(regions), 'pieces': sum(len(r) for r in regions)}))


if __name__ == '__main__':
    main()
