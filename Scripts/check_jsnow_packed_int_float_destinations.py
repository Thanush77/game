#!/usr/bin/env python3
"""Qualify two captured, unreached CVTDQ2PS self-register forms with owned data.

Stage anchored variants of the sealed successful Intel and real-core fixtures;
never modify the older fixtures, emitter, runtime, observation or title bytes.
Only the selected conversions are qualified, not their surrounding caller.
"""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import platform
import subprocess
import sys
from types import SimpleNamespace

sys.dont_write_bytecode = True
import check_jsnow_constructor_batch_model as core
from jsnow_packed_int_float import emit as frozen_emit
from jsnow_packed_int_float_destinations import emit, install
from jsnow_post_stop_requests import _StreamDecoder, DECODER, _paired_spans, _captured

ROOT, BASE, read, sha = core.ROOT, core.BASE, core.read, core.sha
SITES = {0x140962454: '0f5bc9', 0x140962457: '0f5bc0'}
STATUS = 'EXACT_CAPTURED_PACKED_INTEGER_FLOAT_DESTINATIONS_MATCH_INTEL_AND_OWNED_CORE_NOT_GAMEPLAY'
SCHEMA = 'jsnow.packed-integer-float-destinations-qualification/1'


def replace_exact(text, old, new, count):
    assert text.count(old) == count, ('staged-fixture-anchor', old, count)
    return text.replace(old, new)


