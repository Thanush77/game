#!/usr/bin/env python3
"""Sole-lane v2 generated/owned preparation proof; never GTA or native loading.

Stages a fresh frozen registry-runtime-v2 copy, then compiles/runs only the owned
real-core fixture at O1/O3 with ASan/UBSan. Failed directories are retained and
cannot be reused. This does not qualify generated/dlopen/artifact admission.
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

sys.dont_write_bytecode = True
from stage_jsnow_mac_preparation_v2 import validate_output_path, FROZEN
ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'Reports/local/jsnow-gta-intake-20261109'
RECIPE = BASE / 'critical-registry-growth-qualified-v1'
SOURCE_NAMES = ('Scripts/check_jsnow_mac_preparation_v2.py', 'Scripts/stage_jsnow_mac_preparation_v2.py',
                'Tests/PreparedMacPreparationV2.h', 'Tests/PreparedMacPreparationV2.inc',
                'Tests/PreparedMacPreparationV2Checks.c', 'Tests/Fixtures/JsnowMacPreparationV2.S')
STATUS = 'MAC_PREPARATION_V2_GENERATED_HANDOFF_AND_OWNED_STATE_CHECKED_NOT_GTA_OR_ARTIFACT_ADMISSION'
EXPECTED = dict(ownedStaticModulesBeforeEntryVsIncremental=True, nativeInstructions=21, apiCalls=1,
                finalCommitCancellationAndDeadlineChecks=3, separateReturnValidationToken=True,
                deepCatalogAndCriticalRegistryCompared=True,
                admissionChecks=29, rejections=23, fullStateAndMemoryPreservedAcrossAdmission=True,
                repeatedCallsAndCrossModuleReturns=True, terminalGuardsAndBackendErrorsLatched=True,
                cancelledAtPauseAndBudgetHookLatched=True, cancellationPrecedesPreparationBounds=True,
                exitedOrderingUnchanged=True,
                cumulativeDeadlinesAndBudgets=True, bakingWaitCountsTowardDeadline=True,
                rootDescriptorTrust='sealed-owned-source-only-no-manifest-reader',
                instructionCeilingMaximum=18000000000, staticInstructionCeiling=131072,
                nativeWallSecondsMaximum=1485, processSecondsMaximum=1500,
                nativeArtifactAdmissionComplete=False, qualificationReceiptAdmissionComplete=False,
                dlopenImplemented=False, mechanismUsableForGTA=False, gameplay=False)


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def seal(folder):
    return {str(path.relative_to(folder)): sha(path) for path in folder.rglob('*') if path.is_file()}


GENERATED_EXPECTED = dict(normalFullStaticGeneratedOracle=True, genuineGeneratedLocalGotos=True,
    typedOwnerHandoffObserved=True, nativeInstructions=21, apiCalls=1,
    deepAdmissionStateCompared=True, finalCPUResultAndPopulatedMemoryCompared=True,
    grownCriticalRegistryTLSFLSSemaphoreStateCompared=True,
    nativeArtifactAdmissionComplete=False, mechanismUsableForGTA=False,
    phoneUsed=False, gameplay=False)


def prepare_generated_owned_fixture(out, staged, run, report):
    """Use unchanged frozen production compilation on an original owned PE.

    The full-static oracle executes that generated code without configuring the
    preparation wrapper. The incremental scenario intercepts seven declared
    bodies before their effects. Native module effects are owned fixture code,
    not an arbitrary generated/artifact-admission claim.
    """
    from jsnow_post_stop_requests import DECODER
    compiler = BASE / 'constructor-complete-profile-design-v1/compiler-tree/jsnow/Compiler'
    compiler_sources = {str(p.relative_to(compiler)): sha(p) for p in compiler.rglob('*.py')}
    sys.path.insert(0, str(compiler))
    import PreparePE
    assert Path(PreparePE.__file__).resolve() == compiler / 'PreparePE.py'
    folder = out / 'generated-owned'
    folder.mkdir()
    cc = ROOT / 'ThirdParty/downloads/llvm-mingw-20260421-ucrt-macos-universal/bin/x86_64-w64-mingw32-clang'
    pe_path = folder / 'owned-mac-preparation.exe'
    asm = ROOT / 'Tests/Fixtures/JsnowMacPreparationV2.S'
    run([cc, '-nostdlib', '-Wl,--entry,MacPreparationMain', '-Wl,--subsystem,console',
         '-Wl,--no-insert-timestamp', asm, '-lkernel32', '-o', pe_path],
        folder, 'owned-pe-build', report['commands'])
    pe = PreparePE.PE(pe_path.read_bytes(), backend_imports=True)
    assert pe.entry == 0x1000, 'Owned fixture fixed .text layout changed'
    prepared = folder / 'prepared'
    partition, translation = PreparePE.partition_dispatch, PreparePE.translation_units
    PreparePE.partition_dispatch = lambda body, ops, base: partition(body, ops, base, chunk_size=4)
    PreparePE.translation_units = lambda dec, body, meta, ops, groups: translation(dec, body, meta, ops, groups, chunk_size=4)
    try:
        manifest = PreparePE.prepare(pe_path, DECODER, prepared, backend_imports=True, partial=True,
            execution_windows=[dict(rva=pe.entry, hex=pe.read(pe.entry,0xc8,5).hex(), provenanceSHA256=sha(pe_path))])
    finally:
        PreparePE.partition_dispatch, PreparePE.translation_units = partition, translation
    operations = {int(at): op for at, op in manifest['operations'].items()}
    expected = [0x1000,0x1004,0x1009,0x100f,0x1014,0x1019,0x101d,0x1080,0x1087,0x108c,0x1093,0x10c0,0x10c4,0x10c7]
    assert sorted(operations) == expected and all(op.get('control') != 'unsupported' for op in operations.values())
    assert manifest['nativeDispatchGroups'] == 4
    # Existing compiler metadata retains its 512-instruction upper bound.
    # The owned invocation partitions at four; inspect the actual units below.
    assert manifest['maximumInstructionsPerNativeFunction'] == 512
    import re
    group_counts = [len(re.findall(r'^prepared_[0-9a-f]+: \{',
        (prepared/('PreparedGroup-'+str(n)+'.c')).read_text(),re.M)) for n in range(4)]
    assert group_counts == [4,4,4,2]
    assert all(op.get('guardExpectedBytes') == op['bytes'] for op in operations.values())
    assert operations[0x1014]['callTarget'] == 0x1080
    # Exact same-group local goto after the second CALL is required. An outer
    # dispatch-only fixture cannot qualify the typed ownership-handoff path.
    local_group = prepared / 'PreparedGroup-1.c'
    local_source = local_group.read_text()
    assert 'goto prepared_1080;' in local_source and 'prepared_1080: {' in local_source
    assert 'if(!jn_prepared_budget(cpu,1))return 0;' in local_source
    assert 'jn_prepared_instruction_guard_expected' in local_source
    data = pe.base + 0x1080 + operations[0x1080]['length'] + operations[0x1080]['displacement']
    assert pe.read(data-pe.base,8,1) == (40).to_bytes(8,'little')
    first, second = (0x1080,0x1087,0x108c,0x1093), (0x10c0,0x10c4,0x10c7)
    selected = set(first+second)
    c = lambda value: 'UINT64_C(0x'+format(value,'x')+')'
    definitions = ['/* Exact descriptors from the independently prepared owned PE. */',
        '#define GENERATED_DATA '+c(data), '#define GENERATED_LOAD '+c(pe.base+0x1080),
        '#define GENERATED_INCREMENT '+c(pe.base+0x10c0)]
    effects = {
        0x1080: ['const uint8_t *p=jn_prepared_memory(cpu,GENERATED_DATA,8,0);if(!p)return 0;',
                 'memcpy(&cpu->reg[0],p,8);cpu->completed=1;cpu->ip='+c(pe.base+0x1087)+';return 1;'],
        0x1087: ['return jn_prepared_stack_call(cpu,'+c(pe.base+0x10c0)+','+c(pe.base+0x108c)+');'],
        0x108c: ['uint8_t *p=jn_prepared_memory(cpu,GENERATED_DATA,8,1);if(!p)return 0;',
                 'memcpy(p,&cpu->reg[0],8);cpu->completed=1;cpu->ip='+c(pe.base+0x1093)+';return 1;'],
        0x1093: ['return jn_prepared_stack_return(cpu);'],
        0x10c0: ['cpu->reg[0]++;cpu->completed=1;cpu->ip='+c(pe.base+0x10c4)+';return 1;'],
        0x10c4: ['cpu->reg[3]=cpu->reg[0];cpu->completed=1;cpu->ip='+c(pe.base+0x10c7)+';return 1;'],
        0x10c7: ['return jn_prepared_stack_return(cpu);']}
    for at, body in effects.items():
        definitions += ['static int generated_effect_'+format(at,'x')+'(JNPreparedCPU *cpu) {', *body, '}']

    def descriptor(at, root):
        op = operations[at]
        flags = 'JN_MAC_PREPARATION_UNSUPPORTED' if root and at in selected else (
            'JN_MAC_PREPARATION_DIRECT_CALL' if op.get('control') == 'call' else '0')
        effect = 'NULL' if root else 'generated_effect_'+format(at,'x')
        return '    {'+c(pe.base+at)+','+str(op['length'])+','+flags+', {'+','.join(str(v) for v in bytes.fromhex(op['bytes']))+'},'+effect+'},'
    definitions += ['static const JNPreparedMacPreparationInstruction generated_roots[]={',
                    *[descriptor(at, True) for at in sorted(operations)], '};']
    for name, addresses in (('first',first),('second',second)):
        definitions += ['static const JNPreparedMacPreparationInstruction generated_'+name+'_instructions[]={',
            *[descriptor(at,False) for at in addresses], '};',
            'static const JNPreparedMacPreparationModule generated_'+name+'={',
            '    JN_MAC_PREPARATION_ABI,sizeof(JNPreparedCPU),JN_MAC_PREPARATION_RUNTIME_BINDING,',
            '    jn_prepared_input_sha256,JN_MAC_PREPARATION_FIXTURE_SHA256,',
            '    generated_'+name+'_instructions,'+str(len(addresses))+',NULL,0};']
    (folder / 'GeneratedDescriptors.inc').write_text('\n'.join(definitions)+'\n')
    assert all(sha(compiler/name) == digest for name,digest in compiler_sources.items())
    report['generatedOwnedPreparation'] = dict(inputSHA256=sha(pe_path), assemblySHA256=sha(asm),
        compilerSourceSHA256=compiler_sources, decoderSHA256=sha(DECODER),
        manifestSHA256=sha(prepared/'manifest.json'), generatedSourceSHA256=manifest['generatedSourceSHA256'],
        descriptorsSHA256=sha(folder/'GeneratedDescriptors.inc'), nativeGroups=4,
        genuineLocalGotoGroup='PreparedGroup-1.c', localGotoSourceSHA256=sha(local_group),
        effectFunctionsOwnedNotArtifactAdmitted=True, maximumInstructionsPerGroup=4, actualGroupInstructionCounts=group_counts)
    return dict(folder=folder, prepared=prepared, units=list(manifest['translationUnits']),
                sourceSHA256={str(p.relative_to(folder)):sha(p) for p in folder.rglob('*') if p.is_file()},
                compiler=compiler, compilerSourceSHA256=compiler_sources)


def build_generated_owned_fixture(out, staged, folder, level, dependency_objects, generated, run, commands):
    del out
    flags = ['-std=c11','-'+level,'-g','-Wall','-Wextra','-Werror',
             '-fsanitize=address,undefined','-fno-sanitize-recover=undefined','-fno-omit-frame-pointer',
             '-fno-lto','-I',staged/'jsnow/Windows','-I',generated['folder']]
    objects = []
    for index,name in enumerate(generated['units']):
        source = generated['prepared']/name
        obj = folder/('generated-'+str(index)+'.o')
        # Only the generated instruction units use the versioned budget hook.
        # The real core implementation is compiled without macro replacement.
        run(['xcrun','clang',*flags,'-include',staged/'jsnow/Windows/PreparedMacPreparationV2.h',
             '-Djn_prepared_budget=jn_prepared_mac_preparation_budget','-c',source,'-o',obj],
            folder,'generated-'+str(index)+'-build',commands)
        objects.append(obj)
    binary = folder/'owned-generated-mac-preparation-v2'
    run(['xcrun','clang',*flags,'-DJN_GENERATED_OWNED_MAC_PREPARATION=1',
         staged/'Tests/PreparedMacPreparationV2Checks.c',*objects,*dependency_objects,
         '-framework','CoreGraphics','-framework','CoreText','-framework','CoreFoundation',
         '-pthread','-o',binary],folder,'generated-fixture-build',commands)
    result = json.loads(run([binary],folder,'generated-fixture-run',commands))
    assert all(sha(generated['folder']/name)==digest for name,digest in generated['sourceSHA256'].items())
    assert all(sha(generated['compiler']/name)==digest for name,digest in generated['compilerSourceSHA256'].items())
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    # No subprocess, mkdir, temporary file or mutation is used for these
    # rejection controls. resolve() also checks the destination of symlinks.
    path_rejections = []
    for name, path in (('frozen-root', FROZEN), ('frozen-child', FROZEN / 'never-created'),
                       ('normalized-frozen-child', FROZEN / 'unused/../never-created')):
        try:
            validate_output_path(path)
        except ValueError as error:
            assert str(error) == 'Protected frozen runtime subtree'
            path_rejections.append(name)
        else:
            raise AssertionError('Protected output path accepted: ' + name)
    out = validate_output_path(args.output)
    out.mkdir()
    source = {name: sha(ROOT / name) for name in SOURCE_NAMES}
    report = dict(status='INCOMPLETE', sourceSHA256=source, commands=[], checks=[],
                  ownedSyntheticGuestOnly=True, originalGTAExecuted=False, phoneUsed=False,
                  nativeArtifactAdmissionComplete=False, qualificationReceiptAdmissionComplete=False,
                  dlopenImplemented=False, mechanismUsableForGTA=False, gameFrameProduced=False,
                  fullGeneratedStaticReplayQualified=False, originalGamePatched=False,
                  actualGeneratedOwnedFixtureRequired=True, generatedChecks=[],
                  rootRuntimeEdited=False, frozenRuntimeEdited=False, compilerChanged=False,
                  descriptorTrust='sealed-owned-source-only-no-manifest-reader',
                  protectedOutputPathRejections=path_rejections, protectedOutputPathChecksReadOnly=True,
                  bakingWaitExcludedFromDeadlines=False)
    lane = ROOT / 'Reports/local/wine-pipeline.log'
    lane_owned = False

    def run(command, folder, label, commands, timeout=180):
        command = list(map(str, command))
        commands.append(command)
        try:
            result = subprocess.run(command, cwd=ROOT, capture_output=True, timeout=timeout)
        except subprocess.TimeoutExpired as error:
            (folder / (label + '.stdout')).write_bytes(error.stdout or b'')
            (folder / (label + '.stderr')).write_bytes(error.stderr or b'')
            raise
        (folder / (label + '.stdout')).write_bytes(result.stdout)
        (folder / (label + '.stderr')).write_bytes(result.stderr)
        assert result.returncode == 0, (label, result.returncode, result.stderr[-2000:])
        return result.stdout

    try:
        busy_names = {'owned-startup', 'clang', 'clang++', 'ld', 'make', 'cmake',
                      'xcodebuild', 'swiftc', 'swift-frontend'}
        processes = subprocess.check_output(['ps', '-Ao', 'comm='], text=True).splitlines()
        report['busyProcesses'] = [name.strip() for name in processes if Path(name.strip()).name in busy_names]
        report['pipelineTailAtPreflight'] = lane.read_text().strip().splitlines()[-1]
        assert not report['busyProcesses'], 'Sole build/run lane is occupied'
        assert report['pipelineTailAtPreflight'].endswith('lane released')
        with lane.open('a') as log:
            log.write('\nJSNOW MAC PREPARATION OWNED STATIC sole build lane ' + out.name + '\n')
        lane_owned = True
        # The retained successful recipe proves the dependency shape. Never
        # reuse its .o files or require current root to match its old snapshot.
        recipe_path = RECIPE / 'receipt.json'
        recipe = json.loads(recipe_path.read_text())
        assert recipe['status'] == 'GROWABLE_MODERN_CRITICAL_REGISTRY_SDK_FAILURE_AND_LIFETIME_QUALIFIED_NOT_GAMEPLAY'
        commands = [command for command in recipe['commands']
                    if any('PreparedCriticalRegistryGrowthChecks.c' in str(part) for part in command)]
        assert len(commands) == 2 and all(command[:2] == ['xcrun', 'clang'] for command in commands)
        assert {level for command in commands for level in command if level in ('-O1', '-O3')} == {'-O1', '-O3'}
        for command in commands:
            assert all(any(Path(part).name == name for part in command)
                       for name in ('PreparedGDI.c.o', 'PreparedText.m.o'))
            assert [command[n + 1] for n, part in enumerate(command[:-1]) if part == '-framework'] == [
                'CoreGraphics', 'CoreText', 'CoreFoundation']
            assert '-pthread' in command
        evidence = {str(recipe_path.relative_to(ROOT)): sha(recipe_path)}
        for name in ('sources/Tests/PreparedCriticalRegistryGrowthChecks.c',
                     'sources/jsnow/Windows/PreparedGDI.c', 'sources/jsnow/Windows/PreparedText.m'):
            path = RECIPE / name
            assert sha(path) == recipe['artifactSHA256'][name]
            evidence[str(path.relative_to(ROOT))] = sha(path)
        report['dependencyRecipeEvidenceSHA256'] = evidence
        staged = out / 'stage'
        run([sys.executable, '-B', ROOT / 'Scripts/stage_jsnow_mac_preparation_v2.py', '--output', staged],
            out, 'stage', report['commands'])
        staged_receipt_path = staged / 'receipt.json'
        staged_receipt = json.loads(staged_receipt_path.read_text())
        assert staged_receipt['status'] == 'MAC_PREPARATION_V2_OWNED_STATIC_EXPERIMENT_STAGED_NOT_COMPILED_OR_QUALIFIED'
        assert staged_receipt['ownedStaticPointersOnly'] and not staged_receipt['mechanismUsableForGTA']
        assert all(sha(staged / name) == digest for name, digest in staged_receipt['artifactSHA256'].items())
        report['stagingReceiptSHA256'] = sha(staged_receipt_path)
        staged_inputs = {str((staged / name).relative_to(ROOT)): digest
                         for name, digest in staged_receipt['artifactSHA256'].items()}
        staged_inputs[str(staged_receipt_path.relative_to(ROOT))] = report['stagingReceiptSHA256']
        report['stagedInputSHA256'] = staged_inputs
        report['frozenRuntimeSHA256'] = staged_receipt['frozenRuntimeSHA256']
        report['runtimeBinding'] = staged_receipt['runtimeBinding']
        # Seal the checker itself alongside the independently sealed stage.
        target = out / 'sources/Scripts/check_jsnow_mac_preparation_v2.py'
        target.parent.mkdir(parents=True)
        target.write_bytes((ROOT / 'Scripts/check_jsnow_mac_preparation_v2.py').read_bytes())
        generated = prepare_generated_owned_fixture(out, staged, run, report)
        for level in ('O1', 'O3'):
            folder = out / level
            folder.mkdir()
            flags = ['-std=c11', '-' + level, '-g', '-Wall', '-Wextra', '-Werror',
                     '-fsanitize=address,undefined', '-fno-sanitize-recover=undefined',
                     '-fno-omit-frame-pointer', '-fno-lto', '-I', str(staged / 'jsnow/Windows')]
            check = dict(status='INCOMPLETE', optimization=level, flags=flags, commands=[],
                         sourceSHA256=source, stagedInputSHA256=staged_inputs,
                         ownedStaticPointersOnly=True, originalGTAExecuted=False,
                         nativeArtifactAdmissionComplete=False, qualificationReceiptAdmissionComplete=False,
                         dlopenImplemented=False, mechanismUsableForGTA=False)
            try:
                objects = []
                for name in ('PreparedGDI.c', 'PreparedText.m'):
                    obj = folder / (name + '.o')
                    run(['xcrun', 'clang', *flags, '-c', staged / 'jsnow/Windows' / name, '-o', obj],
                        folder, name + '-build', check['commands'])
                    objects.append(obj)
                binary = folder / 'owned-mac-preparation'
                run(['xcrun', 'clang', *flags, staged / 'Tests/PreparedMacPreparationV2Checks.c', *objects,
                     '-framework', 'CoreGraphics', '-framework', 'CoreText', '-framework', 'CoreFoundation',
                     '-pthread', '-o', binary], folder, 'fixture-build', check['commands'])
                result = json.loads(run([binary], folder, 'fixture-run', check['commands']))
                assert result == EXPECTED, result
                assert all(sha(ROOT / name) == digest for name, digest in source.items())
                assert all(sha(ROOT / name) == digest for name, digest in staged_inputs.items())
                generated_result = build_generated_owned_fixture(out, staged, folder, level, objects, generated, run, check['commands'])
                assert generated_result == GENERATED_EXPECTED, generated_result
                report['generatedChecks'].append(dict(optimization=level, **generated_result))
                check.update(status=STATUS, result=result, generated=generated_result)
                report['checks'].append(dict(optimization=level, status=STATUS, result=result))
            except BaseException as error:
                check['failure'] = type(error).__name__ + ': ' + str(error)
                raise
            finally:
                check['artifactSHA256'] = seal(folder)
                (folder / 'receipt.json').write_text(json.dumps(check, indent=2) + '\n')
        assert all(sha(ROOT / name) == digest for name, digest in source.items())
        assert all(sha(ROOT / name) == digest for name, digest in staged_inputs.items())
        assert all(sha(ROOT / name) == digest for name, digest in evidence.items())
        assert len(report['generatedChecks']) == 2
        report['ownedGeneratedStaticReplayQualified'] = True
        report['status'] = STATUS
    except BaseException as error:
        report['failure'] = type(error).__name__ + ': ' + str(error)
        raise
    finally:
        report['artifactSHA256'] = seal(out)
        (out / 'receipt.json').write_text(json.dumps(report, indent=2) + '\n')
        if lane_owned:
            with lane.open('a') as log:
                log.write('JSNOW MAC PREPARATION OWNED STATIC DONE ' + report['status'] + ' lane released\n')
    print(json.dumps(dict(status=report['status'], checks=report['checks'],
                          mechanismUsableForGTA=False, nativeArtifactAdmissionComplete=False)))


if __name__ == '__main__':
    main()
