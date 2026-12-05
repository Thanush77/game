#!/usr/bin/env python3
"""Qualify exact signed DWORD memory division using owned Intel/core fixtures.

No original title is prepared, changed or executed. The actual original divisor
was not captured. Divide exceptions remain explicit unsupported boundaries;
Windows #DE/SEH delivery and whole caller behavior are not qualified.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import platform
import subprocess
import sys
from types import SimpleNamespace

sys.dont_write_bytecode = True
from jsnow_post_stop_requests import _StreamDecoder, DECODER, MAX_INSTRUCTIONS
from jsnow_signed_div_memory32 import signed_div32, install

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'Reports/local/jsnow-gta-intake-20261109'
PC, FORM = 0x14096240f, 'f77b24'
STATUS = 'EXACT_SIGNED_DIV_MEMORY32_MATCHES_INTEL_WITH_EXPLICIT_FAULT_REJECTIONS_NOT_GAMEPLAY'
EFFECT_EXPECTED = dict(intelCases=65536, sourceAliasCases=4096, faultRejections=16384,
    memoryReadRejections=65536, fullCPUCompared=True, sourceBytesPreserved=True,
    independentWideIntegerClassification=True,
    undefinedArithmeticFlagsPolicy='preserve-not-hardware-equivalence',
    intelHardwareOracle=True, gameplay=False)
CORE_EXPECTED = dict(realCoreCases=21, memoryPermissionsAndInstructionGuards=True,
    readonlyAndUnalignedOperandReads=True, rangeFaultsBudgetCancellationAndTerminalLatching=True,
    explicitDivideFaultsBeforeMutation=True, nondefaultFPControlsPreserved=True, gameplay=False)


def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    out = parser.parse_args().output.resolve()
    out.relative_to(BASE)
    assert not out.exists(), 'Fresh directory required; preserve failed attempts'
    assert platform.machine() == 'x86_64', 'Raw execution oracle requires actual Intel hardware'
    vendor = subprocess.check_output(['sysctl', '-n', 'machdep.cpu.vendor'], text=True).strip()
    translated = subprocess.run(['sysctl', '-in', 'sysctl.proc_translated'], text=True,
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False)
    assert vendor == 'GenuineIntel' and translated.stdout.strip() != '1'
    lane = ROOT / 'Reports/local/wine-pipeline.log'
    assert lane.read_text().splitlines()[-1].endswith('lane released')
    busy = {'clang', 'clang++', 'ld', 'make', 'cmake', 'xcodebuild', 'swiftc', 'swift-frontend', 'owned-startup'}
    assert not any(Path(value.strip()).name in busy for value in
        subprocess.check_output(['ps', '-Ao', 'comm='], text=True).splitlines())
    names = ('Scripts/check_jsnow_signed_div_memory32.py', 'Scripts/jsnow_signed_div_memory32.py',
        'Scripts/jsnow_post_stop_requests.py', 'Tests/PreparedSignedDivMemory32Checks.c',
        'Tests/PreparedSignedDivMemory32SessionChecks.c', 'Tests/Fixtures/JsnowSignedDivMemory32.S')
    frozen = BASE / 'registry-runtime-v2'
    runtime_path = frozen / 'runtime-manifest.json'
    runtime = json.loads(runtime_path.read_text())['runtimeSHA256']
    assert all(sha(frozen/name) == digest for name, digest in runtime.items())
    out.mkdir()
    report = dict(status='INCOMPLETE', startedUTC=datetime.now(timezone.utc).isoformat(),
        sourceSHA256={name: sha(ROOT/name) for name in names}, runtimeSHA256=runtime,
        runtimeManifestSHA256=sha(runtime_path), decoderSHA256=sha(DECODER), commands=[], checks=[], coreChecks=[],
        referenceAddress=hex(PC), referenceForm=FORM, hostOracleArchitecture=platform.machine(),
        hostOracleVendor=vendor, hostOracleProcessTranslated=False,
        originalGameExecuted=False, actualGameSiteAdmitted=False, originalDivisorObserved=False,
        actualGameResultPredicted=False, runtimeChanged=False, phoneUsed=False, gameplayQualified=False,
        sourceAliasScope='artificial CPU-struct/source overlap; not a PreparedPE guest mapping',
        undefinedArithmeticFlagsPolicy='deterministically preserve; not equality to Intel undefined flags',
        divideExceptionDeliveryImplemented=False, wholeCallerBehaviorQualified=False,
        faultPolicy='zero/quotient overflow stop UNSUPPORTED before register outputs; no Windows #DE/SEH delivery')
    decoder = None

    def run(command, label, timeout=180):
        command = list(map(str, command));report['commands'].append(command)
        with (out/(label+'.stdout')).open('w') as stdout, (out/(label+'.stderr')).open('w') as stderr:
            subprocess.run(command, cwd=ROOT, stdout=stdout, stderr=stderr, check=True, timeout=timeout)
        return (out/(label+'.stdout')).read_text()

    with lane.open('a') as log:
        log.write('\nJSNOW SIGNED MEMORY DIV32 sole qualification lane '+out.name+'\n')
    try:
        for name in names:
            target = out/'sources'/name;target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes((ROOT/name).read_bytes())
        compiler = BASE/'constructor-complete-profile-design-v1/compiler-tree/jsnow/Compiler'
        compiler_source = {str(path.relative_to(compiler)): sha(path) for path in compiler.rglob('*.py')}
        sys.path.insert(0, str(compiler))
        import PrepareInstructions as pi
        import PreparePE
        assert Path(pi.__file__).resolve() == compiler/'PrepareInstructions.py'
        assert Path(PreparePE.__file__).resolve() == compiler/'PreparePE.py'
        report['compilerSourceSHA256'] = compiler_source
        decoder = _StreamDecoder()

        def decode(value):
            nonlocal decoder
            if decoder.count >= MAX_INSTRUCTIONS:
                decoder.close()
                decoder = _StreamDecoder()
            raw = bytes.fromhex(value)
            op = decoder.one(raw+bytes(max(0, 15-len(raw))))
            return dict(op, bytes=value) if op['length'] == len(raw) else None

        operation = decode(FORM);assert operation and signed_div32(operation, PC)
        report['decoderFieldBinding'] = operation
        previous = pi.special_instruction
        assert previous(operation, PC) is None, 'Do not replace an existing emitter'
        scoped = SimpleNamespace(special_instruction=previous)
        install(scoped, {PC})
        assert scoped.special_instruction(operation, PC) == signed_div32(operation, PC)
        for outside in (PC-1, PC+1, PC+3, 0x140001000):
            assert scoped.special_instruction(operation, outside) == previous(operation, outside)
        for retained in ('f7f9', '48f7f1'):
            op = decode(retained);assert op and previous(op, PC) is not None
            assert scoped.special_instruction(op, PC) == previous(op, PC)
        report['retainedPriorSigned32AndUnsigned64RegisterFormsUnchanged'] = 2
        variants = {prefix+FORM for prefix in ('66', '67', 'f0', 'f2', 'f3', '2e', '64', '65', '40', '44', '48')}
        variants |= {'f7'+format(modrm, '02x')+'24' for modrm in range(256) if modrm != 0x7b}
        variants |= {'f77b'+format(disp, '02x') for disp in range(256) if disp != 36}
        variants |= {FORM+'00', FORM[:-2]}
        rejected = []
        for value in sorted(variants):
            try:
                bad = decode(value)
            except ValueError:
                bad = None
            assert bad is None or signed_div32(bad, PC) is None, value
            if bad is not None:
                assert scoped.special_instruction(bad, PC) == previous(bad, PC)
            rejected.append(value)
        report['rejectedEncodings'] = rejected
        changes = dict(opcode=0xf6, kind=1, alu=6, reg=6, rm=2, length=2, width=8,
            registerOperand=True, address64=False, base=2, index=1, scale=1,
            ripRelative=True, displacement=35, immediate=1, segment=1, locked=1,
            repeat=1, operand16=1, rex=1, rexW=1, bytes='f77b25')
        for field, value in changes.items():
            altered=dict(operation);altered[field]=value
            assert signed_div32(altered, PC) is None, field
        report['alteredMetadataRejections'] = len(changes)
        emitted = 'int jn_signed_memory32_emitted(JNPreparedCPU *cpu){\n'+'\n'.join(signed_div32(operation, PC))+'\nreturn 1;\n}\n'
        (out/'SignedDivMemory32.inc').write_text(emitted)
        report['referenceBodySHA256'] = sha(out/'SignedDivMemory32.inc')
        for level in ('O1', 'O3'):
            binary = out/('signed-memory-effect-'+level)
            run(['xcrun','clang','-std=c11','-'+level,'-g','-Wall','-Wextra','-Werror',
                 '-fsanitize=address,undefined','-fno-sanitize-recover=all',
                 '-I',frozen/'jsnow/Windows','-I',out,
                 out/'sources/Tests/PreparedSignedDivMemory32Checks.c','-o',binary],level+'-effect-build')
            result = json.loads(run([binary],level+'-effect-run'))
            assert result == EFFECT_EXPECTED, result
            report['checks'].append(dict(optimization=level, **result))
        sdk = run(['xcrun','--sdk','iphoneos','--show-sdk-path'],'sdk').strip()
        run(['xcrun','clang','-std=c11','-O2','-Wall','-Wextra','-Werror',
             '-target','arm64-apple-ios18.0','-isysroot',sdk,
             '-I',frozen/'jsnow/Windows','-I',out,'-c',
             out/'sources/Tests/PreparedSignedDivMemory32Checks.c','-o',out/'effect-arm64.o'],'arm64-effect')
        cc = ROOT/'ThirdParty/downloads/llvm-mingw-20260421-ucrt-macos-universal/bin/x86_64-w64-mingw32-clang'
        owned = out/'signed-memory-owned.exe'
        run([cc,'-nostdlib','-Wl,--entry,SignedDivMemory32Main','-Wl,--subsystem,console',
             '-Wl,--no-insert-timestamp',out/'sources/Tests/Fixtures/JsnowSignedDivMemory32.S',
             '-lkernel32','-o',owned],'owned-pe-build')
        pe = PreparePE.PE(owned.read_bytes())
        code = pe.read(pe.entry,4,5);assert code == bytes.fromhex(FORM+'c3')
        sections = [section for section in pe.sections if section['permissions'] == 3 and
            pe.read(section['rva'],4,1) == (7).to_bytes(4,'little')]
        assert len(sections) == 1
        data = pe.base+sections[0]['rva'];owned_pc = pe.base+pe.entry
        (out/'SignedDivMemory32Address.inc').write_text(
            '#define SIGNED_DIV_MEMORY_DATA_ADDR UINT64_C(0x'+format(data,'x')+')\n')
        install(pi, {owned_pc})
        # PreparePE imports this callable by value. Replacing the module field
        # alone would leave the owned preparation on its older dispatcher.
        prepared_special = PreparePE.special_instruction
        PreparePE.special_instruction = pi.special_instruction
        report['preparePEEmitterBoundAfterInstall'] = True
        partition, translation = PreparePE.partition_dispatch, PreparePE.translation_units
        PreparePE.partition_dispatch = lambda body, ops, base: partition(body, ops, base, chunk_size=1)
        PreparePE.translation_units = lambda dec, body, meta, ops, groups: translation(dec, body, meta, ops, groups, chunk_size=1)
        try:
            manifest = PreparePE.prepare(owned,DECODER,out/'prepared',partial=True,
                execution_windows=[dict(rva=pe.entry,hex=code.hex(),provenanceSHA256=sha(owned))])
        finally:
            PreparePE.partition_dispatch, PreparePE.translation_units = partition, translation
            PreparePE.special_instruction = prepared_special
        assert all(op.get('control') != 'unsupported' for op in manifest['operations'].values())
        # The compiler return value uses integer RVAs; JSON persistence uses
        # string keys. Read this in-memory result in its native key domain.
        owned_operation = manifest['operations'][pe.entry]
        assert owned_operation['special'] == signed_div32(operation, PC)
        assert owned_operation['bytes'] == FORM and owned_operation['guardExpectedBytes'] == FORM
        report['ownedPEInputSHA256'] = sha(owned)
        report['ownedManifestSHA256'] = sha(out/'prepared/manifest.json')
        report['ownedEffectIdenticalToReference'] = True
        core = out/'core-sources';headers = core/'jsnow/Windows';headers.mkdir(parents=True)
        for name, digest in runtime.items():
            if name.startswith('jsnow/Windows/'):
                assert sha(frozen/name) == digest
                destination = core/name;destination.parent.mkdir(parents=True,exist_ok=True)
                destination.write_bytes((frozen/name).read_bytes())
        test = core/'Tests/PreparedSignedDivMemory32SessionChecks.c';test.parent.mkdir(parents=True)
        test.write_bytes((ROOT/'Tests/PreparedSignedDivMemory32SessionChecks.c').read_bytes())
        units = [out/'prepared'/name for name in manifest['translationUnits']]
        assert units and len(units) == 3
        for level in ('O1','O3'):
            binary = out/('signed-memory-core-'+level)
            run(['xcrun','clang','-std=c11','-'+level,'-g','-Wall','-Wextra','-Werror',
                 '-fsanitize=address,undefined','-fno-sanitize-recover=all','-I',headers,'-I',out,
                 *units,test,'-pthread','-o',binary],level+'-core-build')
            result = json.loads(run([binary],level+'-core-run'))
            assert result == CORE_EXPECTED, result
            report['coreChecks'].append(dict(optimization=level, **result))
        for index, unit in enumerate([*units,test]):
            run(['xcrun','clang','-std=c11','-O2','-Wall','-Wextra','-Werror',
                 '-target','arm64-apple-ios18.0','-isysroot',sdk,'-I',headers,'-I',out,
                 '-c',unit,'-o',out/('generated-core-arm64-'+str(index)+'.o')],
                'arm64-generated-core-'+str(index))
        assert all(sha(ROOT/name) == digest for name, digest in report['sourceSHA256'].items())
        assert all(sha(frozen/name) == digest for name, digest in runtime.items())
        assert all(sha(compiler/name) == digest for name, digest in compiler_source.items())
        report.update(status=STATUS, completedUTC=datetime.now(timezone.utc).isoformat(),arm64CompilationOnly=True)
    except BaseException as error:
        report['failure'] = type(error).__name__+': '+str(error)
        raise
    finally:
        if decoder is not None:
            decoder.close()
        report['artifactSHA256'] = {str(path.relative_to(out)): sha(path)
            for path in sorted(out.rglob('*')) if path.is_file() and path.name != 'receipt.json'}
        (out/'receipt.json').write_text(json.dumps(report,indent=2)+'\n')
        with lane.open('a') as log:
            log.write('JSNOW SIGNED MEMORY DIV32 DONE '+report['status']+' lane released\n')
    print(json.dumps(dict(status=report['status'],checks=report['checks'],coreChecks=report['coreChecks'])))


if __name__ == '__main__':
    main()
