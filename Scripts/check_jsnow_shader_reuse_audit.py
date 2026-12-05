#!/usr/bin/env python3
"""Qualify the read-only dependency auditor, not a shader executor or speedup."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import struct
import sys

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'jsnow/Bakery'))
from shader_reuse_audit import analyze


def instruction(op, *args): return [((len(args)+1) << 24) | op, *args]


def operand(kind, *indices, mask=15, swizzle=None):
    token = 2 | kind << 12 | len(indices) << 20
    if swizzle is None: token |= mask << 4
    else: token |= 4 | sum(c << (4+2*i) for i, c in enumerate(swizzle))
    return [token, *indices]


def immediate(value=0x3f800000): return [2 | 4 << 12, value, value, value, value]


def program(body, stage='pixel', input_mask=15, cb=True, texture=False):
    declarations = [instruction(98 if stage == 'pixel' else 95, *operand(1, 0, mask=input_mask)),
                    instruction(101, *operand(2, 0)), instruction(104, 4)]
    if cb: declarations.append(instruction(89, *operand(8, 0, 2)))
    if texture:
        declarations += [instruction(88 | 3 << 11, *operand(7, 0), 0x5555),
                         instruction(90, *operand(6, 0))]
    words = [(1 if stage == 'vertex' else 0) << 16 | 4 << 4, 0]
    for ins in [*declarations, *body, instruction(62)]: words.extend(ins)
    words[1] = len(words)
    code = struct.pack('<'+'I'*len(words), *words)
    return b'DXBC'+bytes(16)+struct.pack('<4I', 1, 44+len(code), 1, 36)+b'SHDR'+struct.pack('<I', len(code))+code


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    out = parser.parse_args().output.resolve(); out.mkdir(parents=True, exist_ok=False)
    report = dict(status='INCOMPLETE', startedUTC=datetime.now(timezone.utc).isoformat(),
                  checks=[], rejections=[], gameplayQualified=False, performanceQualified=False, phoneUsed=False)
    dest = operand(2, 0)
    v = lambda sw=(0, 1, 2, 3): operand(1, 0, swizzle=sw)
    c = lambda row=0, sw=(0, 1, 2, 3): operand(8, 0, row, swizzle=sw)
    r = lambda n=0, sw=(0, 1, 2, 3): operand(0, n, swizzle=sw)
    move = lambda d, s: instruction(54, *d, *s)
    def check(name, data, verify):
        result = analyze(data, 'pixel'); verify(result)
        report['checks'].append(name)
        return result
    def eq(a, b):
        if a != b: raise AssertionError((a, b))
    def reject(name, data):
        try: analyze(data, 'pixel')
        except ValueError as e: report['rejections'].append(dict(name=name, reason=str(e)))
        else: raise AssertionError('accepted '+name)
    try:
        a = check('swizzle-and-cbuffer-components', program([instruction(56, *dest, *v((2, 1, 0, 3)), *c())]),
                  lambda a: eq(a['outputs'][0]['dependencies'], ['cb:0:0:0', 'input:0:2']))
        eq(a['uniformCandidateComponentNodes'], 0)
        check('uniform-needs-input-value-guard', program([move(dest, c())]),
              lambda a: eq(a['uniformCandidateComponentNodes'], 4))
        check('literal-only-not-a-timed-speedup', program([move(dest, immediate())]),
              lambda a: eq(a['literalOnlyComponentNodes'], 4))
        body = [move(operand(0, 0), v()), move(operand(0, 0, mask=1), c()), move(dest, r())]
        a = check('partial-write-kills-only-written-component', program(body),
                  lambda a: eq(a['outputs'][0]['dependencies'], ['cb:0:0:0']))
        eq(a['outputs'][1]['dependencies'], ['input:0:1'])
        a = check('read-before-write-alias', program([move(operand(0, 0), v()),
                  move(operand(0, 0), r(0, (3, 2, 1, 0))), move(dest, r())]),
                  lambda a: eq(a['outputs'][0]['dependencies'], ['input:0:3']))
        eq(a['outputs'][3]['dependencies'], ['input:0:0'])
        a = check('dot-three-lanes', program([instruction(16, *dest, *v(), *c())]),
                  lambda a: eq(len(a['outputs'][0]['dependencies']), 6))
        eq(a['outputs'][0]['dependencies'], a['outputs'][3]['dependencies'])
        a = check('dead-uniform-work-excluded', program([move(operand(0, 0), c()), move(dest, v())]),
                  lambda a: eq(a['uniformCandidateComponentNodes'], 0))
        eq(a['componentNodes'], 8); eq(a['liveComponentNodes'], 4)
        a = check('coverage-is-an-effect', program([instruction(13, *v((0,)*4)), move(dest, c())]),
                  lambda a: eq(a['effects'][0]['dependencies'], ['input:0:0']))
        eq(a['reuseAdmitted'], False)
        texture_body = [instruction(69, *dest, *v(), *operand(7, 0), *operand(6, 0))]
        a = check('implicit-lod-requires-texture-sampler-and-quad', program(texture_body, texture=True),
                  lambda a: eq(a['uniformCandidateComponentNodes'], 0))
        eq(a['outputs'][0]['dependencies'], ['context:quad-derivatives', 'context:sampling',
                                           'input:0:0', 'input:0:1', 'sampler:0', 'texture:0'])
        valid = program([move(dest, v())])
        for size in (0, 4, 20, 31, len(valid)-1): reject('truncated-'+str(size), valid[:size])
        reject('uninitialized-temporary', program([move(dest, r())]))
        reject('undeclared-input-component', program([move(dest, v())], input_mask=1))
        reject('constant-out-of-bounds', program([move(dest, c(2))]))
        reject('unknown-opcode', program([instruction(2047)]))
        reject('branch-needs-control-flow-analysis', program([instruction(31, *v((0,)*4)), move(dest, v())]))
        reject('derivative-needs-neighborhood-analysis', program([instruction(11, *dest, *v())]))
        reject('unbound-texture-and-sampler', program(texture_body))
        reject('unwritten-output', program([move(operand(2, 0, mask=1), v())]))
        reject('writing-input', program([move(operand(1, 0), c()), move(dest, v())]))
        reject('extra-operation-data', program([instruction(54, *dest, *v(), 0)]))
        reject('early-return', program([instruction(62), move(dest, v())]))
        dynamic = c(); dynamic[0] |= 2 << 22
        reject('relative-constant-address', program([move(dest, dynamic)]))
        # Every lane write observes all source lanes before the instruction
        # updates any destination. A miss here would permit stale color reuse.
        for sw in ((3, 2, 1, 0), (1, 1, 1, 1), (2, 0, 3, 1)):
            for mask in range(1, 16):
                a = analyze(program([move(operand(0, 0), v()),
                                    move(operand(0, 0, mask=mask), c(sw=sw)), move(dest, r())]), 'pixel')
                for lane in range(4):
                    eq(a['outputs'][lane]['dependencies'],
                       [f'cb:0:0:{sw[lane]}'] if mask >> lane & 1 else [f'input:0:{lane}'])
        report['partialWriteSwizzleCases'] = 45
        sources = [Path(__file__), ROOT/'jsnow/Bakery/shader_reuse_audit.py', ROOT/'jsnow/Bakery/rage_fxc.py']
        report['sourceSHA256'] = {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest() for p in sources}
        report['status'] = 'READ_ONLY_DEPENDENCY_ANALYSIS_CONTROLS_CHECKED_NOT_SHADER_EXECUTION'
    except BaseException as e:
        report['failure'] = type(e).__name__+': '+str(e); raise
    finally:
        report['finishedUTC'] = datetime.now(timezone.utc).isoformat()
        (out/'receipt.json').write_text(json.dumps(report, indent=2, sort_keys=True)+'\n')
    print(json.dumps(dict(status=report['status'], checks=len(report['checks']),
                          rejected=len(report['rejections']), partialWriteSwizzleCases=45)))


if __name__ == '__main__': main()
