#!/usr/bin/env python3
"""Qualify two exact packed binary64/integer forms against Intel and owned PE.

No original title is executed. The original captured MXCSR is unobserved;
fixtures explicitly select default masked controls and every sticky combination.
"""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace

sys.dont_write_bytecode = True
import check_jsnow_constructor_batch_model as core
from jsnow_packed_double_int import floating, install
from jsnow_post_stop_requests import _StreamDecoder, DECODER

ROOT, BASE, read, sha = core.ROOT, core.BASE, core.read, core.sha
ADDRESSES = (0x1417fa18b, 0x1417fa197)
FORMS = ('660fe6c2', 'f30fe6d0')
STATUS = 'EXACT_PACKED_DOUBLE_INTEGER_CONVERSIONS_MATCH_INTEL_WITH_EXPLICIT_REJECTIONS_NOT_GAMEPLAY'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    out = parser.parse_args().output.resolve()
    out.relative_to(BASE)
    assert not out.exists()
    lane = ROOT / 'Reports/local/wine-pipeline.log'
    assert lane.read_text().splitlines()[-1].endswith('lane released')
    busy = {'clang', 'clang++', 'ld', 'make', 'cmake', 'xcodebuild', 'swiftc', 'swift-frontend', 'owned-startup'}
    assert not any(Path(name.strip()).name in busy
                   for name in subprocess.check_output(['ps', '-Ao', 'comm='], text=True).splitlines())
    names = ('Scripts/check_jsnow_packed_double_int.py', 'Scripts/jsnow_packed_double_int.py',
             'Tests/PreparedPackedDoubleIntChecks.c', 'Tests/PreparedPackedDoubleIntSessionChecks.c',
             'Tests/Fixtures/JsnowPackedDoubleInt.S', 'Scripts/jsnow_post_stop_requests.py',
             'Scripts/check_jsnow_constructor_batch_model.py')
    frozen = BASE / 'registry-runtime-v2'
    runtime_manifest = read(frozen / 'runtime-manifest.json')
    assert all(sha(frozen / name) == expected for name, expected in runtime_manifest['runtimeSHA256'].items())
    out.mkdir()
    receipt = dict(
        status='INCOMPLETE', startedUTC=datetime.now(timezone.utc).isoformat(),
        sourceSHA256={name: sha(ROOT / name) for name in names}, commands=[], checks=[], coreChecks=[],
        frozenRuntimeManifestSHA256=sha(frozen / 'runtime-manifest.json'),
        runtimeSHA256=runtime_manifest['runtimeSHA256'], runtimeSourcePath=str(frozen),
        referenceInstructionAddresses=[hex(at) for at in ADDRESSES], supportedForms=list(FORMS),
        references=[dict(
            url='https://www.intel.com/content/dam/www/public/us/en/documents/manuals/64-ia-32-architectures-software-developer-vol-2a-manual.pdf',
            order='253666-060US', sections=['CVTTPD2DQ', 'CVTDQ2PD'],
            printedPages=['3-265 through 3-268', '3-228 through 3-230']), dict(
            url='https://www.intel.com/content/dam/www/public/us/en/documents/manuals/64-ia-32-architectures-software-developer-vol-1-manual.pdf',
            sections=['11.5.2.2 Denormal-Operand Exception', 'Table E-13 Invalid Operations', 'Table E-18 Precision'])],
        guestMXCSRContract='default controls, all exceptions masked, all six prior sticky flags preserved',
        nondefaultControlsRejectedBeforeEffects=True, originalMXCSRObserved=False,
        hostFloatingPointUsedByConversion=False, originalGameExecuted=False, originalGamePatched=False,
        runtimeChanged=False, gameFrameProduced=False, phoneUsed=False, gameplayQualified=False)
    decoder = None

    def run(command, label, timeout=180):
        command = list(map(str, command))
        receipt['commands'].append(command)
        with (out / (label + '.stdout')).open('w') as stdout, (out / (label + '.stderr')).open('w') as stderr:
            subprocess.run(command, cwd=ROOT, stdout=stdout, stderr=stderr, check=True, timeout=timeout)
        return (out / (label + '.stdout')).read_text()

    with lane.open('a') as log:
        log.write('\nJSNOW PACKED DOUBLE INT sole qualification lane ' + out.name + '\n')
    try:
        for name in names:
            target = out / 'sources' / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes((ROOT / name).read_bytes())
        compiler = BASE / 'constructor-complete-profile-design-v1/compiler-tree/jsnow/Compiler'
        sys.path.insert(0, str(compiler))
        import PrepareInstructions as pi
        assert Path(pi.__file__).resolve() == compiler / 'PrepareInstructions.py'
        receipt['compilerSourceSHA256'] = {name: sha(compiler / name) for name in (
            'PrepareInstructions.py', 'PrepareFloatingInstructions.py', 'PreparePE.py', 'CompileBlocks.py')}
        previous = pi.floating_instruction
        install(pi)
        scoped = SimpleNamespace(floating_instruction=previous)
        install(scoped, frozenset(ADDRESSES))
        decoder = _StreamDecoder()
        receipt['decoderSHA256'] = sha(DECODER)

        def decode(value):
            raw = bytes.fromhex(value)
            assert 0 < len(raw) <= 15
            decoded = decoder.one(raw + bytes(15 - len(raw)))
            return dict(decoded, bytes=raw.hex()) if decoded['length'] == len(raw) else None

        rendered = []
        receipt['decoderFieldBindings'] = []
        for form, at, name in zip(FORMS, ADDRESSES, ('to_integer', 'from_integer'), strict=True):
            operation = decode(form)
            assert operation and operation['opcode'] == 0x1e6 and operation['length'] == 4
            assert operation['width'] == 1 and operation['kind'] == 0 and operation['address64'] is True
            assert operation['registerOperand'] and not any(operation[key] for key in ('locked', 'segment', 'rex', 'rexW'))
            assert (operation['reg'], operation['rm'], operation['operand16'], operation['repeat']) == (
                (0, 2, 1, 0) if form == FORMS[0] else (2, 0, 0, 3))
            assert previous(operation, at) is None
            lines = floating(operation, at)
            assert lines and pi.special_instruction(operation, at) == lines
            assert scoped.floating_instruction(operation, at) == lines
            for outside in (at - 1, at + 1, at + 4, 0x140001000):
                assert outside not in ADDRESSES
                assert scoped.floating_instruction(operation, outside) == previous(operation, outside) is None
            receipt['decoderFieldBindings'].append(dict(address=hex(at), bytes=form, operation=operation))
            rendered.append('static int ' + name + '(JNPreparedCPU *cpu){\n' + '\n'.join(lines) + '\nreturn 1;}\n')
        (out / 'PackedDoubleIntForms.inc').write_text('\n'.join(rendered))
        rejected = {prefix + '0fe6' + format(modrm, '02x')
                    for prefix in ('66', 'f3') for modrm in range(0xc0, 0x100)} - set(FORMS)
        rejected |= {prefix + '0fe6' + operand for prefix in ('66', 'f3')
                     for operand in ('00', '0500000000')}
        rejected |= {'0fe6c2', 'f20fe6c2', 'f20fe6d0', '660fe6c200', 'f30fe6d000'}
        rejected |= {prefix + form for prefix in ('66', '67', 'f0', 'f2', 'f3', '2e', '64', '65') for form in FORMS}
        rejected |= {prefix + rex + '0fe6' + operand for prefix, operand in (('66', 'c2'), ('f3', 'd0'))
                     for rex in ('40', '41', '44', '48', '4f')}
        receipt['rejectedEncodings'] = []
        for value in sorted(rejected):
            try:
                operation = decode(value)
            except ValueError:
                operation = None
            assert operation is None or all(floating(operation, at) is None for at in ADDRESSES)
            if operation is not None:
                for at in (*ADDRESSES, 0x140001000):
                    assert scoped.floating_instruction(operation, at) == previous(operation, at)
            receipt['rejectedEncodings'].append(value)
        receipt['otherFormsRejected'] = len(receipt['rejectedEncodings'])
        decoder.close()
        decoder = None
        expected = dict(toIntegerCases=262144, fromIntegerCases=65536, controlRejections=1024,
                        allStickyFlagCombinations=64, allBinary64ExponentFields=True,
                        mixedExceptionalLanes=True, upper64ZeroChecked=True, fullCPUCompared=True,
                        hostMXCSRUnchanged=True, gameplay=False)
        for level in ('O1', 'O3'):
            binary = out / ('forms-' + level)
            run(['xcrun', 'clang', '-std=c11', '-' + level, '-g', '-Wall', '-Wextra', '-Werror',
                 '-fsanitize=address,undefined', '-fno-sanitize-recover=all', '-mno-red-zone',
                 '-I', frozen / 'jsnow/Windows', '-I', out,
                 out / 'sources/Tests/PreparedPackedDoubleIntChecks.c', '-o', binary], level + '-build')
            result = json.loads(run([binary], level + '-run'))
            assert result == expected
            receipt['checks'].append(dict(optimization=level, **result, intelHardwareOracle=True))
        sdk = run(['xcrun', '--sdk', 'iphoneos', '--show-sdk-path'], 'sdk').strip()
        run(['xcrun', 'clang', '-std=c11', '-O2', '-Wall', '-Wextra', '-Werror',
             '-target', 'arm64-apple-ios18.0', '-isysroot', sdk, '-I', frozen / 'jsnow/Windows', '-I', out,
             '-c', out / 'sources/Tests/PreparedPackedDoubleIntChecks.c', '-o', out / 'forms-arm64.o'], 'arm64')
        cc = ROOT / 'ThirdParty/downloads/llvm-mingw-20260421-ucrt-macos-universal/bin/x86_64-w64-mingw32-clang'
        owned = out / 'packed-double-owned.exe'
        run([cc, '-nostdlib', '-Wl,--entry,PackedDoubleMain', '-Wl,--subsystem,console', '-Wl,--no-insert-timestamp',
             out / 'sources/Tests/Fixtures/JsnowPackedDoubleInt.S', '-lkernel32', '-o', owned], 'owned-build')
        import PreparePE
        pe = PreparePE.PE(owned.read_bytes())
        data = pe.read(pe.entry, 9, 5)
        assert data.hex() == ''.join(FORMS) + 'c3'
        partition, translation = PreparePE.partition_dispatch, PreparePE.translation_units
        PreparePE.partition_dispatch = lambda body, ops, base: partition(body, ops, base, chunk_size=1)
        PreparePE.translation_units = lambda dec, body, meta, ops, groups: translation(dec, body, meta, ops, groups, chunk_size=1)
        try:
            manifest = PreparePE.prepare(owned, DECODER, out / 'prepared', partial=True,
                execution_windows=[dict(rva=pe.entry, hex=data.hex(), provenanceSHA256=sha(owned))])
        finally:
            PreparePE.partition_dispatch, PreparePE.translation_units = partition, translation
        assert all(operation.get('control') != 'unsupported' for operation in manifest['operations'].values())
        target = out / 'core-sources/jsnow/Windows'
        target.mkdir(parents=True)
        for name, expected_hash in runtime_manifest['runtimeSHA256'].items():
            if name.startswith('jsnow/Windows/'):
                source = frozen / name
                assert sha(source) == expected_hash
                destination = out / 'core-sources' / name
                destination.parent.mkdir(parents=True, exist_ok=True)
                destination.write_bytes(source.read_bytes())
        test = out / 'core-sources/Tests/PreparedPackedDoubleIntSessionChecks.c'
        test.parent.mkdir(parents=True)
        test.write_bytes((ROOT / 'Tests/PreparedPackedDoubleIntSessionChecks.c').read_bytes())
        units = [out / 'prepared' / name for name in manifest['translationUnits']]
        for level in ('O1', 'O3'):
            binary = out / ('core-' + level)
            run(['xcrun', 'clang', '-std=c11', '-' + level, '-g', '-Wall', '-Wextra', '-Werror',
                 '-fsanitize=address,undefined', '-fno-sanitize-recover=all', '-I', target,
                 *units, test, '-pthread', '-o', binary], level + '-core-build')
            result = json.loads(run([binary], level + '-core-run'))
            assert result == dict(realCoreCases=10, generatedBudgetAndGuards=True, bothForms=True, gameplay=False)
            receipt['coreChecks'].append(dict(optimization=level, **result))
        for index, unit in enumerate(units):
            run(['xcrun', 'clang', '-std=c11', '-O2', '-Wall', '-Wextra', '-Werror',
                 '-target', 'arm64-apple-ios18.0', '-isysroot', sdk, '-I', target,
                 '-c', unit, '-o', out / ('generated-arm64-' + str(index) + '.o')], 'arm64-generated-' + str(index))
        assert all(sha(ROOT / name) == expected_hash for name, expected_hash in receipt['sourceSHA256'].items())
        assert all(sha(frozen / name) == expected_hash for name, expected_hash in receipt['runtimeSHA256'].items())
        receipt.update(status=STATUS, arm64CompilationOnly=True, hostMXCSRPreserved=True,
                       invalidAndPrecisionStickyFlagsCompared=True,
                       actualCapturedOperandTestedAsOwnedFixture=True, originalEntireMathTailQualified=False)
    except BaseException as error:
        receipt['failure'] = type(error).__name__ + ': ' + str(error)
        raise
    finally:
        if decoder is not None:
            decoder.close()
        receipt['artifactSHA256'] = {str(path.relative_to(out)): sha(path) for path in out.rglob('*')
                                    if path.is_file() and path.name != 'receipt.json'}
        receipt['finishedUTC'] = datetime.now(timezone.utc).isoformat()
        (out / 'receipt.json').write_text(json.dumps(receipt, indent=2) + '\n')
        with lane.open('a') as log:
            log.write('JSNOW PACKED DOUBLE INT DONE ' + receipt['status'] + ' lane released\n')
    print(json.dumps({key: receipt[key] for key in ('status', 'checks', 'coreChecks')}))


if __name__ == '__main__':
    main()
