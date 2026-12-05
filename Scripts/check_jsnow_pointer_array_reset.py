#!/usr/bin/env python3
"""Qualify the captured pointer-array reset's null path and exact word CMP.

Run only in the sole root build lane, after its versioned preparation exists.
This does not run the original-entry guest or complete the truncated source run.
"""
import sys
sys.dont_write_bytecode = True
import argparse
import json
from pathlib import Path
import re
import subprocess

import check_jsnow_constructor_batch_model as core
from compare_jsnow_stable_indexed_progress import sections
from prepare_jsnow_compact_state import BLOCK

ROOT, BASE, read, sha = core.ROOT, core.BASE, core.read, core.sha
BASE_ADDRESS = 0x140000000
START, CMP, NONNULL = 0x746c34, 0x746c49, 0x1324
NULL_HELPERS = {0x1010, 0x101c, 0x1318, 0x131c, 0x131f, 0x1322, 0x1349, 0x134d}
EXPECTED = dict(originalIntelReturnCases=8193, isolatedWordCmpIntelCases=65536,
                boundedNonNullHandoffs=17, checkedRejections=122,
                originalBodyInstructions=28, nullPathInstructions=24, gameplay=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    out = parser.parse_args().output.resolve()
    out.relative_to(BASE)
    folder, parent = BASE/'gta-pointer-array-reset-code-v2', BASE/'gta-object16-code-v1'
    recipe = read(folder/'receipt.json')
    core.verify_files(folder, recipe)
    assert recipe['status'] == 'MATCHED_CURRENT_POINTER_ARRAY_RESET_WITH_EXISTING_EMITTERS_PREPARED_NOT_EXECUTED'
    analysis_path = BASE/'pointer-array-reset-investigation-v1.json'
    analysis = read(analysis_path)
    core.verify_files(BASE, analysis)
    assert recipe['investigationSHA256'] == sha(analysis_path)
    assert analysis['sourceCaptureStatus'] == 'INCOMPLETE' and analysis['sourceTraceTruncated']
    assert not analysis['fullAPITraceQualified'] and not analysis['allPathsQualified']
    assert recipe['sourceForensicCaptureIncomplete'] and not recipe['allNonzeroArrayAndAllocatorPathsQualified']
    manifest, old = read(folder/'prepared/manifest.json'), read(parent/'prepared/manifest.json')
    assert sha(folder/'prepared/manifest.json') == recipe['manifestSHA256']
    assert sha(parent/'prepared/manifest.json') == analysis['manifestSHA256']
    assert recipe['previousPreparationReceiptSHA256'] == sha(parent/'receipt.json') == analysis['preparationReceiptSHA256']
    source_capture = BASE/'gta-object16-startup-v1'
    assert sha(source_capture/'receipt.json') == analysis['captureReceiptSHA256']
    for path in (source_capture/'receipt.json', source_capture/'reentry.stdout', source_capture/'post-stop-responses.jsonl'):
        assert sha(path) == analysis['evidenceSHA256'][str(path.relative_to(ROOT))]
    assert old['inputSHA256'] == manifest['inputSHA256'] == analysis['originalSHA256']
    assert old['decoderSHA256'] == manifest['decoderSHA256'] == analysis['decoderSHA256']
    assert manifest['executionEntryRoots'] == old['executionEntryRoots']
    assert len(manifest['executionCodeWindows']) == len(old['executionCodeWindows'])+1
    assert manifest['executionWindowByteLimit'] == old['executionWindowByteLimit']+108
    assert manifest['sourceSHA256'] == old['sourceSHA256'] and manifest['binaryAssets'] == old['binaryAssets']
    for name in ('offlineCompilerExtension', 'unsignedDiv32Extension'):
        assert manifest[name] == old[name]
    semantic = lambda op: {k: v for k, v in op.items() if k != 'codeWindowSHA256'}
    assert [int(a) for a, op in old['operations'].items() if semantic(op) != semantic(manifest['operations'][a])] == [START]
    body = {v['rva']: v['hex'] for v in analysis['instructions']}
    assert len(body) == 28 and min(body) == START and sum(len(bytes.fromhex(v)) for v in body.values()) == 108
    assert set(map(int, manifest['operations']))-set(map(int, old['operations'])) == set(body)-{START}
    closure = {v['rva']: v['operation'] for v in analysis['existingGuardedHelperClosure']}
    assert len(closure) == 16 and NULL_HELPERS <= set(closure)
    for a, op in closure.items():
        assert op == old['operations'][str(a)] == manifest['operations'][str(a)]
        assert op['guardExpectedBytes'] == op['bytes'] and len(bytes.fromhex(op['bytes'])) == op['length']
    helper_addresses = sorted(a for a in closure if 0x1318 <= a < 0x134e)
    helper_raw = b''.join(bytes.fromhex(closure[a]['bytes']) for a in helper_addresses)
    assert helper_addresses[0] == 0x1318 and len(helper_raw) == 54
    cursor = 0x1318
    for a in helper_addresses:
        assert a == cursor
        cursor += closure[a]['length']
    assert cursor == 0x134e
    selected = dict(body)
    selected.update({a: closure[a]['bytes'] for a in NULL_HELPERS})
    assert len(selected) == 36 and body[CMP] == '663bfa'
    assert manifest['operations'][str(START+44)]['callTarget'] == 0x1010
    assert manifest['operations'][str(START+72)]['callTarget'] == 0x101c
    groups, previous = read(folder/'layout.json')['groups'], read(parent/'layout.json')['groups']
    assert groups[:len(previous)] == previous and len(groups) == len(previous)+1
    owners = {a: g for g, addresses in enumerate(groups) for a in addresses}
    chosen = sorted({owners[a] for a in selected})
    texts = [(folder/'prepared'/f'PreparedGroup-{g}.c').read_text() for g in chosen]
    bodies, functions = {}, {}
    for text in texts:
        bodies.update(sections(text))
        for name, value in core.functions(text).items():
            assert name not in functions or functions[name] == value
            functions[name] = value
    for a, data in selected.items():
        op = manifest['operations'][str(a)]
        assert op['bytes'] == op['guardExpectedBytes'] == data and op.get('control') != 'unsupported'
        assert 'jn_prepared_budget(cpu,1)' in bodies[a] and 'jn_prepared_instruction_guard_expected' in bodies[a]
        destinations = {int(v, 16) for v in re.findall(r'goto prepared_([0-9a-f]+);', bodies[a])}
        assert destinations <= set(selected)|{NONNULL}
    assert 'prepared_1324' in bodies[0x1322]
    frozen = BASE/'gta-object-reset-startup-v1/sources'
    headers = ('jsnow/Windows/PreparedPE.h', 'jsnow/Windows/PreparedFloatingPoint.h', 'jsnow/Windows/PreparedAddressSpace.h')
    assert all(sha(frozen/n) == manifest['sourceSHA256'][n] for n in headers)
    busy = {'clang', 'clang++', 'ld', 'make', 'cmake', 'xcodebuild', 'swiftc', 'swift-frontend', 'owned-startup'}
    assert not any(Path(n.strip()).name in busy for n in subprocess.check_output(['ps', '-Ao', 'comm='], text=True).splitlines())
    out.mkdir(exist_ok=False)
    names = ('Scripts/check_jsnow_pointer_array_reset.py', 'Tests/PreparedPointerArrayResetChecks.c',
             'Tests/PreparedInitializerNative.S', 'Tests/PreparedVirtualMethodNative.S',
             'Scripts/check_jsnow_constructor_batch_model.py', 'Scripts/compare_jsnow_stable_indexed_progress.py',
             'Scripts/prepare_jsnow_compact_state.py')
    route_template = BASE/'leap-year-qualified-v1/DispatchRouting.c'
    report = dict(status='INCOMPLETE', preparationReceiptSHA256=sha(folder/'receipt.json'),
        manifestSHA256=sha(folder/'prepared/manifest.json'), parentManifestSHA256=sha(parent/'prepared/manifest.json'),
        investigationSHA256=sha(analysis_path), sourceCaptureReceiptSHA256=analysis['captureReceiptSHA256'],
        preparationCaptureReceiptSHA256=recipe['captureReceiptSHA256'],
        originalInputSHA256=manifest['inputSHA256'], decoderSHA256=manifest['decoderSHA256'],
        sourceSHA256={n: sha(ROOT/n) for n in names}, frozenHeaderSHA256={n: sha(frozen/n) for n in headers},
        selectedGroupSHA256={str(g): sha(folder/'prepared'/f'PreparedGroup-{g}.c') for g in chosen},
        routingTemplateSHA256=sha(route_template), checks=[], commands=[],
        originalBodyInstructions=28, originalBodyBytes=108, originalHelperBytes=54,
        selectedFixtureOperations=36, originalGamePatched=False, runtimeChanged=False,
        sourceForensicRunRemainsIncomplete=True, sourceForensicTraceTruncationRepaired=False,
        allNonzeroArrayAndAllocatorPathsQualified=False, nonnullHelperBoundary=hex(BASE_ADDRESS+NONNULL),
        nonnullBoundaryIsFixtureScopeNotNewGuestUnsupportedBehavior=True,
        ownedGuardAndStackScaffoldingNotRealCoreQualification=True, callbacksSubstituted=False,
        originalCodeExactAddressHintOnly=True, actualStackAddressRebasedToOwnedStorage=True,
        actualReturnTokenReplacedOnlyInOwnedStack=True, actualMXCSRNotCaptured=True,
        fixtureMXCSRVariedIndependently=True, fullDefinedReturnFlagsComparedIncludingAF=True,
        isolatedWordCmpAllSixArithmeticFlagsCompared=True, gameFrameProduced=False, phoneUsed=False)
    lane = ROOT/'Reports/local/wine-pipeline.log'

    def run(command, label):
        command = list(map(str, command))
        report['commands'].append(command)
        with (out/(label+'.stdout')).open('w') as so, (out/(label+'.stderr')).open('w') as se:
            subprocess.run(command, cwd=ROOT, stdout=so, stderr=se, check=True, timeout=180)
        return (out/(label+'.stdout')).read_text()

    with lane.open('a') as log:
        log.write('\nJSNOW POINTER ARRAY RESET sole qualification lane '+out.name+'\n')
    try:
        for n in names+headers:
            src = frozen/n if n in headers else ROOT/n
            target = out/'sources'/n
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(src.read_bytes())
        byte_array = lambda value: '{'+','.join(map(str, bytes.fromhex(value)))+'}'
        snapshot = analysis['finalCPUSnapshot']
        stack = snapshot['stackMemory']
        assert stack['readable'] and len(bytes.fromhex(stack['hex'])) == stack['bytes'] == 312
        stack_offset = int(snapshot['registers'][4], 16)-int(stack['address'], 16)
        assert stack_offset == 64 and int.from_bytes(bytes.fromhex(stack['hex'])[stack_offset:stack_offset+8], 'little') == int(analysis['actualReturnToken'], 16)
        globals_ = {int(v['address'], 16): v['hex'] for v in analysis['currentPairedGlobals']}
        assert globals_ == {0x142e7e488: '00'*8, 0x142e7e490: '00'*4, 0x142e7819d: '00'}
        old_prefix = old['operations'][str(START)]['bytes']
        assert old_prefix and old_prefix[:2] != analysis['hex'][:2]
        h = ['static const uint8_t original_code[]='+byte_array(analysis['hex'])+';',
             'static const uint8_t original_mapped_prefix[]='+byte_array(old_prefix)+';',
             'static const uint8_t helper_code[]='+byte_array(helper_raw.hex())+';',
             'static const uint8_t loop_thunk[]='+byte_array(closure[0x1010]['bytes'])+';',
             'static const uint8_t footer_thunk[]='+byte_array(closure[0x101c]['bytes'])+';',
             'static const uint64_t captured_reg[16]={'+','.join(v+'ULL' for v in snapshot['registers'])+'};',
             'static const uint32_t captured_flags='+str(snapshot['flags'])+';',
             'static const uint8_t captured_xmm[16][16]={'+','.join(byte_array(v) for v in snapshot['xmm'])+'};',
             'static const uint8_t captured_stack[]='+byte_array(stack['hex'])+';',
             'static const unsigned captured_stack_offset='+str(stack_offset)+';',
             'static const uint64_t captured_return='+analysis['actualReturnToken']+'ULL;']
        for label, address in (('pointer', 0x142e7e488), ('count', 0x142e7e490), ('flag', 0x142e7819d)):
            h.append('static const uint8_t captured_'+label+'[]='+byte_array(globals_[address])+';')
        (out/'CapturedPointerArrayResetInputs.h').write_text('\n'.join(h)+'\n')
        prefix = next(text[:BLOCK.search(text).start()] for text in texts if BLOCK.search(text))
        wanted = set().union(*(set(re.findall(r'\b(block_prepared_[0-9a-f]+)\(', bodies[a])) for a in selected))
        program = prefix+'\n'+'\n'.join(functions[n] for n in sorted(wanted))+'\n'
        program += 'int captured_pointer_array_reset_execute(JNPreparedCPU *cpu){\ngoto prepared_dispatch;\nprepared_dispatch:\nif(jn_prepared_has_exited(cpu))return 1;switch(cpu->ip){\n'
        program += ''.join(f'case UINT64_C({BASE_ADDRESS+a}):goto prepared_{a:x};\n' for a in sorted(selected))
        program += f'case UINT64_C({BASE_ADDRESS+NONNULL}):return 2;\n'
        program += 'default:return jn_prepared_stop(cpu,JN_PREPARED_UNSUPPORTED,cpu->ip);}\n'
        program += ''.join(f'prepared_{a:x}: {{\n'+bodies[a]+'\n' for a in sorted(selected))
        program += 'prepared_1324: return 2;\n}\n'
        # The exact scalar operation and guard are retained. Only its following
        # branch is an observation boundary for this one-instruction experiment.
        assert {int(v, 16) for v in re.findall(r'goto prepared_([0-9a-f]+);', bodies[CMP])} <= {CMP+3}
        program += 'int captured_pointer_array_reset_cmp_execute(JNPreparedCPU *cpu){\n'
        program += f'if(cpu->ip!=UINT64_C({BASE_ADDRESS+CMP}))return jn_prepared_stop(cpu,JN_PREPARED_UNSUPPORTED,cpu->ip);\ngoto prepared_{CMP:x};\n'
        program += f'prepared_{CMP:x}: {{\n'+bodies[CMP]+f'\nprepared_{CMP+3:x}:return 1;\n}}\n'
        source = out/'CapturedPointerArrayResetProgram.c'
        source.write_text(program)
        routing = route_template.read_text()
        routing, count = re.subn(r'int prepared_group_\d+\(JNPreparedCPU \*cpu\)\{return group\(cpu,\d+\);\}\n', '', routing)
        template_receipt = read(BASE/'leap-year-qualified-v1/receipt.json')
        assert count == template_receipt['checks'][0]['routing']['groups']
        index = routing.index('static const uint64_t targets[]=')
        routing = routing[:index]+''.join(f'int prepared_group_{g}(JNPreparedCPU *cpu){{return group(cpu,{g});}}\n' for g in range(len(groups)))+routing[index:]
        order = sorted(owners)
        for pattern, value in (
            (r'static const uint64_t targets\[\]=\{[^}]+\};', 'static const uint64_t targets[]={'+','.join(str(a+BASE_ADDRESS)+'ULL' for a in order)+'};'),
            (r'static const unsigned expected\[\]=\{[^}]+\};', 'static const unsigned expected[]={'+','.join(str(owners[a]) for a in order)+'};')):
            routing, count = re.subn(pattern, value, routing)
            assert count == 1
        routing, count = re.subn(r'groups\\":\d+', lambda m: 'groups\\":'+str(len(groups)), routing)
        assert count == 1
        route = out/'DispatchRouting.c'
        route.write_text(routing)
        for level in ('O1', 'O3'):
            flags = ['xcrun', 'clang', '-std=c11', '-'+level, '-g', '-mno-red-zone', '-Wall', '-Wextra', '-Werror',
                     '-fsanitize=address,undefined', '-fno-sanitize-recover=all', '-I', out/'sources/jsnow/Windows', '-I', out]
            binary = out/('functional-'+level)
            run([*flags, source, out/'sources/Tests/PreparedPointerArrayResetChecks.c',
                 out/'sources/Tests/PreparedInitializerNative.S', out/'sources/Tests/PreparedVirtualMethodNative.S', '-o', binary], level+'-build')
            functional = json.loads(run([binary], level+'-run'))
            assert functional == EXPECTED
            binary = out/('routes-'+level)
            run([*flags, folder/'prepared/PreparedEntry.c', route, '-o', binary], level+'-routes-build')
            routes = json.loads(run([binary], level+'-routes-run'))
            assert routes == dict(routeCases=len(order)+15, groups=len(groups), ownedStubsOnly=True)
            report['checks'].append(dict(optimization=level, functional=functional, routing=routes))
        sdk = run(['xcrun', '--sdk', 'iphoneos', '--show-sdk-path'], 'sdk').strip()
        for group in recipe['changedPriorGroups']+recipe['newGroups']:
            run(['xcrun', 'clang', '-std=c11', '-O2', '-Wall', '-Wextra', '-Werror', '-target', 'arm64-apple-ios18.0',
                 '-isysroot', sdk, '-I', out/'sources/jsnow/Windows', '-c', folder/'prepared'/f'PreparedGroup-{group}.c',
                 '-o', out/f'pointer-array-reset-{group}-arm64.o'], 'arm64-'+str(group))
        assert all(sha(ROOT/n) == digest for n, digest in report['sourceSHA256'].items())
        assert all(sha(folder/'prepared'/f'PreparedGroup-{g}.c') == digest for g, digest in report['selectedGroupSHA256'].items())
        report.update(status='CURRENT_POINTER_ARRAY_RESET_NULL_PATH_WORD_CMP_ROUTING_AND_ARM64_QUALIFIED_NOT_GAMEPLAY', arm64CompilationOnly=True)
    except BaseException as error:
        report['failure'] = type(error).__name__+': '+str(error)
        raise
    finally:
        report['artifactSHA256'] = {str(p.relative_to(out)): sha(p) for p in out.rglob('*') if p.is_file() and p.name != 'receipt.json'}
        (out/'receipt.json').write_text(json.dumps(report, indent=2)+'\n')
        with lane.open('a') as log:
            log.write('JSNOW POINTER ARRAY RESET DONE '+report['status']+' lane released\n')
    print(json.dumps({k: report[k] for k in ('status', 'checks')}))


if __name__ == '__main__':
    main()
