#!/usr/bin/env python3
"""Check actual initializer/callee prefixes against Intel before unknown calls.

The nonreturning observation gates are only in owned fixture mappings. No API
or callee return is fabricated and no original game file is changed.
"""
import argparse
import json
from pathlib import Path
import re
import subprocess
import sys

sys.dont_write_bytecode = True
import check_jsnow_constructor_batch_model as core
from compare_jsnow_stable_indexed_progress import sections
from prepare_jsnow_compact_state import BLOCK
from plan_jsnow_observed_windows import field
from jsnow_post_stop_requests import _paired_spans, _captured, _StreamDecoder

ROOT, BASE, read, sha = core.ROOT, core.BASE, core.read, core.sha


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for n in ('candidate', 'capture', 'plan', 'output'):
        parser.add_argument('--' + n, type=Path, required=True)
    args = parser.parse_args()
    folder, capture, plan, out = [getattr(args, n).resolve() for n in ('candidate', 'capture', 'plan', 'output')]
    for p in (folder, capture, plan, out):
        p.relative_to(BASE)
    assert not out.exists()
    recipe, planning = read(folder/'receipt.json'), read(plan/'receipt.json')
    core.verify_files(folder, recipe)
    core.verify_files(plan, planning)
    assert recipe['planningReceiptSHA256'] == sha(plan/'receipt.json')
    assert recipe['captureReceiptSHA256'] == planning['captureReceiptSHA256'] == sha(capture/'receipt.json')
    analysis = read(plan/'code-provenance.json')
    manifest = read(folder/'prepared/manifest.json')
    assert sha(folder/'prepared/manifest.json') == recipe['manifestSHA256']
    raw = capture/'reentry.stdout'
    responses = [json.loads(line) for line in (capture/'post-stop-responses.jsonl').read_text().splitlines()]
    paired = _paired_spans(dict(postStopCodeBand=field(raw, 'postStopCodeBand'), responses=responses))
    assert responses[-1]['closed'] and responses[-1]['cpuResultAndSnapshotUnchanged']
    assert not responses[-1]['guestExecutionResumed']
    first = []
    for row in analysis['instructions']:
        first.append(row)
        if row['decoded']['opcode'] == 0xe8:
            break
    assert len(first) == 9 and first[-1]['decoded']['opcode'] == 0xe8
    call_at = int(first[-1]['address'], 16)
    helper = call_at + first[-1]['decoded']['length'] + first[-1]['decoded']['displacement']
    second, decoder, at = [], _StreamDecoder(), helper
    try:
        for _ in range(24):
            data = _captured(paired, at, 15)
            assert len(data) == 15
            op = decoder.one(data)
            if op['opcode'] == 0xff and op['alu'] == 2:
                imported = dict(address=hex(at), bytes=data[:op['length']].hex(), decoded=op)
                break
            assert op['opcode'] not in (0xc2, 0xc3, 0xe8, 0xe9, 0xeb)
            second.append(dict(address=hex(at), bytes=data[:op['length']].hex(), decoded=op))
            at += op['length']
        else:
            raise ValueError('expected bounded first import boundary')
    finally:
        decoder.close()
    assert len(second) == 11 and imported['decoded']['ripRelative']
    slot = at + imported['decoded']['length'] + imported['decoded']['displacement'] - 0x140000000
    entry = manifest['imports'][str(slot)]
    assert (entry['library'], entry['name']) == ('advapi32.dll', 'RegOpenKeyExW')
    inputs = [first, second]
    order = [int(row['address'], 16)-0x140000000 for rows in inputs for row in rows]
    for rows in inputs:
        for row in rows:
            address = int(row['address'], 16)
            op = manifest['operations'][str(address-0x140000000)]
            assert op.get('control') != 'unsupported'
            assert op['bytes'] == op['guardExpectedBytes'] == row['bytes']
            assert _captured(paired, address, op['length']).hex() == row['bytes']
    data_addresses = []
    for index in (2, 5):
        row = second[index]
        d = row['decoded']
        assert d['opcode'] == 0x8b and d['ripRelative'] and d['width'] == 8
        data_addresses.append(int(row['address'], 16)+d['length']+d['displacement'])
    snapshot = analysis['snapshot']
    object_bytes = _captured(paired, int(snapshot['registers'][1], 16), 32)
    assert len(object_bytes) == 32
    owners = {x: g for g, group in enumerate(read(folder/'layout.json')['groups']) for x in group}
    texts = [(folder/'prepared'/f'PreparedGroup-{g}.c').read_text() for g in sorted({owners[x] for x in order})]
    bodies, functions = {}, {}
    for text in texts:
        bodies.update(sections(text))
        functions.update(core.functions(text))
    explicit_stops = {call_at+first[-1]['decoded']['length']-0x140000000, at-0x140000000}
    for address in order:
        assert 'jn_prepared_instruction_guard_expected' in bodies[address]
        assert 'jn_prepared_budget(cpu,1)' in bodies[address]
        assert {int(x, 16) for x in re.findall(r'goto prepared_([0-9a-f]+);', bodies[address])} <= set(order) | explicit_stops
    busy = {'owned-startup', 'clang', 'clang++', 'ld', 'make', 'cmake', 'xcodebuild', 'swiftc', 'swift-frontend'}
    assert not any(Path(n.strip()).name in busy for n in subprocess.check_output(['ps', '-Ao', 'comm='], text=True).splitlines())
    lane = ROOT/'Reports/local/wine-pipeline.log'
    assert lane.read_text().splitlines()[-1].endswith('lane released')
    out.mkdir()
    frozen = BASE/'gta-object-reset-startup-v1/sources'
    headers = ('jsnow/Windows/PreparedPE.h', 'jsnow/Windows/PreparedFloatingPoint.h', 'jsnow/Windows/PreparedAddressSpace.h')
    assert all(sha(frozen/n) == manifest['sourceSHA256'][n] for n in headers)
    sources = ('Scripts/check_jsnow_initializer_prefixes.py', 'Tests/PreparedCapturedInitializerPrefixChecks.c',
               'Tests/PreparedInitializerNative.S', 'Tests/PreparedVirtualMethodNative.S',
               'Scripts/check_jsnow_constructor_batch_model.py', 'Scripts/compare_jsnow_stable_indexed_progress.py',
               'Scripts/prepare_jsnow_compact_state.py', 'Scripts/plan_jsnow_observed_windows.py',
               'Scripts/jsnow_post_stop_requests.py')
    report = dict(status='INCOMPLETE', sourceSHA256={n: sha(ROOT/n) for n in sources},
                  preparationReceiptSHA256=sha(folder/'receipt.json'), manifestSHA256=recipe['manifestSHA256'],
                  captureReceiptSHA256=sha(capture/'receipt.json'), planningReceiptSHA256=sha(plan/'receipt.json'),
                  prefixes=[dict(start=rows[0]['address'], instructions=len(rows)) for rows in inputs],
                  observedRegistryImport=entry, registryImportProvenExecuted=False, commands=[], checks=[],
                  exactCapturedPrefixBytesUsed=True, originalGamePatched=False,
                  nativeGatesOnlyAtUnexecutedFixtureBoundaries=True,
                  unknownCalleeOrAPIResultFabricated=False, actualHelperGlobalInputsNotCaptured=True,
                  helperGlobalValuesVariedOnlyInOwnedFixture=True, actualMXCSRNotCaptured=True,
                  fixtureMXCSRVaried=True, ownedMemoryStackAndPermissionScaffold=True,
                  newInstructionEmitters=False, wholeInitializerOrHelperQualified=False,
                  wholeWindowsOracle=False, gameFrameProduced=False, phoneUsed=False)
    with lane.open('a') as log:
        log.write('\nJSNOW INITIALIZER PREFIXES sole qualification lane '+out.name+'\n')
    def run(command, label):
        cmd = list(map(str, command))
        report['commands'].append(cmd)
        result = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, timeout=180)
        (out/(label+'.stdout')).write_text(result.stdout)
        (out/(label+'.stderr')).write_text(result.stderr)
        assert result.returncode == 0, (label, result.returncode, result.stderr[-3000:])
        return result.stdout
    try:
        for name in sources+headers:
            target = out/'sources'/name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes((frozen/name if name in headers else ROOT/name).read_bytes())
        array = lambda data: '{'+','.join(map(str, data))+'}'
        rows = []
        for n, prefix in enumerate(inputs):
            start = int(prefix[0]['address'], 16)
            code = bytes.fromhex(''.join(row['bytes'] for row in prefix))
            boundary = helper if n == 0 else at
            rows.append('{'+','.join((str(start)+'ULL', str(boundary)+'ULL', str(len(prefix)), str(len(code)),
                        array(code), '{'+','.join(str(int(row['address'], 16)-start) for row in prefix)+'}'))+'}')
        header = ['typedef struct { uint64_t start,boundary; unsigned count,bytes; uint8_t code[96]; unsigned offsets[16]; } CapturedPrefix;',
                  'static const CapturedPrefix prefix_inputs[]={'+','.join(rows)+'};',
                  'static const uint64_t code_pages[]={'+','.join(str(int(p[0]['address'], 16)&~4095)+'ULL' for p in inputs)+'};',
                  'static const uint64_t data_addresses[]={'+','.join(str(v)+'ULL' for v in data_addresses)+'};',
                  'static const uint64_t captured_reg[16]={'+','.join(v+'ULL' for v in snapshot['registers'])+'};',
                  'static const uint8_t captured_xmm[16][16]={'+','.join(array(bytes.fromhex(v)) for v in snapshot['xmm'])+'};',
                  'static const unsigned captured_flags='+str(snapshot['flags'])+';',
                  'static const uint8_t captured_object[]='+array(object_bytes)+';']
        (out/'CapturedInitializerPrefixInputs.h').write_text('\n'.join(header)+'\n')
        prefix = next(text[:BLOCK.search(text).start()] for text in texts if BLOCK.search(text))
        wanted = set().union(*(set(re.findall(r'\b(block_prepared_[0-9a-f]+)\(', bodies[x])) for x in order))
        program = prefix+'\n'+'\n'.join(functions[n] for n in sorted(wanted))+'\n'
        program += 'extern uint64_t captured_prefix_boundary;\nint captured_initializer_prefix_execute(JNPreparedCPU *cpu){\ngoto prepared_dispatch;\nprepared_dispatch:\nif(jn_prepared_has_exited(cpu))return 1;\nif(cpu->ip==captured_prefix_boundary)return jn_prepared_stop(cpu,JN_PREPARED_UNSUPPORTED,cpu->ip);\nswitch(cpu->ip){\n'
        program += ''.join(f'case UINT64_C({0x140000000+x}):goto prepared_{x:x};\n' for x in order)
        program += 'default:return jn_prepared_stop(cpu,JN_PREPARED_UNSUPPORTED,cpu->ip);}\n'
        program += ''.join(f'prepared_{x:x}: {{\nif(cpu->ip==captured_prefix_boundary)return jn_prepared_stop(cpu,JN_PREPARED_UNSUPPORTED,cpu->ip);\n'+bodies[x]+'\n' for x in order)
        program += ''.join(f'prepared_{x:x}: return jn_prepared_stop(cpu,JN_PREPARED_UNSUPPORTED,cpu->ip);\n' for x in sorted(explicit_stops))+'}\n'
        (out/'CapturedInitializerPrefixProgram.c').write_text(program)
        for level in ('O1', 'O3'):
            binary = out/('prefixes-'+level)
            run(['xcrun', 'clang', '-std=c11', '-'+level, '-g', '-mno-red-zone', '-Wall', '-Wextra', '-Werror',
                 '-fsanitize=address,undefined', '-fno-sanitize-recover=all', '-I', out/'sources/jsnow/Windows', '-I', out,
                 out/'CapturedInitializerPrefixProgram.c', out/'sources/Tests/PreparedCapturedInitializerPrefixChecks.c',
                 out/'sources/Tests/PreparedInitializerNative.S', out/'sources/Tests/PreparedVirtualMethodNative.S', '-o', binary], level+'-build')
            result = json.loads(run([binary], level+'-run'))
            assert result == dict(prefixes=2, intelCases=8193, rejections=72, instructions=20,
                                  unknownCalleeOrAPIInvoked=False, gameplay=False)
            report['checks'].append(dict(optimization=level, result=result))
        assert all(sha(ROOT/n) == h for n, h in report['sourceSHA256'].items())
        report['status'] = 'CAPTURED_INITIALIZER_PREFIXES_INTEL_STATE_MEMORY_AND_REJECTIONS_CHECKED_NOT_GAMEPLAY'
    except BaseException as error:
        report['failure'] = type(error).__name__+': '+str(error)
        raise
    finally:
        report['artifactSHA256'] = {str(p.relative_to(out)): sha(p) for p in out.rglob('*') if p.is_file() and p.name != 'receipt.json'}
        (out/'receipt.json').write_text(json.dumps(report, indent=2)+'\n')
        with lane.open('a') as log:
            log.write('JSNOW INITIALIZER PREFIXES DONE '+report['status']+' lane released\n')
    print(json.dumps(dict(status=report['status'], checks=report['checks'])))


if __name__ == '__main__':
    main()
