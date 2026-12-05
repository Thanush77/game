#!/usr/bin/env python3
"""Qualify the exact captured SQRTPS form against Intel and an owned PE.

Only root executes this single build lane. Original game data is read for
binding, never executed here. ARM64 compilation is not a device result.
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
from jsnow_packed_sqrt import floating, install
from jsnow_post_stop_requests import _StreamDecoder, DECODER, DECODER_SHA256

ROOT, BASE, read, sha = core.ROOT, core.BASE, core.read, core.sha
ADDRESS, FORM = 0x14196c448, '0f51c8'
STATUS = 'EXACT_CAPTURED_SQRTPS_MATCHES_INTEL_AND_OWNED_CORE_WITH_EXPLICIT_REJECTIONS_NOT_GAMEPLAY'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    out = parser.parse_args().output.resolve();out.relative_to(BASE)
    assert not out.exists(), 'Fresh output required'
    assert platform.machine() == 'x86_64'
    assert subprocess.check_output(['sysctl', '-n', 'machdep.cpu.vendor'], text=True).strip() == 'GenuineIntel'
    translated = subprocess.run(['sysctl', '-in', 'sysctl.proc_translated'], capture_output=True, text=True)
    assert translated.stdout.strip() != '1'
    lane = ROOT / 'Reports/local/wine-pipeline.log'
    assert lane.read_text().splitlines()[-1].endswith('lane released')
    busy = {'clang', 'clang++', 'ld', 'make', 'cmake', 'xcodebuild', 'swiftc', 'swift-frontend', 'owned-startup'}
    assert not any(Path(name.strip()).name in busy
                   for name in subprocess.check_output(['ps', '-Ao', 'comm='], text=True).splitlines())
    names = ('Scripts/check_jsnow_packed_sqrt.py', 'Scripts/jsnow_packed_sqrt.py',
             'Tests/PreparedPackedSqrtChecks.c', 'Tests/PreparedPackedSqrtSessionChecks.c',
             'Tests/Fixtures/JsnowPackedSqrt.S', 'Scripts/jsnow_post_stop_requests.py',
             'Scripts/check_jsnow_constructor_batch_model.py')
    frozen = BASE / 'registry-runtime-v2';runtime_manifest = read(frozen / 'runtime-manifest.json')
    assert all(sha(frozen / name) == expected for name, expected in runtime_manifest['runtimeSHA256'].items())
    capture = BASE / 'gta-cross-window-body-startup-v2';captured = read(capture / 'receipt.json')
    core.verify_files(capture, captured)
    assert captured['status'] == 'BOUNDED_ORIGINAL_GTA_BATCH_OBSERVED_NOT_GAMEPLAY' and captured['stage'] == 'complete'
    raw = read(capture / 'reentry.stdout');assert raw == captured['result']
    assert raw['status'] == 9 and raw['stopAddress'] == raw['resumeAddress'] == hex(ADDRESS)
    sample = raw['sliceSamples'][-1]
    assert sample['xmm'][0] == 'a4706b42000000000000000000000000'
    parent = BASE / 'gta-observed-cross-window-body-code-v2';manifest = read(parent / 'prepared/manifest.json')
    assert captured['preparedReceiptSHA256'] == sha(parent / 'receipt.json')
    assert captured['manifestSHA256'] == sha(parent / 'prepared/manifest.json')
    old = manifest['operations'][str(ADDRESS - 0x140000000)]
    assert old['bytes'] == old['guardExpectedBytes'] == FORM and old['control'] == 'unsupported'
    compiler = BASE / 'constructor-complete-profile-design-v1/compiler-tree/jsnow/Compiler'
    protected = (frozen, compiler.parent.parent.parent, capture, parent,
                 BASE / 'local-source-v1', BASE / 'constructor-complete-profile-design-v1')
    assert all(out != path and path not in out.parents for path in protected)
    assert sha(DECODER) == DECODER_SHA256 == manifest['decoderSHA256']
    compiler_sources = {name: sha(compiler / name) for name in (
        'PreparePE.py', 'CompileBlocks.py', 'PrepareInstructions.py', 'PrepareVectorInstructions.py',
        'PrepareFloatingInstructions.py', 'PEMetadata.py', 'PEImageStorage.py',
        'PartitionPrepared.py', 'PreparedUnits.py')}
    assert compiler_sources and all(manifest['sourceSHA256']['jsnow/Compiler/' + name] == value
                                    for name, value in compiler_sources.items())
    compiler_support = {name: sha(compiler.parent.parent / name) for name in
               ('Scripts/generate_aot_block_replay.py', 'jsnow/Windows/PreparedAddressSpace.h')}
    assert all(value == manifest['sourceSHA256'][name] for name, value in compiler_support.items())
    out.mkdir()
    receipt = dict(schema='jsnow.exact-captured-sqrtps-qualification/1', status='INCOMPLETE',
        startedUTC=datetime.now(timezone.utc).isoformat(), sourceSHA256={name: sha(ROOT / name) for name in names},
        commands=[], checks=[], coreChecks=[], compilerSupportSHA256=compiler_support,
        frozenRuntimeManifestSHA256=sha(frozen / 'runtime-manifest.json'),
        runtimeSHA256=runtime_manifest['runtimeSHA256'], runtimeSourcePath=str(frozen),
        captureReceiptSHA256=sha(capture / 'receipt.json'), capturePath=str(capture),
        preparedReceiptSHA256=sha(parent / 'receipt.json'), manifestSHA256=sha(parent / 'prepared/manifest.json'),
        referenceInstructionAddress=hex(ADDRESS), supportedForm=FORM,
        capturedXMM0=sample['xmm'][0], originalMXCSRObserved=False,
        references=[dict(url='https://www.intel.com/content/www/us/en/developer/articles/technical/floating-point-reference-sheet-for-intel-architecture.html',
            sections=['MXCSR controls and status', 'Square root result and exception rules']), dict(
            url='https://www.intel.com/content/dam/www/public/us/en/documents/manuals/64-ia-32-architectures-software-developer-vol-2b-manual.pdf',
            order='253667-060US', printedPages=['4-635 through 4-637'],
            sections=['SQRTPS', 'SIMD floating-point exceptions'])],
        guestMXCSRContract='default masked nearest-even controls; all six prior sticky flags preserved',
        acceptedInputs='positive finite normal binary32 and both signed zeros',
        rejectedInputs='negative nonzero, subnormal, infinity, NaN; all unsupported controls',
        nondefaultControlsRejectedBeforeEffects=True, hostFloatingPointUsedByHelper=False,
        hostOracleArchitecture=platform.machine(), hostOracleVendor='GenuineIntel',
        integerAlgorithm='24-step restoring root of M<<23, nearest rounding r>q, PE iff remainder nonzero',
        actualRegisterAliasAdmitted=False, originalGameExecuted=False, originalGamePatched=False,
        runtimeChanged=False, gameFrameProduced=False, phoneUsed=False, gameplayQualified=False)
    decoder = None

    def run(command, label, timeout=180):
        command = list(map(str, command));receipt['commands'].append(command)
        with (out / (label + '.stdout')).open('w') as stdout, (out / (label + '.stderr')).open('w') as stderr:
            subprocess.run(command, cwd=ROOT, stdout=stdout, stderr=stderr, check=True, timeout=timeout)
        return (out / (label + '.stdout')).read_text()

    with lane.open('a') as log:log.write('\nJSNOW PACKED SQRT sole qualification lane ' + out.name + '\n')
    try:
        for name in names:
            target = out / 'sources' / name;target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes((ROOT / name).read_bytes())
        sys.path.insert(0, str(compiler));import PrepareInstructions as pi
        assert Path(pi.__file__).resolve() == compiler / 'PrepareInstructions.py'
        receipt['compilerSourceSHA256'] = compiler_sources
        previous = pi.floating_instruction;install(pi)
        scoped = SimpleNamespace(floating_instruction=previous);install(scoped, frozenset((ADDRESS,)))
        decoder = _StreamDecoder();receipt['decoderSHA256'] = sha(DECODER)

        def decode(value):
            code = bytes.fromhex(value);assert 0 < len(code) <= 15
            operation = decoder.one(code + bytes(15 - len(code)))
            return dict(operation, bytes=code.hex()) if operation['length'] == len(code) else None

        operation = decode(FORM);assert operation is not None
        assert previous(operation, ADDRESS) is None
        lines = floating(operation, ADDRESS);assert lines
        assert pi.special_instruction(operation, ADDRESS) == scoped.floating_instruction(operation, ADDRESS) == lines
        for outside in (ADDRESS - 1, ADDRESS + 1, ADDRESS + 3, 0x140001000):
            assert scoped.floating_instruction(operation, outside) == previous(operation, outside) is None
        receipt['decoderFieldBinding'] = operation
        (out / 'PackedSqrtForm.inc').write_text('static int square_root(JNPreparedCPU *cpu){\n' + '\n'.join(lines) + '\nreturn 1;}\n')
        rejected = {'0f51' + format(modrm, '02x') for modrm in range(0xc0, 0x100)} - {FORM}
        rejected |= {'0f5100', '0f510500000000', FORM + '00'}
        rejected |= {prefix + FORM for prefix in ('66', '67', 'f0', 'f2', 'f3', '2e', '64', '65', '40', '41', '44', '48', '4f')}
        receipt['rejectedEncodings'] = []
        for value in sorted(rejected):
            try:op = decode(value)
            except ValueError:op = None
            assert op is None or floating(op, ADDRESS) is None
            if op is not None:
                assert scoped.floating_instruction(op, ADDRESS) == previous(op, ADDRESS)
            receipt['rejectedEncodings'].append(value)
        receipt['otherFormsRejected'] = len(receipt['rejectedEncodings']);decoder.close();decoder = None
        expected = dict(intelVectors=262144, atomicRejections=3584, allStickyFlagCombinations=64,
            allNormalExponentFields=True, capturedVector=True, signedZeros=True,
            fullCPUCompared=True, hostMXCSRUnchanged=True, gameplay=False)
        for level in ('O1', 'O3'):
            binary = out / ('forms-' + level)
            run(['xcrun', 'clang', '-std=c11', '-' + level, '-g', '-Wall', '-Wextra', '-Werror',
                 '-fsanitize=address,undefined', '-fno-sanitize-recover=all', '-mno-red-zone',
                 '-I', frozen / 'jsnow/Windows', '-I', out,
                 out / 'sources/Tests/PreparedPackedSqrtChecks.c', '-o', binary], level + '-build')
            result = json.loads(run([binary], level + '-run'));assert result == expected
            receipt['checks'].append(dict(optimization=level, **result, intelHardwareOracle=True))
        sdk = run(['xcrun', '--sdk', 'iphoneos', '--show-sdk-path'], 'sdk').strip()
        run(['xcrun', 'clang', '-std=c11', '-O2', '-Wall', '-Wextra', '-Werror',
             '-target', 'arm64-apple-ios18.0', '-isysroot', sdk, '-I', frozen / 'jsnow/Windows', '-I', out,
             '-c', out / 'sources/Tests/PreparedPackedSqrtChecks.c', '-o', out / 'forms-arm64.o'], 'arm64')
        cc = ROOT / 'ThirdParty/downloads/llvm-mingw-20260421-ucrt-macos-universal/bin/x86_64-w64-mingw32-clang'
        owned = out / 'packed-sqrt-owned.exe'
        run([cc, '-nostdlib', '-Wl,--entry,PackedSqrtMain', '-Wl,--subsystem,console', '-Wl,--no-insert-timestamp',
             out / 'sources/Tests/Fixtures/JsnowPackedSqrt.S', '-lkernel32', '-o', owned], 'owned-build')
        import PreparePE
        pe = PreparePE.PE(owned.read_bytes());data = pe.read(pe.entry, 4, 5);assert data.hex() == FORM + 'c3'
        partition, translation = PreparePE.partition_dispatch, PreparePE.translation_units
        PreparePE.partition_dispatch = lambda body, ops, base: partition(body, ops, base, chunk_size=1)
        PreparePE.translation_units = lambda dec, body, meta, ops, groups: translation(dec, body, meta, ops, groups, chunk_size=1)
        try:
            manifest = PreparePE.prepare(owned, DECODER, out / 'prepared', partial=True,
                execution_windows=[dict(rva=pe.entry, hex=data.hex(), provenanceSHA256=sha(owned))])
        finally:PreparePE.partition_dispatch, PreparePE.translation_units = partition, translation
        assert all(op.get('control') != 'unsupported' for op in manifest['operations'].values())
        target = out / 'core-sources/jsnow/Windows';target.mkdir(parents=True)
        for name, expected_hash in runtime_manifest['runtimeSHA256'].items():
            if name.startswith('jsnow/Windows/'):
                source = frozen / name;assert sha(source) == expected_hash
                destination = out / 'core-sources' / name;destination.parent.mkdir(parents=True, exist_ok=True)
                destination.write_bytes(source.read_bytes())
        test = out / 'core-sources/Tests/PreparedPackedSqrtSessionChecks.c';test.parent.mkdir(parents=True)
        test.write_bytes((ROOT / 'Tests/PreparedPackedSqrtSessionChecks.c').read_bytes())
        units = [out / 'prepared' / name for name in manifest['translationUnits']]
        for level in ('O1', 'O3'):
            binary = out / ('core-' + level)
            run(['xcrun', 'clang', '-std=c11', '-' + level, '-g', '-Wall', '-Wextra', '-Werror',
                 '-fsanitize=address,undefined', '-fno-sanitize-recover=all', '-I', target,
                 *units, test, '-pthread', '-o', binary], level + '-core-build')
            result = json.loads(run([binary], level + '-core-run'))
            assert result == dict(realCoreCases=10, generatedBudgetAndGuards=True, lateLaneAtomicity=True, gameplay=False)
            receipt['coreChecks'].append(dict(optimization=level, **result))
        for index, unit in enumerate(units):
            run(['xcrun', 'clang', '-std=c11', '-O2', '-Wall', '-Wextra', '-Werror',
                 '-target', 'arm64-apple-ios18.0', '-isysroot', sdk, '-I', target,
                 '-c', unit, '-o', out / ('generated-arm64-' + str(index) + '.o')], 'arm64-generated-' + str(index))
        assert all(sha(ROOT / name) == value for name, value in receipt['sourceSHA256'].items())
        assert all(sha(frozen / name) == value for name, value in receipt['runtimeSHA256'].items())
        assert all(sha(compiler / name) == value for name, value in receipt['compilerSourceSHA256'].items())
        assert all(sha(compiler.parent.parent / name) == value for name, value in compiler_support.items())
        receipt.update(status=STATUS, arm64CompilationOnly=True, hostMXCSRPreserved=True,
                       capturedVectorCheckedAsOwnedFixture=True, originalEntireMathTailQualified=False)
    except BaseException as error:
        receipt['failure'] = type(error).__name__ + ': ' + str(error);raise
    finally:
        if decoder is not None:decoder.close()
        receipt['artifactSHA256'] = {str(p.relative_to(out)): sha(p) for p in out.rglob('*')
                                    if p.is_file() and p.name != 'receipt.json'}
        receipt['finishedUTC'] = datetime.now(timezone.utc).isoformat()
        (out / 'receipt.json').write_text(json.dumps(receipt, indent=2) + '\n')
        with lane.open('a') as log:log.write('JSNOW PACKED SQRT DONE ' + receipt['status'] + ' lane released\n')
    print(json.dumps({key: receipt[key] for key in ('status', 'checks', 'coreChecks')}))


if __name__ == '__main__':main()
