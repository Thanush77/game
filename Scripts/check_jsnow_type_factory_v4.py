#!/usr/bin/env python3
"""Qualify the captured zero-selector factory/constructor/float chain.

Run only in the sole root build lane, after its versioned preparation exists.
This does not run the original-entry guest or qualify other selectors or unknown callbacks.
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
START, ALLOC = 0x7d5bdc, 0x1000
EXPECTED = dict(zeroSelectorCompoundIntelCases=2049, ownedAllocationFailureIntelCases=128,
                allocationHandoffIntelCases=576, invalidSelectorIntelCases=256,
                isolatedRejections=504, allocatorIsOwnedFixtureContractOnly=True, gameplay=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    out = parser.parse_args().output.resolve()
    out.relative_to(BASE)
    folder,parent=BASE/'gta-type-factory-code-v2',BASE/'gta-nullable-slot-reset-code-v1'
    recipe=read(folder/'receipt.json');core.verify_files(folder,recipe)
    assert recipe['status']=='MATCHED_CURRENT_TYPE_FACTORY_AND_LOCAL_HELPERS_WITH_EXISTING_EMITTERS_PREPARED_NOT_EXECUTED'
    analysis_path=BASE/'type-factory-investigation-v1.json';analysis=read(analysis_path);core.verify_files(BASE,analysis)
    for name,digest in analysis['evidenceSHA256'].items():assert sha(ROOT/name)==digest
    assert recipe['investigationSHA256']==sha(analysis_path)
    assert not recipe['sourceForensicCaptureIncomplete'] and not recipe['offSelectorConstructorsAndCallbacksQualified']
    manifest,old=read(folder/'prepared/manifest.json'),read(parent/'prepared/manifest.json')
    assert sha(folder/'prepared/manifest.json')==recipe['manifestSHA256']
    assert sha(parent/'prepared/manifest.json')==analysis['manifestSHA256']
    assert recipe['previousPreparationReceiptSHA256']==sha(parent/'receipt.json')==analysis['preparationReceiptSHA256']
    source_capture=BASE/'gta-nullable-slot-reset-startup-v2'
    assert sha(source_capture/'receipt.json')==analysis['captureReceiptSHA256']==recipe['captureReceiptSHA256']
    assert old['inputSHA256']==manifest['inputSHA256']==analysis['originalSHA256']
    assert old['decoderSHA256']==manifest['decoderSHA256']==analysis['decoderSHA256']
    assert manifest['executionEntryRoots']==old['executionEntryRoots']
    assert len(manifest['executionCodeWindows'])==len(old['executionCodeWindows'])+3
    assert manifest['executionWindowByteLimit']==old['executionWindowByteLimit']+508
    assert manifest['sourceSHA256']==old['sourceSHA256'] and manifest['binaryAssets']==old['binaryAssets']
    for name in ('offlineCompilerExtension','unsignedDiv32Extension'):assert manifest[name]==old[name]
    semantic=lambda op:{k:v for k,v in op.items()if k!='codeWindowSHA256'}
    assert [int(a)for a,op in old['operations'].items()if semantic(op)!=semantic(manifest['operations'][a])]==[START]
    selected={v['rva']:v['hex']for body in analysis['bodies']for v in body['instructions']}
    unknown=set(analysis['newPotentialUnsupportedCallTargets'])
    assert len(selected)==163 and len(unknown)==10
    assert set(map(int,manifest['operations']))-set(map(int,old['operations']))==(set(selected)-{START})|unknown
    assert recipe['offlinePreparationScope']['keptInstructions']==len(manifest['operations'])
    assert recipe['offlinePreparationScope']['explicitNewScopeStops']==sorted(unknown)
    for at in unknown:
        op=manifest['operations'][str(at)]
        assert op['control']=='unsupported' and op['successors']==[] and op['preparationScopeStop']
    from jsnow_preparation_scope import restrict
    tiny={1:dict(opcode=1,bytes='01',guardExpectedBytes='01',successors=[2]),2:dict(opcode=2,bytes='02',guardExpectedBytes='02',successors=[3]),3:dict(opcode=3,bytes='03',guardExpectedBytes='03',successors=[4]),4:dict(opcode=4,bytes='04',guardExpectedBytes='04',successors=[])}
    previous_tiny={1:tiny[1]};restricted,scope=restrict(tiny,previous_tiny,{2},{3})
    assert set(restricted)=={1,2,3}and restricted[3]['bytes']=='03'and restricted[3]['successors']==[]and restricted[3]['control']=='unsupported'
    import copy
    scope_rejected=[]
    for case in range(5):
        candidate=copy.deepcopy(tiny);blocked={3}
        if case==0:blocked={1}
        elif case==1:del candidate[2]
        elif case==2:candidate[1]['bytes']='aa'
        elif case==3:candidate[2]['successors']=[4]
        else:candidate[2]['guardExpectedBytes']='ff'
        try:restrict(candidate,previous_tiny,{2},blocked)
        except ValueError:scope_rejected.append(case)
        else:raise AssertionError('unclosed/changed scope admitted')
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
        assert destinations <= set(selected)|unknown|{ALLOC}
    frozen = BASE/'gta-object-reset-startup-v1/sources'
    headers = ('jsnow/Windows/PreparedPE.h', 'jsnow/Windows/PreparedFloatingPoint.h', 'jsnow/Windows/PreparedAddressSpace.h')
    assert all(sha(frozen/n) == manifest['sourceSHA256'][n] for n in headers)
    busy = {'clang', 'clang++', 'ld', 'make', 'cmake', 'xcodebuild', 'swiftc', 'swift-frontend', 'owned-startup'}
    assert not any(Path(n.strip()).name in busy for n in subprocess.check_output(['ps', '-Ao', 'comm='], text=True).splitlines())
    out.mkdir(exist_ok=False)
    names = ('Scripts/check_jsnow_type_factory_v4.py', 'Tests/PreparedTypeFactoryChecks_v3.c',
             'Tests/PreparedInitializerNative.S', 'Tests/PreparedVirtualMethodNative.S',
             'Scripts/check_jsnow_constructor_batch_model.py', 'Scripts/compare_jsnow_stable_indexed_progress.py',
             'Scripts/prepare_jsnow_compact_state.py','Scripts/jsnow_preparation_scope.py')
    route_template = BASE/'leap-year-qualified-v1/DispatchRouting.c'
    report = dict(status='INCOMPLETE', preparationReceiptSHA256=sha(folder/'receipt.json'),
        manifestSHA256=sha(folder/'prepared/manifest.json'), parentManifestSHA256=sha(parent/'prepared/manifest.json'),
        investigationSHA256=sha(analysis_path), sourceCaptureReceiptSHA256=analysis['captureReceiptSHA256'],
        preparationCaptureReceiptSHA256=recipe['captureReceiptSHA256'],
        originalInputSHA256=manifest['inputSHA256'], decoderSHA256=manifest['decoderSHA256'],
        correctedInvalidPathInventorySHA256=sha(BASE/'type-factory-invalid-path-inventory-v1.json'),
        independentlyQualifiedInvalidPathInventorySHA256=sha(BASE/'type-factory-invalid-path-inventory-qualified-v2.json'),
        previousTeardownFailureReceiptSHA256=sha(BASE/'type-factory-qualified-v3/receipt.json'),
        teardownByteChecksBeforeUnmappingSharedCodePage=True,
        previousFailedQualificationSHA256=sha(BASE/'type-factory-qualified-v2/receipt.json'),
        sourceSHA256={n: sha(ROOT/n) for n in names}, frozenHeaderSHA256={n: sha(frozen/n) for n in headers},
        selectedGroupSHA256={str(g): sha(folder/'prepared'/f'PreparedGroup-{g}.c') for g in chosen},
        routingTemplateSHA256=sha(route_template), checks=[], commands=[],
        selectedBodyInstructions=163, selectedOriginalBytes=591,
        selectedFixtureOperations=163, originalGamePatched=False, runtimeChanged=False,
        sourceForensicRunComplete=True, scopeRestrictionRejectedControls=scope_rejected,
        unqualifiedSelectorAndCallbackBehaviorQualified=False, allocatorFixtureBoundary=hex(BASE_ADDRESS+ALLOC),
        allocationBoundaryIsFixtureScopeNotNewGuestUnsupportedBehavior=True,
        ownedGuardAndStackScaffoldingNotRealCoreQualification=True, allocatorReplacedByExplicitOwnedContractInFixtureOnly=True, realAllocatorQualifiedBySubstitute=False,
        originalCodeExactAddressHintOnly=True, actualStackAddressRebasedToOwnedStorage=True,
        actualReturnTokenReplacedOnlyInOwnedStack=True, actualMXCSRNotCaptured=True,
        fixtureMXCSRVariedIndependently=True, fullDefinedReturnFlagsComparedIncludingAF=True,
        originalCompoundBodiesUnpatched=True, dynamicLiteralsAreOwnedVariedInputsNotActualGameValues=True, gameFrameProduced=False, phoneUsed=False)
    lane = ROOT/'Reports/local/wine-pipeline.log'

    def run(command, label):
        command = list(map(str, command))
        report['commands'].append(command)
        with (out/(label+'.stdout')).open('w') as so, (out/(label+'.stderr')).open('w') as se:
            subprocess.run(command, cwd=ROOT, stdout=so, stderr=se, check=True, timeout=180)
        return (out/(label+'.stdout')).read_text()

    with lane.open('a') as log:
        log.write('\nJSNOW TYPE FACTORY sole qualification lane '+out.name+'\n')
    try:
        for n in names+headers:
            src = frozen/n if n in headers else ROOT/n
            target = out/'sources'/n
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(src.read_bytes())
        byte_array = lambda value: '{'+','.join(map(str, bytes.fromhex(value)))+'}'
        snapshot = analysis['finalCPUSnapshot']
        stack = snapshot['stackMemory']
        assert stack['readable'] and len(bytes.fromhex(stack['hex']))==stack['bytes']==312
        assert int(snapshot['registers'][4],16)-int(stack['address'],16)==64
        h=[]
        for i,body in enumerate(analysis['bodies']):h.append('static const uint8_t captured_code_'+str(i)+'[]='+byte_array(body['hex'])+';')
        h.append('static const struct {uint64_t address;unsigned bytes;const uint8_t *raw;} captured_segments[]={'+','.join('{'+body['address']+'ULL,'+str(body['bytes'])+',captured_code_'+str(i)+'}'for i,body in enumerate(analysis['bodies']))+'};')
        h.append('static const uint64_t captured_rvas[]={'+','.join(str(a+BASE_ADDRESS)+'ULL'for a in sorted(selected))+'};')
        returns=sorted({BASE_ADDRESS+i['rva']+len(bytes.fromhex(i['hex']))for body in analysis['bodies']for i in body['instructions']if i.get('control')=='call'})
        h.append('static const uint64_t captured_returns[]={'+','.join(str(a)+'ULL'for a in returns)+'};')
        h += ['static const uint64_t captured_reg[16]={'+','.join(v+'ULL'for v in snapshot['registers'])+'};',
              'static const uint8_t captured_xmm[16][16]={'+','.join(byte_array(v)for v in snapshot['xmm'])+'};',
              'static const uint32_t captured_flags='+str(snapshot['flags'])+';']
        (out/'CapturedTypeFactoryInputs.h').write_text('\n'.join(h)+'\n')
        prefix = next(text[:BLOCK.search(text).start()] for text in texts if BLOCK.search(text))
        wanted = set().union(*(set(re.findall(r'\b(block_prepared_[0-9a-f]+)\(', bodies[a])) for a in selected))
        program = prefix+'\n'+'\n'.join(functions[n] for n in sorted(wanted))+'\n'
        program += 'int captured_type_factory_execute(JNPreparedCPU *cpu){\ngoto prepared_dispatch;\nprepared_dispatch:\nif(jn_prepared_has_exited(cpu))return 1;switch(cpu->ip){\n'
        program += ''.join(f'case UINT64_C({BASE_ADDRESS+a}):goto prepared_{a:x};\n'for a in sorted(set(selected)|unknown|{ALLOC}))
        program += 'default:return jn_prepared_stop(cpu,JN_PREPARED_UNSUPPORTED,cpu->ip); }\n'
        program += ''.join(f'prepared_{a:x}: {{\n'+bodies[a]+'\n'for a in sorted(selected))
        program += 'prepared_1000: return 2;\n'
        program += ''.join(f'prepared_{a:x}: return jn_prepared_stop(cpu,JN_PREPARED_UNSUPPORTED,cpu->ip);\n'for a in sorted(unknown))
        program += '}\n'
        source=out/'CapturedTypeFactoryProgram.c';source.write_text(program)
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
            run([*flags, source, out/'sources/Tests/PreparedTypeFactoryChecks_v3.c',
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
                 '-o', out/f'type-factory-{group}-arm64.o'], 'arm64-'+str(group))
        assert all(sha(ROOT/n) == digest for n, digest in report['sourceSHA256'].items())
        assert all(sha(folder/'prepared'/f'PreparedGroup-{g}.c') == digest for g, digest in report['selectedGroupSHA256'].items())
        report.update(status='CURRENT_ZERO_SELECTOR_FACTORY_COMPOUND_INTEL_SCOPE_ROUTING_AND_ARM64_QUALIFIED_NOT_GAMEPLAY', arm64CompilationOnly=True)
    except BaseException as error:
        report['failure'] = type(error).__name__+': '+str(error)
        raise
    finally:
        report['artifactSHA256'] = {str(p.relative_to(out)): sha(p) for p in out.rglob('*') if p.is_file() and p.name != 'receipt.json'}
        (out/'receipt.json').write_text(json.dumps(report, indent=2)+'\n')
        with lane.open('a') as log:
            log.write('JSNOW TYPE FACTORY DONE '+report['status']+' lane released\n')
    print(json.dumps({k: report[k] for k in ('status', 'checks')}))


if __name__ == '__main__':
    main()
