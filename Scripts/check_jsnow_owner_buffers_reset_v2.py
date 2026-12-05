#!/usr/bin/env python3
"""Qualify captured helpers and an explicitly substituted caller ABI contract.

Run in the sole root build lane. This never runs original-entry GTA. The caller
experiment supplies owned memory-preserving callee resumes, not real fill/TLS/
allocator semantics; the two captured helpers have separate raw Intel checks.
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
IMAGE, START, FLOAT, LOOP = 0x140000000, 0x777bd4, 0x1615c88, 0x777710
EXPECTED = dict(ownedCallerABIIntelCases=4097, capturedFloatHelperIntelCases=8192,
    capturedLoopHelperIntelCases=2048, isolatedWordMovIntelCases=65536,
    checkedScaffoldRejections=261, realCalleesQualifiedBySubstitutes=False, gameplay=False)
STATUS = 'CURRENT_OWNER_BUFFERS_RESET_CALLER_CONTRACT_AND_HELPER_INTEL_ROUTING_ARM64_QUALIFIED_NOT_GAMEPLAY'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    out = parser.parse_args().output.resolve()
    out.relative_to(BASE)
    folder, parent = BASE/'gta-owner-buffers-reset-code-v1', BASE/'gta-pointer-array-reset-code-v2'
    recipe = read(folder/'receipt.json')
    core.verify_files(folder, recipe)
    assert recipe['status'] == 'MATCHED_CURRENT_OWNER_BUFFERS_RESET_CALLER_AND_TWO_HELPERS_WITH_EXISTING_EMITTERS_PREPARED_NOT_EXECUTED'
    analysis_path = BASE/'owner-buffers-reset-investigation-v2.json'
    analysis = read(analysis_path)
    core.verify_files(BASE, analysis)
    assert analysis['status'] == 'PAIRED_REACHED_OWNER_BUFFERS_RESET_INSPECTED_NOT_PREPARED_OR_EXECUTED'
    assert recipe['investigationSHA256'] == sha(analysis_path)
    assert not recipe['capturedLiteralValueKnown'] and not recipe['literalConstantFolded']
    assert not recipe['allCalledHelperSemanticsQualified'] and not recipe['realCalleeModelsAdded']
    requirements = {int(v['address'], 16): v for v in analysis['currentDataRequirements']}
    assert requirements[0x141e751d0]['currentBitsKnown'] is False
    assert requirements[0x300002f490]['payloadCaptured'] is False
    assert requirements[0x142592280]['fullContentsCaptured'] is False
    failed = analysis['previousFailedInvestigation']
    assert not failed['failedReceiptModified']
    for name in (failed['path'], failed['retainedSource']):
        assert sha(ROOT/name) == analysis['evidenceSHA256'][name]
    manifest, old = read(folder/'prepared/manifest.json'), read(parent/'prepared/manifest.json')
    assert sha(folder/'prepared/manifest.json') == recipe['manifestSHA256']
    assert sha(parent/'prepared/manifest.json') == analysis['manifestSHA256']
    assert recipe['previousPreparationReceiptSHA256'] == sha(parent/'receipt.json') == analysis['preparationReceiptSHA256']
    assert manifest['inputSHA256'] == old['inputSHA256'] == analysis['originalSHA256']
    assert manifest['decoderSHA256'] == old['decoderSHA256'] == analysis['decoderSHA256']
    assert manifest['sourceSHA256'] == old['sourceSHA256'] and manifest['binaryAssets'] == old['binaryAssets']
    assert manifest['executionEntryRoots'] == old['executionEntryRoots']
    assert len(manifest['executionCodeWindows']) == len(old['executionCodeWindows'])+3
    assert manifest['executionWindowByteLimit'] == old['executionWindowByteLimit']+246
    for field in ('offlineCompilerExtension', 'unsignedDiv32Extension'):
        assert manifest[field] == old[field]
    semantic = lambda op: {k: v for k, v in op.items() if k != 'codeWindowSHA256'}
    assert [int(a) for a, op in old['operations'].items() if semantic(op) != semantic(manifest['operations'][a])] == [START]
    helpers = {int(v['address'], 16)-IMAGE: v for v in analysis['capturedHelperCandidates']}
    assert set(helpers) == {FLOAT, LOOP}
    selected = {v['rva']: v['hex'] for v in analysis['instructions']}
    assert len(selected) == 38
    for helper in helpers.values():
        assert not helper['unknownInstructions'] and not helper['nativeQualified']
        selected.update({v['rva']: v['hex'] for v in helper['instructions']})
    assert len(selected) == 54 and sum(len(bytes.fromhex(v)) for v in selected.values()) == 246
    assert set(map(int, manifest['operations']))-set(map(int, old['operations'])) == set(selected)-{START}
    assert selected[START+49] == '6689b984000000' and selected[START+117] == '6689bb94000000'
    assert selected[LOOP+34] == 'f3c3'
    call_edges = {int(v['address'], 16)-IMAGE: int(v['target'], 16)-IMAGE for v in analysis['directCalls']}
    assert call_edges == {START+69: 0x17fa3d0, START+81: FLOAT, START+137: 0x17fa3d0, START+142: 0x746c34, START+154: LOOP}
    for at, target in call_edges.items():
        assert manifest['operations'][str(at)]['callTarget'] == target
    movnti = manifest['operations'][str(0x17fa4a0)]
    assert movnti == old['operations'][str(0x17fa4a0)]
    assert movnti['control'] == 'unsupported' and movnti['bytes'] == movnti['guardExpectedBytes'] == '480fc311'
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
    for address, data in selected.items():
        op = manifest['operations'][str(address)]
        assert op['bytes'] == op['guardExpectedBytes'] == data and op.get('control') != 'unsupported'
        assert 'jn_prepared_budget(cpu,1)' in bodies[address] and 'jn_prepared_instruction_guard_expected' in bodies[address]
        assert {int(v, 16) for v in re.findall(r'goto prepared_([0-9a-f]+);', bodies[address])} <= set(selected)
    literal_read = f'jn_prepared_memory(cpu,UINT64_C(8779072)+UINT64_C({IMAGE+FLOAT})+8,4,0)'
    assert literal_read in bodies[FLOAT] and 'memmove(cpu->xmm[0],operand,4)' in bodies[FLOAT]
    assert 'memset(cpu->xmm[0]+4,0,12)' in bodies[FLOAT]
    frozen = BASE/'gta-object-reset-startup-v1/sources'
    headers = ('jsnow/Windows/PreparedPE.h', 'jsnow/Windows/PreparedFloatingPoint.h', 'jsnow/Windows/PreparedAddressSpace.h')
    assert all(sha(frozen/n) == manifest['sourceSHA256'][n] for n in headers)
    busy = {'clang', 'clang++', 'ld', 'make', 'cmake', 'xcodebuild', 'swiftc', 'swift-frontend', 'owned-startup'}
    assert not any(Path(v.strip()).name in busy for v in subprocess.check_output(['ps', '-Ao', 'comm='], text=True).splitlines())
    out.mkdir(exist_ok=False)
    names = ('Scripts/check_jsnow_owner_buffers_reset_v2.py', 'Tests/PreparedOwnerBuffersResetChecks.c',
        'Tests/PreparedInitializerNative.S', 'Tests/PreparedVirtualMethodNative.S',
        'Scripts/check_jsnow_constructor_batch_model.py', 'Scripts/compare_jsnow_stable_indexed_progress.py', 'Scripts/prepare_jsnow_compact_state.py')
    route_template = BASE/'leap-year-qualified-v1/DispatchRouting.c'
    failed_qualification=BASE/'owner-buffers-reset-qualified-v1/receipt.json'
    previous=read(failed_qualification);core.verify_files(failed_qualification.parent,previous)
    assert previous['status']=='INCOMPLETE' and 'SIGABRT' in previous['failure']
    report = dict(previousFailedQualificationSHA256=sha(failed_qualification),
        failedQualificationPreserved=True, fixtureWrapperOnlyCorrection=True,
        directLocalCallEntriesUseSameOwnedContractGate=True,
        originalBodiesGuardsBudgetsAndAssertionsUnchanged=True,
        status='INCOMPLETE', preparationReceiptSHA256=sha(folder/'receipt.json'),
        manifestSHA256=sha(folder/'prepared/manifest.json'), investigationSHA256=sha(analysis_path),
        captureReceiptSHA256=recipe['captureReceiptSHA256'], failedForensicInvestigationRetained=failed,
        sourceSHA256={n: sha(ROOT/n) for n in names}, frozenHeaderSHA256={n: sha(frozen/n) for n in headers},
        selectedGroupSHA256={str(g): sha(folder/'prepared'/f'PreparedGroup-{g}.c') for g in chosen},
        routingTemplateSHA256=sha(route_template), checks=[], commands=[], originalCallerBytes=176,
        originalCallerInstructions=38, pairedHelperBytes=70, pairedHelperStaticInstructions=16,
        callerProofScope='Owned memory-preserving callee contract; original CALL capture and owned host resume',
        callerRealCalleeBehaviorQualified=False, fillBehaviorQualified=False, realCalleeModelsAdded=False,
        callerPhaseOwnsSubstituteCopiesAtFourTargets=True, originalCallerUnpatched=True,
        nativeTargetIdentityDerivedFromUnmodifiedDirectCallAndReturnToken=True,
        rawHelperIntelChecksAreSeparateFromSubstitutedCallerPhase=True,
        actualLiteralBitsKnown=False, literalConstantFolded=False, ownedLiteralPatternsOnly=True,
        actualHeapPayloadCaptured=False, actualStaticBufferFullContentsCaptured=False,
        capturedRegisterSeedUsesOwnedStackOwnerAndHeapRebase=True,
        ownedStackAndGuardScaffoldingNotRealCoreQualification=True, actualMXCSRNotCaptured=True,
        MXCSRVariedIndependently=True, undefinedAFExcludedOnlyWhereArchitectureLeavesItUndefined=True,
        movntiStillUnsupported=hex(IMAGE+0x17fa4a0), runtimeChanged=False,
        originalGamePatched=False, gameFrameProduced=False, phoneUsed=False)
    lane = ROOT/'Reports/local/wine-pipeline.log'

    def run(command, label):
        command = list(map(str, command))
        report['commands'].append(command)
        with (out/(label+'.stdout')).open('w') as so, (out/(label+'.stderr')).open('w') as se:
            subprocess.run(command, cwd=ROOT, stdout=so, stderr=se, check=True, timeout=180)
        return (out/(label+'.stdout')).read_text()

    with lane.open('a') as log:
        log.write('\nJSNOW OWNER BUFFERS RESET sole qualification lane '+out.name+'\n')
    try:
        for n in names+headers:
            src = frozen/n if n in headers else ROOT/n
            destination = out/'sources'/n
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(src.read_bytes())
        byte_array = lambda value: '{'+','.join(map(str, bytes.fromhex(value)))+'}'
        snapshot = analysis['finalCPUSnapshot']
        owner = analysis['currentPairedObject']
        assert owner['bytes'] == 768 and len(bytes.fromhex(owner['hex'])) == 768
        header = ['static const uint8_t original_code[]='+byte_array(analysis['hex'])+';',
            'static const uint8_t float_code[]='+byte_array(helpers[FLOAT]['hex'])+';',
            'static const uint8_t loop_code[]='+byte_array(helpers[LOOP]['hex'])+';',
            'static const uint8_t captured_owner[]='+byte_array(owner['hex'])+';',
            'static const uint64_t captured_reg[16]={'+','.join(v+'ULL' for v in snapshot['registers'])+'};',
            'static const uint32_t captured_flags='+str(snapshot['flags'])+';',
            'static const uint8_t captured_xmm[16][16]={'+','.join(byte_array(v) for v in snapshot['xmm'])+'};']
        (out/'CapturedOwnerBuffersResetInputs.h').write_text('\n'.join(header)+'\n')
        prefix = next(text[:BLOCK.search(text).start()] for text in texts if BLOCK.search(text))
        wanted = set().union(*(set(re.findall(r'\b(block_prepared_[0-9a-f]+)\(', bodies[a])) for a in selected))
        program = prefix+'\n'+'\n'.join(functions[n] for n in sorted(wanted))+'\n'
        program += 'int captured_owner_model_pending(JNPreparedCPU *);\nint captured_owner_buffers_reset_execute(JNPreparedCPU *cpu){\ngoto prepared_dispatch;\nprepared_dispatch:\nif(jn_prepared_has_exited(cpu))return 1;\nif(captured_owner_model_pending(cpu))return 2;\nswitch(cpu->ip){\n'
        program += ''.join(f'case UINT64_C({IMAGE+a}):goto prepared_{a:x};\n' for a in sorted(selected))
        program += 'default:return jn_prepared_stop(cpu,JN_PREPARED_UNSUPPORTED,cpu->ip);}\n'
        # The production same-group CALL may jump straight to a callee label.
        # Test-only contract routing must cover those entries too. The actual
        # generated bodies, guards, budgets and real GTA program remain unchanged.
        program += ''.join(f'prepared_{a:x}: {{\n'+
            ('if(captured_owner_model_pending(cpu))return 2;\n' if a in (FLOAT,LOOP) else '')+
            bodies[a]+'\n' for a in sorted(selected))+'}\n'
        program += 'int captured_owner_buffers_reset_word_execute(JNPreparedCPU *cpu,unsigned which){\n'
        for which, address in enumerate((START+49, START+117)):
            program += f'if(which=={which}&&cpu->ip==UINT64_C({IMAGE+address}))goto prepared_{address:x};\n'
        program += 'return jn_prepared_stop(cpu,JN_PREPARED_UNSUPPORTED,cpu->ip);\n'
        for address, following in ((START+49, START+56), (START+117, START+124)):
            assert {int(v, 16) for v in re.findall(r'goto prepared_([0-9a-f]+);', bodies[address])} <= {following}
            program += f'prepared_{address:x}: {{\n'+bodies[address]+f'\nprepared_{following:x}:return 1;\n'
        program += '}\n'
        source = out/'CapturedOwnerBuffersResetProgram.c'
        source.write_text(program)
        routing = route_template.read_text()
        routing, count = re.subn(r'int prepared_group_\d+\(JNPreparedCPU \*cpu\)\{return group\(cpu,\d+\);\}\n', '', routing)
        assert count == read(BASE/'leap-year-qualified-v1/receipt.json')['checks'][0]['routing']['groups']
        index = routing.index('static const uint64_t targets[]=')
        routing = routing[:index]+''.join(f'int prepared_group_{g}(JNPreparedCPU *cpu){{return group(cpu,{g});}}\n' for g in range(len(groups)))+routing[index:]
        order = sorted(owners)
        for pattern, value in (
            (r'static const uint64_t targets\[\]=\{[^}]+\};', 'static const uint64_t targets[]={'+','.join(str(a+IMAGE)+'ULL' for a in order)+'};'),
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
            run([*flags, source, out/'sources/Tests/PreparedOwnerBuffersResetChecks.c', out/'sources/Tests/PreparedInitializerNative.S',
                 out/'sources/Tests/PreparedVirtualMethodNative.S', '-o', binary], level+'-build')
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
                '-o', out/f'owner-buffers-reset-{group}-arm64.o'], 'arm64-'+str(group))
        assert all(sha(ROOT/n) == digest for n, digest in report['sourceSHA256'].items())
        assert all(sha(folder/'prepared'/f'PreparedGroup-{g}.c') == digest for g, digest in report['selectedGroupSHA256'].items())
        report.update(status=STATUS, arm64CompilationOnly=True)
    except BaseException as error:
        report['failure'] = type(error).__name__+': '+str(error)
        raise
    finally:
        report['artifactSHA256'] = {str(p.relative_to(out)): sha(p) for p in out.rglob('*') if p.is_file() and p.name != 'receipt.json'}
        (out/'receipt.json').write_text(json.dumps(report, indent=2)+'\n')
        with lane.open('a') as log:
            log.write('JSNOW OWNER BUFFERS RESET DONE '+report['status']+' lane released\n')
    print(json.dumps({k: report[k] for k in ('status', 'checks')}))


if __name__ == '__main__':
    main()