def stage_fixtures(folder, destination, sources):
    effect = sources['Tests/PreparedPackedIntFloatChecks.c']
    effect = replace_exact(effect, 'UINT64_C(0x140da65bf)',
                           'UINT64_C(' + hex(0x140962457 if destination == 0 else 0x140962454) + ')', 2)
    if destination == 1:
        effect = replace_exact(effect, 'xmm[0]', 'xmm[1]', 2)
        effect = replace_exact(effect, 'xmm0', 'xmm1', 3)
        effect = replace_exact(effect, '0x0f,0x5b,0xc0', '0x0f,0x5b,0xc9', 1)
    session = sources['Tests/PreparedPackedIntFloatSessionChecks.c']
    session = replace_exact(session,
        'assert(!memcmp(s->cpu.xmm[1],before.xmm[1],15*16));',
        'for(unsigned r=0;r<16;r++)if(r!=' + str(destination) +
        ')assert(!memcmp(s->cpu.xmm[r],before.xmm[r],16));', 1)
    if destination == 1:
        session = replace_exact(session, 'xmm[0]', 'xmm[1]', 2)
    session = replace_exact(session,
        'assert(!memcmp(s->cpu.xmm,before.xmm,sizeof(before.xmm)) && s->cpu.mxcsr==before.mxcsr);',
        'assert(!memcmp(s->cpu.xmm,before.xmm,sizeof(before.xmm)) && s->cpu.mxcsr==before.mxcsr);\n'
        '        assert(!memcmp(&s->cpu,&before,sizeof(before)));', 1)
    assembly = sources['Tests/Fixtures/JsnowPackedIntFloat.S']
    if destination == 1:
        assembly = replace_exact(assembly, '0x0f,0x5b,0xc0', '0x0f,0x5b,0xc9', 1)
    variants = {'Tests/PreparedPackedIntFloatChecks.c': effect,
                'Tests/PreparedPackedIntFloatSessionChecks.c': session,
                'Tests/Fixtures/JsnowPackedIntFloat.S': assembly}
    for name, text in variants.items():
        target = folder / 'sources' / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text)
    return {name: sha(folder / 'sources' / name) for name in variants}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    out = parser.parse_args().output.resolve()
    out.relative_to(BASE)
    frozen, inherited, capture = (BASE / name for name in
        ('registry-runtime-v2', 'packed-int-float-qualified-v2', 'gta-unpack-memory-startup-v1'))
    assert not out.exists()
    assert all(out != p and p not in out.parents for p in (frozen, inherited, capture))
    assert platform.machine() == 'x86_64', 'Intel oracle requires an x86_64 hardware process'
    vendor = subprocess.check_output(['sysctl', '-n', 'machdep.cpu.vendor'], text=True).strip()
    translated = subprocess.run(['sysctl', '-in', 'sysctl.proc_translated'], text=True,
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False)
    assert vendor == 'GenuineIntel' and translated.stdout.strip() != '1'
    lane = ROOT / 'Reports/local/wine-pipeline.log'
    assert lane.read_text().splitlines()[-1].endswith('lane released')
    busy = {'clang', 'clang++', 'ld', 'make', 'cmake', 'xcodebuild', 'swiftc', 'swift-frontend', 'owned-startup'}
    assert not any(Path(v.strip()).name in busy for v in
                   subprocess.check_output(['ps', '-Ao', 'comm='], text=True).splitlines())
    proof, runtime = read(inherited / 'receipt.json'), read(frozen / 'runtime-manifest.json')
    core.verify_files(inherited, proof)
    assert proof['status'] == 'EXACT_PACKED_INTEGER_FLOAT_CONVERSION_MATCHES_INTEL_WITH_EXPLICIT_CONTROL_REJECTIONS_NOT_GAMEPLAY'
    assert all(row['stateCases'] == 32768 and row['controlRejections'] == 8 and row['intelHardwareOracle']
               for row in proof['checks'])
    assert [row['optimization'] for row in proof['checks']] == ['O1', 'O3']
    assert all(row['realCoreCases'] == 5 for row in proof['coreChecks'])
    assert all(sha(frozen / name) == digest for name, digest in runtime['runtimeSHA256'].items())
    assert sha(DECODER) == proof['decoderSHA256']
    observed = read(capture / 'receipt.json'); core.verify_files(capture, observed)
    assert observed['stage'] == 'complete' and observed['result']['status'] == 9
    assert observed['result'] == read(capture / 'reentry.stdout')
    assert observed['result']['stopAddress'] == '0x14096240f'
    responses = [json.loads(line) for line in (capture / 'post-stop-responses.jsonl').read_text().splitlines()]
    assert responses[-1]['closed'] and responses[-1]['cpuResultAndSnapshotUnchanged']
    assert not responses[-1]['guestExecutionResumed']
    spans = _paired_spans(dict(postStopCodeBand=observed['result']['postStopCodeBand'], responses=responses))
    assert all(_captured(spans, at, 3).hex() == form for at, form in SITES.items())
    names = ('Scripts/check_jsnow_packed_int_float_destinations.py', 'Scripts/jsnow_packed_int_float_destinations.py',
             'Scripts/jsnow_packed_int_float.py', 'Scripts/jsnow_post_stop_requests.py',
             'Scripts/check_jsnow_constructor_batch_model.py', 'Tests/PreparedPackedIntFloatChecks.c',
             'Tests/PreparedPackedIntFloatSessionChecks.c', 'Tests/Fixtures/JsnowPackedIntFloat.S')
    inputs = (inherited / 'receipt.json', frozen / 'runtime-manifest.json', capture / 'receipt.json',
              capture / 'reentry.stdout', capture / 'post-stop-responses.jsonl')
    out.mkdir()
    receipt = dict(schema=SCHEMA, status='INCOMPLETE', startedUTC=datetime.now(timezone.utc).isoformat(),
        sourceSHA256={n: sha(ROOT / n) for n in names},
        inputSHA256={str(p.relative_to(ROOT)): sha(p) for p in inputs},
        inheritedQualificationSHA256=sha(inputs[0]), frozenRuntimeManifestSHA256=sha(inputs[1]),
        runtimeSHA256=runtime['runtimeSHA256'], runtimeSourcePath=str(frozen), decoderSHA256=sha(DECODER),
        captureReceiptSHA256=sha(capture / 'receipt.json'), referenceSites={hex(at): form for at, form in SITES.items()},
        referenceSiteReached={hex(at): False for at in SITES}, supportedDestinationRegisters=[0, 1],
        hostOracleArchitecture=platform.machine(), hostOracleVendor=vendor, hostOracleProcessTranslated=False,
        guestMXCSRContract='nearest-even; all exceptions masked; no DAZ/FTZ; all six existing sticky flags retained',
        originalMXCSRObserved=False, originalGameExecuted=False, originalGamePatched=False,
        actualGameSiteAdmitted=False, wholeCallerBehaviorQualified=False, runtimeChanged=False,
        hostFloatConversionUsed=False, bodyDelegatesFrozenEmitter=True, phoneUsed=False,
        gameFrameProduced=False, gameplayQualified=False, commands=[], checks=[], coreChecks=[],
        registerChecks=[], registerCoreChecks=[], rejectedEncodings=[])
    decoder = None

    def run(command, label, timeout=180):
        command = list(map(str, command)); receipt['commands'].append(command)
        with (out / (label + '.stdout')).open('w') as so, (out / (label + '.stderr')).open('w') as se:
            subprocess.run(command, cwd=ROOT, stdout=so, stderr=se, check=True, timeout=timeout)
        return (out / (label + '.stdout')).read_text()

    with lane.open('a') as log:
        log.write('\nJSNOW PACKED INT FLOAT DESTINATIONS sole qualification lane ' + out.name + '\n')
    try:
        for name in names:
            target = out / 'sources' / name; target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes((ROOT / name).read_bytes())
        source_text = {name: (out / 'sources' / name).read_text() for name in names if name.startswith('Tests/')}
        compiler = BASE / 'constructor-complete-profile-design-v1/compiler-tree/jsnow/Compiler'
        receipt['compilerSourceSHA256'] = {str(p.relative_to(ROOT)): sha(p) for p in sorted(compiler.glob('*.py'))}
        for name in receipt['compilerSourceSHA256']:
            p = out / 'compiler-sources' / Path(name).name; p.parent.mkdir(exist_ok=True)
            p.write_bytes((ROOT / name).read_bytes())
        sys.path.insert(0, str(compiler))
        import PrepareInstructions as pi
        import PreparePE
        assert Path(pi.__file__).resolve() == compiler / 'PrepareInstructions.py'
        assert Path(PreparePE.__file__).resolve() == compiler / 'PreparePE.py'
        decoder = _StreamDecoder()

        def decode(form):
            raw = bytes.fromhex(form)
            op = decoder.one(raw + bytes(max(0, 15 - len(raw))))
            return dict(op, bytes=raw.hex()) if op['length'] == len(raw) else None

        previous = pi.floating_instruction
        scoped = SimpleNamespace(floating_instruction=previous); install(scoped, SITES)
        originals = SimpleNamespace(floating_instruction=lambda op, at: ['retained-sentinel'])
        install(originals, SITES)
        operations = {}
        for at, form in SITES.items():
            op = decode(form); assert op and emit(op, at) and previous(op, at) is None
            operations[op['reg']] = (at, op)
            assert op['reg'] == op['rm'] == (1 if form == '0f5bc9' else 0)
            assert scoped.floating_instruction(op, at) == emit(op, at)
            assert originals.floating_instruction(op, at) == ['retained-sentinel']
            expected = frozen_emit(dict(op, reg=0, rm=0, bytes='0f5bc0'), at)
            assert emit(op, at) == [s.replace('cpu->xmm[0]', 'cpu->xmm[' + str(op['reg']) + ']') for s in expected]
            # The two admitted instructions are three bytes apart.
            for outside in (at - 1, at + 1, at + 4, 0x140001000):
                assert scoped.floating_instruction(op, outside) == previous(op, outside) is None
        variants = {'0f5b' + format(0xc0 + d * 8 + s, '02x') for d in range(8) for s in range(8)} - set(SITES.values())
        variants |= {prefix + form for form in SITES.values() for prefix in
                     ('66', 'f2', 'f3', 'f0', '67', '2e', '64', '65', '40', '41', '44', '48')}
        variants |= {'0f5b00', '0f5b0500000000', '0f5b08', '0f5b0d00000000'}
        for form in sorted(variants):
            try: op = decode(form)
            except ValueError: op = None
            assert op is None or emit(op, next(iter(SITES))) is None
            if op is not None:
                for at in SITES: assert scoped.floating_instruction(op, at) == previous(op, at)
            receipt['rejectedEncodings'].append(form)
        receipt['scopeChecks'] = dict(admittedSites=2, outsideAddressesRejected=8,
            priorResultAlwaysPreserved=True, onlyExactSelfSources=True,
            bothDestinationBodiesDelegateUnchangedArithmetic=True)
        root_output = out
        for destination in (0, 1):
            out = root_output / ('xmm' + str(destination)); out.mkdir()
            at, op = operations[destination]
            receipt.setdefault('stagedFixtureSHA256ByDestination', {})[str(destination)] = stage_fixtures(out, destination, source_text)
            lines = emit(op, at)
            (out / 'PackedIntFloatForm.inc').write_text('static int packed_int_float(JNPreparedCPU *cpu){\n' + '\n'.join(lines) + '\nreturn 1;}\n')
            for level in ('O1', 'O3'):
                binary = out / ('effect-' + level)
                run(['xcrun', 'clang', '-std=c11', '-' + level, '-g', '-mno-red-zone', '-Wall', '-Wextra', '-Werror',
                     '-fsanitize=address,undefined', '-fno-sanitize-recover=all', '-I', frozen / 'jsnow/Windows',
                     '-I', out, out / 'sources/Tests/PreparedPackedIntFloatChecks.c', '-o', binary], level + '-build')
                result = json.loads(run([binary], level + '-run'))
                assert result == dict(stateCases=32768, controlRejections=8, allFourLanes=True,
                    allStickyFlagCombinations=64, hostMxcsrUnchanged=True, intelHardwareOracle=True, gameplay=False)
                receipt['registerChecks'].append(dict(optimization=level, destinationRegister=destination, **result))
            sdk = run(['xcrun', '--sdk', 'iphoneos', '--show-sdk-path'], 'sdk').strip()
            run(['xcrun', 'clang', '-std=c11', '-O2', '-Wall', '-Wextra', '-Werror', '-target', 'arm64-apple-ios18.0',
                 '-isysroot', sdk, '-I', frozen / 'jsnow/Windows', '-I', out, '-c',
                 out / 'sources/Tests/PreparedPackedIntFloatChecks.c', '-o', out / 'effect-arm64.o'], 'arm64-effect')
            cc = ROOT / 'ThirdParty/downloads/llvm-mingw-20260421-ucrt-macos-universal/bin/x86_64-w64-mingw32-clang'
            owned = out / 'packed-owned.exe'
            run([cc, '-nostdlib', '-Wl,--entry,PackedMain', '-Wl,--subsystem,console', '-Wl,--no-insert-timestamp',
                 out / 'sources/Tests/Fixtures/JsnowPackedIntFloat.S', '-lkernel32', '-o', owned], 'owned-pe-build')
            pe = PreparePE.PE(owned.read_bytes()); data = pe.read(pe.entry, 4, 5)
            assert data.hex() == ('0f5bc0c3' if destination == 0 else '0f5bc9c3')
            install(pi, {pe.base + pe.entry})
            partition, translation = PreparePE.partition_dispatch, PreparePE.translation_units
            PreparePE.partition_dispatch = lambda body, ops, base: partition(body, ops, base, chunk_size=1)
            PreparePE.translation_units = lambda dec, body, meta, ops, groups: translation(dec, body, meta, ops, groups, chunk_size=1)
            try:
                manifest = PreparePE.prepare(owned, DECODER, out / 'prepared', partial=True,
                    execution_windows=[dict(rva=pe.entry, hex=data.hex(), provenanceSHA256=sha(owned))])
            finally:
                PreparePE.partition_dispatch, PreparePE.translation_units = partition, translation
            selected = manifest['operations'][pe.entry]
            assert selected['bytes'] == selected['guardExpectedBytes'] == data[:3].hex()
            assert selected.get('control') != 'unsupported' and selected['special'] == emit(selected, pe.base + pe.entry)
            receipt.setdefault('ownedManifestSHA256ByDestination', {})[str(destination)] = sha(out / 'prepared/manifest.json')
            core_sources = out / 'core-sources'; headers = core_sources / 'jsnow/Windows'; headers.mkdir(parents=True)
            for name, digest in runtime['runtimeSHA256'].items():
                if name.startswith('jsnow/Windows/'):
                    assert sha(frozen / name) == digest
                    p = core_sources / name; p.parent.mkdir(parents=True, exist_ok=True); p.write_bytes((frozen / name).read_bytes())
            test = core_sources / 'Tests/PreparedPackedIntFloatSessionChecks.c'; test.parent.mkdir(parents=True)
            test.write_bytes((out / 'sources/Tests/PreparedPackedIntFloatSessionChecks.c').read_bytes())
            units = [out / 'prepared' / n for n in manifest['translationUnits']]; assert units
            for level in ('O1', 'O3'):
                binary = out / ('core-' + level)
                run(['xcrun', 'clang', '-std=c11', '-' + level, '-g', '-Wall', '-Wextra', '-Werror',
                     '-fsanitize=address,undefined', '-fno-sanitize-recover=all', '-I', headers,
                     *units, test, '-pthread', '-o', binary], level + '-core-build')
                result = json.loads(run([binary], level + '-core-run'))
                assert result == dict(realCoreCases=5, generatedConversionOneBudgetUnit=True, staleCodeRejected=True,
                    nonExecutableRejected=True, unsupportedControlRejected=True, emptyQuotaRejected=True, gameplay=False)
                receipt['registerCoreChecks'].append(dict(optimization=level, destinationRegister=destination, **result))
            for index, unit in enumerate(units):
                run(['xcrun', 'clang', '-std=c11', '-O2', '-Wall', '-Wextra', '-Werror', '-target', 'arm64-apple-ios18.0',
                     '-isysroot', sdk, '-I', headers, '-c', unit, '-o', out / ('generated-arm64-' + str(index) + '.o')],
                    'arm64-generated-' + str(index))
        out = root_output
        for level in ('O1', 'O3'):
            effect = [r for r in receipt['registerChecks'] if r['optimization'] == level]
            actual = [r for r in receipt['registerCoreChecks'] if r['optimization'] == level]
            assert [r['destinationRegister'] for r in effect] == [0, 1]
            assert [r['destinationRegister'] for r in actual] == [0, 1]
            receipt['checks'].append(dict(optimization=level, destinationRegisters=[0, 1],
                stateCases=sum(r['stateCases'] for r in effect), controlRejections=sum(r['controlRejections'] for r in effect),
                allFourLanes=True, allStickyFlagCombinations=64, hostMxcsrUnchanged=True, intelHardwareOracle=True, gameplay=False))
            receipt['coreChecks'].append(dict(optimization=level, destinationRegisters=[0, 1],
                realCoreCases=sum(r['realCoreCases'] for r in actual), generatedConversionOneBudgetUnit=True,
                staleCodeRejected=True, nonExecutableRejected=True, unsupportedControlRejected=True,
                emptyQuotaRejected=True, failedCoreCPUStateUnchanged=True, allUnrelatedXMMRegistersPreserved=True, gameplay=False))
        decoder.close(); decoder = None
        assert all(sha(ROOT / n) == h for n, h in receipt['sourceSHA256'].items())
        assert all(sha(ROOT / n) == h for n, h in receipt['inputSHA256'].items())
        assert all(sha(ROOT / n) == h for n, h in receipt['compilerSourceSHA256'].items())
        assert all(sha(frozen / n) == h for n, h in runtime['runtimeSHA256'].items())
        receipt.update(status=STATUS, arm64CompilationOnly=True, completedUTC=datetime.now(timezone.utc).isoformat())
    except BaseException as error:
        receipt['failure'] = type(error).__name__ + ': ' + str(error)
        raise
    finally:
        if decoder is not None: decoder.close()
        out = locals().get('root_output', out)
        receipt['artifactSHA256'] = {str(p.relative_to(out)): sha(p) for p in sorted(out.rglob('*'))
                                    if p.is_file() and p.name != 'receipt.json'}
        (out / 'receipt.json').write_text(json.dumps(receipt, indent=2) + '\n')
        with lane.open('a') as log:
            log.write('JSNOW PACKED INT FLOAT DESTINATIONS DONE ' + receipt['status'] + ' lane released\n')
    print(json.dumps(dict(status=receipt['status'], checks=receipt['checks'], coreChecks=receipt['coreChecks'])))


if __name__ == '__main__':
    main()
