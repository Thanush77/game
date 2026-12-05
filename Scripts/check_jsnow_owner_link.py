#!/usr/bin/env python3
"""Qualify the captured owner setter and its single observed indirect entry.

Run only in the sole root build lane, after its versioned preparation exists.
This does not run the original-entry guest or qualify unrelated code or GTA gameplay.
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
START=0x7d575c
EXPECTED=dict(originalIntelSetterCases=16385,checkedRejections=34,instructions=3,
              onlyALChangesUpperRAXPreserved=True,allFlagsPreserved=True,gameplay=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    out = parser.parse_args().output.resolve()
    out.relative_to(BASE)
    folder,parent=BASE/'gta-owner-link-code-v1',BASE/'gta-type-factory-code-v2'
    recipe=read(folder/'receipt.json');core.verify_files(folder,recipe)
    assert recipe['status']=='MATCHED_CURRENT_OWNER_SETTER_WITH_OBSERVED_INDIRECT_ROOT_PREPARED_NOT_EXECUTED'
    analysis_path=BASE/'owner-link-investigation-v1.json';analysis=read(analysis_path);core.verify_files(BASE,analysis)
    assert recipe['investigationSHA256']==sha(analysis_path)
    for n,h in analysis['evidenceSHA256'].items():assert sha(ROOT/n)==h
    manifest,old=read(folder/'prepared/manifest.json'),read(parent/'prepared/manifest.json')
    assert sha(folder/'prepared/manifest.json')==recipe['manifestSHA256']
    assert sha(parent/'prepared/manifest.json')==analysis['manifestSHA256']
    assert recipe['previousPreparationReceiptSHA256']==sha(parent/'receipt.json')==analysis['preparationReceiptSHA256']
    source_capture=BASE/'gta-type-factory-startup-v1'
    assert sha(source_capture/'receipt.json')==analysis['captureReceiptSHA256']==recipe['captureReceiptSHA256']
    assert old['inputSHA256']==manifest['inputSHA256']==analysis['originalSHA256']
    assert old['decoderSHA256']==manifest['decoderSHA256']==analysis['decoderSHA256']
    assert manifest['executionEntryRoots']==old['executionEntryRoots']+[dict(rva=START,provenanceSHA256=sha(analysis_path))]
    assert len(manifest['executionCodeWindows'])==len(old['executionCodeWindows'])+1
    assert manifest['executionWindowByteLimit']==old['executionWindowByteLimit']+7
    assert manifest['sourceSHA256']==old['sourceSHA256']and manifest['binaryAssets']==old['binaryAssets']
    for name in('offlineCompilerExtension','unsignedDiv32Extension'):assert manifest[name]==old[name]
    semantic=lambda op:{k:v for k,v in op.items()if k!='codeWindowSHA256'}
    assert all(semantic(op)==semantic(manifest['operations'][a])for a,op in old['operations'].items())
    selected={v['rva']:v['hex']for v in analysis['instructions']};assert len(selected)==3
    assert set(map(int,manifest['operations']))-set(map(int,old['operations']))==set(selected)
    assert recipe['onlyNewEntryRootsAdded']==[START]and not recipe['changedPriorGroups']
    assert len(recipe['offlinePreparationScope']['inheritedExplicitStops'])==10
    for at in recipe['offlinePreparationScope']['inheritedExplicitStops']:
        assert manifest['operations'][str(at)]==old['operations'][str(at)]
    from jsnow_inherited_preparation_scope import restore
    import copy
    normal={1:dict(bytes='90',guardExpectedBytes='90',successors=[2],opcode=144)}
    previous_scope={'1':dict(normal[1],control='unsupported',successors=[],preparationScopeStop=True)}
    restored,seen=restore(normal,previous_scope);assert seen==[1]and restored[1]==previous_scope['1']
    inherited_rejected=[]
    for case in range(3):
        candidate=copy.deepcopy(normal)
        if case==0:candidate={}
        elif case==1:candidate[1]['bytes']='91'
        else:candidate[1]['guardExpectedBytes']='91'
        try:restore(candidate,previous_scope)
        except ValueError:inherited_rejected.append(case)
        else:raise AssertionError('inherited scope guard change admitted')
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
        assert destinations <= set(selected)
    frozen = BASE/'gta-object-reset-startup-v1/sources'
    headers = ('jsnow/Windows/PreparedPE.h', 'jsnow/Windows/PreparedFloatingPoint.h', 'jsnow/Windows/PreparedAddressSpace.h')
    assert all(sha(frozen/n) == manifest['sourceSHA256'][n] for n in headers)
    busy = {'clang', 'clang++', 'ld', 'make', 'cmake', 'xcodebuild', 'swiftc', 'swift-frontend', 'owned-startup'}
    assert not any(Path(n.strip()).name in busy for n in subprocess.check_output(['ps', '-Ao', 'comm='], text=True).splitlines())
    out.mkdir(exist_ok=False)
    names = ('Scripts/check_jsnow_owner_link.py', 'Tests/PreparedOwnerLinkChecks.c',
             'Tests/PreparedInitializerNative.S', 'Tests/PreparedVirtualMethodNative.S',
             'Scripts/check_jsnow_constructor_batch_model.py', 'Scripts/compare_jsnow_stable_indexed_progress.py',
             'Scripts/prepare_jsnow_compact_state.py','Scripts/jsnow_inherited_preparation_scope.py','Scripts/jsnow_preparation_scope.py')
    route_template = BASE/'leap-year-qualified-v1/DispatchRouting.c'
    report = dict(status='INCOMPLETE', preparationReceiptSHA256=sha(folder/'receipt.json'),
        manifestSHA256=sha(folder/'prepared/manifest.json'), parentManifestSHA256=sha(parent/'prepared/manifest.json'),
        investigationSHA256=sha(analysis_path), sourceCaptureReceiptSHA256=analysis['captureReceiptSHA256'],
        preparationCaptureReceiptSHA256=recipe['captureReceiptSHA256'],
        originalInputSHA256=manifest['inputSHA256'], decoderSHA256=manifest['decoderSHA256'],
        sourceSHA256={n: sha(ROOT/n) for n in names}, frozenHeaderSHA256={n: sha(frozen/n) for n in headers},
        selectedGroupSHA256={str(g): sha(folder/'prepared'/f'PreparedGroup-{g}.c') for g in chosen},
        routingTemplateSHA256=sha(route_template), checks=[], commands=[],
        originalBodyInstructions=3, originalBodyBytes=7,
        selectedFixtureOperations=3, originalGamePatched=False, runtimeChanged=False,
        sourceForensicRunComplete=True, inheritedScopeRejectedControls=inherited_rejected,
        onlyObservedIndirectRootAdmitted=True, upperRAXAndAllFlagsCompared=True,
        newRootBoundToActualCallerAndVtable=True,
        ownedGuardAndStackScaffoldingNotRealCoreQualification=True, calleeSubstitutesUsed=False,
        originalCodeExactAddressHintOnly=True, actualStackAddressRebasedToOwnedStorage=True,
        actualReturnTokenReplacedOnlyInOwnedStack=True, actualMXCSRNotCaptured=True,
        fixtureMXCSRVariedIndependently=True, fullDefinedReturnFlagsComparedIncludingAF=True,
        actualHeapPayloadNotCaptured=True, gameFrameProduced=False, phoneUsed=False)
    lane = ROOT/'Reports/local/wine-pipeline.log'

    def run(command, label):
        command = list(map(str, command))
        report['commands'].append(command)
        with (out/(label+'.stdout')).open('w') as so, (out/(label+'.stderr')).open('w') as se:
            subprocess.run(command, cwd=ROOT, stdout=so, stderr=se, check=True, timeout=180)
        return (out/(label+'.stdout')).read_text()

    with lane.open('a') as log:
        log.write('\nJSNOW OWNER LINK sole qualification lane '+out.name+'\n')
    try:
        for n in names+headers:
            src = frozen/n if n in headers else ROOT/n
            target = out/'sources'/n
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(src.read_bytes())
        byte_array = lambda value: '{'+','.join(map(str, bytes.fromhex(value)))+'}'
        snapshot = analysis['finalCPUSnapshot']
        stack = snapshot['stackMemory']
        assert stack['readable']and stack['bytes']==304 and len(bytes.fromhex(stack['hex']))==304
        assert int(snapshot['registers'][4],16)-int(stack['address'],16)==64
        h=['static const uint8_t original_code[]='+byte_array(analysis['hex'])+';',
           'static const uint64_t captured_reg[16]={'+','.join(v+'ULL'for v in snapshot['registers'])+'};',
           'static const uint8_t captured_xmm[16][16]={'+','.join(byte_array(v)for v in snapshot['xmm'])+'};',
           'static const uint32_t captured_flags='+str(snapshot['flags'])+';']
        (out/'CapturedOwnerLinkInputs.h').write_text('\n'.join(h)+'\n')
        prefix = next(text[:BLOCK.search(text).start()] for text in texts if BLOCK.search(text))
        wanted = set().union(*(set(re.findall(r'\b(block_prepared_[0-9a-f]+)\(', bodies[a])) for a in selected))
        program = prefix+'\n'+'\n'.join(functions[n] for n in sorted(wanted))+'\n'
        program += 'int captured_owner_link_execute(JNPreparedCPU *cpu){\ngoto prepared_dispatch;\nprepared_dispatch:\nif(jn_prepared_has_exited(cpu))return 1;switch(cpu->ip){\n'
        program += ''.join(f'case UINT64_C({BASE_ADDRESS+a}):goto prepared_{a:x};\n'for a in sorted(selected))
        program += 'default:return jn_prepared_stop(cpu,JN_PREPARED_UNSUPPORTED,cpu->ip); }\n'
        program += ''.join(f'prepared_{a:x}: {{\n'+bodies[a]+'\n'for a in sorted(selected))
        program += '}\n'
        source=out/'CapturedOwnerLinkProgram.c';source.write_text(program)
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
            run([*flags, source, out/'sources/Tests/PreparedOwnerLinkChecks.c',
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
                 '-o', out/f'owner-link-{group}-arm64.o'], 'arm64-'+str(group))
        assert all(sha(ROOT/n) == digest for n, digest in report['sourceSHA256'].items())
        assert all(sha(folder/'prepared'/f'PreparedGroup-{g}.c') == digest for g, digest in report['selectedGroupSHA256'].items())
        report.update(status='CURRENT_OWNER_SETTER_INTEL_OBSERVED_ROOT_SCOPE_ROUTING_AND_ARM64_QUALIFIED_NOT_GAMEPLAY', arm64CompilationOnly=True)
    except BaseException as error:
        report['failure'] = type(error).__name__+': '+str(error)
        raise
    finally:
        report['artifactSHA256'] = {str(p.relative_to(out)): sha(p) for p in out.rglob('*') if p.is_file() and p.name != 'receipt.json'}
        (out/'receipt.json').write_text(json.dumps(report, indent=2)+'\n')
        with lane.open('a') as log:
            log.write('JSNOW OWNER LINK DONE '+report['status']+' lane released\n')
    print(json.dumps({k: report[k] for k in ('status', 'checks')}))


if __name__ == '__main__':
    main()
