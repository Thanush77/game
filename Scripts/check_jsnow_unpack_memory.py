#!/usr/bin/env python3
"""Independent Intel/effect/core proof for a bounded RIP-relative unpack form.

This only executes owned fixtures. No original title is prepared or admitted.
The memory subset requires aligned and fully readable m128. Unsupported
alignment stops before data access rather than fabricating a Windows exception.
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
from jsnow_post_stop_requests import _StreamDecoder, DECODER, MAX_INSTRUCTIONS
from jsnow_unpack_memory import emit, install
from jsnow_unpack_low import install as install_register

ROOT, BASE, read, sha = core.ROOT, core.BASE, core.read, core.sha
PC = 0x14196aa2f
FORM = '0f14154ab50800'
SITES = {PC: FORM, 0x14196aa57: '0f141522b50800', 0x14196aa82: '0f1415f7b40800',
         0x14196aab0: '0f141dc9b40800'}
STATUS = 'EXACT_RIP_UNPACK_MEMORY_EFFECT_MATCHES_INTEL_AND_OWNED_CORE_NOT_GAMEPLAY'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    out = parser.parse_args().output.resolve()
    assert platform.machine() == 'x86_64', 'Intel qualification must execute on x86_64 hardware'
    vendor = subprocess.check_output(['sysctl','-n','machdep.cpu.vendor'],text=True).strip()
    translated = subprocess.run(['sysctl','-in','sysctl.proc_translated'],text=True,
                                stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=False)
    assert vendor == 'GenuineIntel' and translated.stdout.strip() != '1', 'Translated execution is not an Intel hardware oracle'
    out.relative_to(BASE)
    assert not out.exists()
    lane = ROOT / 'Reports/local/wine-pipeline.log'
    assert lane.read_text().splitlines()[-1].endswith('lane released')
    busy = {'clang', 'clang++', 'ld', 'make', 'cmake', 'xcodebuild', 'swiftc', 'swift-frontend', 'owned-startup'}
    assert not any(Path(v.strip()).name in busy for v in
                   subprocess.check_output(['ps', '-Ao', 'comm='], text=True).splitlines())
    names = ('Scripts/check_jsnow_unpack_memory.py', 'Scripts/jsnow_unpack_memory.py',
             'Scripts/jsnow_unpack_low_memory.py',
             'Scripts/jsnow_unpack_low.py', 'Scripts/jsnow_post_stop_requests.py',
             'Scripts/check_jsnow_constructor_batch_model.py', 'Tests/PreparedUnpackMemoryChecks.c',
             'Tests/PreparedUnpackMemorySessionChecks.c', 'Tests/Fixtures/JsnowUnpackMemory.S')
    frozen = BASE / 'registry-runtime-v2'
    runtime = read(frozen / 'runtime-manifest.json')
    assert all(sha(frozen / n) == h for n, h in runtime['runtimeSHA256'].items())
    out.mkdir()
    receipt = dict(status='INCOMPLETE', startedUTC=datetime.now(timezone.utc).isoformat(),
        sourceSHA256={n: sha(ROOT / n) for n in names}, runtimeSHA256=runtime['runtimeSHA256'],
        runtimeManifestSHA256=sha(frozen / 'runtime-manifest.json'), decoderSHA256=sha(DECODER),
        referenceAddress=hex(PC), referenceForm=FORM, commands=[], checks=[], coreChecks=[], registerChecks=[], registerCoreChecks=[],
        referenceSites={hex(at):form for at,form in SITES.items()},
        hostOracleArchitecture=platform.machine(), hostOracleVendor=vendor,
        hostOracleProcessTranslated=False,
        originalGameExecuted=False, actualGameSiteAdmitted=False, originalOperandObserved=False,
        runtimeChanged=False, phoneUsed=False, gameplayQualified=False,
        memorySubset='16-byte aligned and all 16 bytes readable; only low 8 bytes interleaved',
        alignmentExceptionEmulation=False, refs=[dict(
            url='https://cdrdv2-public.intel.com/782151/253667-sdm-vol-2b.pdf',
            section='UNPCKLPS', printedPages='4-738 through 4-742')])
    decoder = None

    def run(command, label, timeout=180):
        command = list(map(str, command));receipt['commands'].append(command)
        with (out / (label + '.stdout')).open('w') as so, (out / (label + '.stderr')).open('w') as se:
            subprocess.run(command, cwd=ROOT, stdout=so, stderr=se, check=True, timeout=timeout)
        return (out / (label + '.stdout')).read_text()

    with lane.open('a') as log:
        log.write('\nJSNOW RIP UNPACK MEMORY sole qualification lane ' + out.name + '\n')
    try:
        for name in names:
            target = out / 'sources' / name;target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes((ROOT / name).read_bytes())
        compiler = BASE / 'constructor-complete-profile-design-v1/compiler-tree/jsnow/Compiler'
        sys.path.insert(0, str(compiler))
        import PrepareInstructions as pi
        assert Path(pi.__file__).resolve() == compiler / 'PrepareInstructions.py'
        receipt['compilerSourceSHA256'] = {n: sha(compiler / n) for n in
            ('PrepareInstructions.py', 'PrepareFloatingInstructions.py', 'PreparePE.py', 'CompileBlocks.py')}
        install_register(pi)
        previous = pi.vector_instruction
        decoder = _StreamDecoder()

        def decode(value):
            nonlocal decoder
            # These independent owned encoding cases use fresh bounded streams;
            # retain the production decoder's per-stream query/time limits.
            if decoder.count >= MAX_INSTRUCTIONS:
                decoder.close()
                decoder = _StreamDecoder()
            raw = bytes.fromhex(value)
            op = decoder.one(raw + bytes(max(0, 15-len(raw))))
            return dict(op, bytes=raw.hex()) if op['length'] == len(raw) else None

        op = decode(FORM);assert op and emit(op, PC) and previous(op, PC) is None
        assert PC + op['length'] + op['displacement'] == 0x1419f5f80
        receipt['decoderFieldBinding'] = op
        receipt['referenceBodiesIdenticalWithinDestination'] = True
        receipt['supportedDestinationRegisters'] = [2,3]
        canonical = {}
        for at, form in SITES.items():
            site_op = decode(form);assert site_op and emit(site_op,at)
            reg = site_op['reg']
            body = emit(site_op,at)
            if reg in canonical: assert body == canonical[reg]
            else: canonical[reg] = body
        scoped = SimpleNamespace(vector_instruction=previous)
        install(scoped, SITES)
        for at, form in SITES.items():
            site_op = decode(form)
            assert scoped.vector_instruction(site_op,at) == emit(site_op,at)
        for outside in (PC-1, PC+1, PC+7, 0x140001000):
            assert scoped.vector_instruction(op, outside) is None
        receipt['otherFormsRejected'] = 0
        variants = {prefix + FORM for prefix in ('66', '67', 'f0', 'f2', 'f3', '2e', '64', '65', '40', '44', '48')}
        variants |= {'0f14' + format(m, '02x') + '4ab50800' for m in range(256) if m not in (0x15,0x1d)}
        variants |= {'0f14' + format(m, '02x') for m in range(0xc0, 0x100)}
        for value in sorted(variants):
            try: bad = decode(value)
            except ValueError: bad = None
            assert bad is None or emit(bad, PC) is None
            if bad is not None: assert scoped.vector_instruction(bad, PC) == previous(bad, PC)
            receipt['otherFormsRejected'] += 1
        for reg in range(8):
            for source in range(8):
                register = decode('0f14' + format(0xc0 + reg*8 + source, '02x'))
                assert previous(register, PC) and scoped.vector_instruction(register, PC) == previous(register, PC)
        forged = dict(op, displacement=op['displacement']+1)
        assert emit(forged, PC) is None
        root_output = out
        for destination in (2,3):
            out = root_output/('xmm'+str(destination));out.mkdir()
            decoder.close();decoder = _StreamDecoder()
            register_pc = PC if destination==2 else 0x14196aab0
            register_op = decode(SITES[register_pc])
            for source_name in ('Tests/PreparedUnpackMemoryChecks.c',
                                'Tests/PreparedUnpackMemorySessionChecks.c',
                                'Tests/Fixtures/JsnowUnpackMemory.S'):
                staged = out/'sources'/source_name;staged.parent.mkdir(parents=True,exist_ok=True)
                content = (ROOT/source_name).read_text()
                if destination==3:
                    content = content.replace('xmm[2]','xmm[3]').replace('xmm2','xmm3')
                    if source_name=='Tests/PreparedUnpackMemoryChecks.c':
                        assert content.count('0x0f,0x14,0x12')==1
                        content = content.replace('0x0f,0x14,0x12','0x0f,0x14,0x1a')
                staged.write_text(content)
            forms = 'static int unpack_aligned(JNPreparedCPU *cpu){\n' + '\n'.join(emit(register_op, register_pc)) + '\nreturn 1;}\n'
            forms += 'static int unpack_unaligned(JNPreparedCPU *cpu){\n' + '\n'.join(emit(register_op, register_pc+1)) + '\nreturn 1;}\n'
            (out / 'UnpackMemoryForms.inc').write_text(forms)
            receipt.setdefault('referenceBodySHA256ByRegister',{})[str(destination)] = sha(out / 'UnpackMemoryForms.inc')
            for level in ('O1', 'O3'):
                binary = out / ('forms-' + level)
                run(['xcrun', 'clang', '-std=c11', '-'+level, '-g', '-Wall', '-Wextra', '-Werror',
                     '-fsanitize=address,undefined', '-fno-sanitize-recover=all', '-mno-red-zone',
                     '-I', frozen / 'jsnow/Windows', '-I', out,
                     out / 'sources/Tests/PreparedUnpackMemoryChecks.c', '-o', binary], level+'-build')
                result = json.loads(run([binary], level+'-run'))
                assert result == dict(intelCases=16384, sourceAliasCases=4096, rejections=32768,
                                     fullCPUCompared=True, m128ReadableSubset=True,
                                     intelHardwareOracle=True, gameplay=False)
                receipt['registerChecks'].append(dict(optimization=level, destinationRegister=destination, **result))
            sdk = run(['xcrun', '--sdk', 'iphoneos', '--show-sdk-path'], 'sdk').strip()
            run(['xcrun', 'clang', '-std=c11', '-O2', '-Wall', '-Wextra', '-Werror',
                 '-target', 'arm64-apple-ios18.0', '-isysroot', sdk,
                 '-I', frozen / 'jsnow/Windows', '-I', out, '-c',
                 out / 'sources/Tests/PreparedUnpackMemoryChecks.c', '-o', out/'forms-arm64.o'], 'arm64')
            cc = ROOT / 'ThirdParty/downloads/llvm-mingw-20260421-ucrt-macos-universal/bin/x86_64-w64-mingw32-clang'
            owned = out / 'unpack-memory-owned.exe'
            run([cc, '-nostdlib', '-Wl,--entry,UnpackMemoryMain', '-Wl,--subsystem,console', '-Wl,--no-insert-timestamp',
                 out/'sources/Tests/Fixtures/JsnowUnpackMemory.S', '-lkernel32', '-o', owned], 'owned-build')
            import PreparePE
            pe = PreparePE.PE(owned.read_bytes());data = pe.read(pe.entry, 8, 5)
            assert data[:3] == bytes((0x0f,0x14,0x05+8*destination)) and data[-1] == 0xc3
            decoder.close();decoder = _StreamDecoder()
            owned_pc = pe.base+pe.entry;owned_op = decode(data[:7].hex())
            assert owned_op and emit(owned_op, owned_pc)
            target = owned_pc+7+owned_op['displacement'];assert target&15 == 0
            (out/'UnpackMemoryAddress.inc').write_text('#define UNPACK_MEMORY_DATA_ADDR UINT64_C(0x'+format(target,'x')+')\n')
            install(pi, {owned_pc})
            # Exercise the same guarded modular form as production, including its
            # dispatcher, instead of the older monolithic helper template.
            partition,translation = PreparePE.partition_dispatch,PreparePE.translation_units
            PreparePE.partition_dispatch = lambda body,ops,base:partition(body,ops,base,chunk_size=1)
            PreparePE.translation_units = lambda dec,body,meta,ops,groups:translation(dec,body,meta,ops,groups,chunk_size=1)
            try:
                manifest = PreparePE.prepare(owned, DECODER, out/'prepared', partial=True,
                    execution_windows=[dict(rva=pe.entry, hex=data.hex(), provenanceSHA256=sha(owned))])
            finally:
                PreparePE.partition_dispatch,PreparePE.translation_units = partition,translation
            assert all(v.get('control') != 'unsupported' for v in manifest['operations'].values())
            core_sources = out/'core-sources';headers = core_sources/'jsnow/Windows';headers.mkdir(parents=True)
            for name, digest in runtime['runtimeSHA256'].items():
                if name.startswith('jsnow/Windows/'):
                    assert sha(frozen/name) == digest
                    destination_path = core_sources/name;destination_path.parent.mkdir(parents=True, exist_ok=True)
                    destination_path.write_bytes((frozen/name).read_bytes())
            test = core_sources/'Tests/PreparedUnpackMemorySessionChecks.c';test.parent.mkdir(parents=True)
            test.write_bytes((out/'sources/Tests/PreparedUnpackMemorySessionChecks.c').read_bytes())
            units = [out/'prepared'/n for n in manifest['translationUnits']]
            assert units
            for level in ('O1','O3'):
                binary = out/('core-'+level)
                run(['xcrun','clang','-std=c11','-'+level,'-g','-Wall','-Wextra','-Werror',
                     '-fsanitize=address,undefined','-fno-sanitize-recover=all','-I',headers,'-I',out,
                     *units,test,'-pthread','-o',binary],level+'-core-build')
                result = json.loads(run([binary],level+'-core-run'))
                assert result == dict(realCoreCases=12,memoryPermissionsAndInstructionGuards=True,
                                     nondefaultFPControlsPreserved=True,gameplay=False)
                receipt['registerCoreChecks'].append(dict(optimization=level,destinationRegister=destination,**result))
            for index,unit in enumerate(units):
                run(['xcrun','clang','-std=c11','-O2','-Wall','-Wextra','-Werror',
                     '-target','arm64-apple-ios18.0','-isysroot',sdk,'-I',headers,'-c',unit,
                     '-o',out/('generated-arm64-'+str(index)+'.o')], 'arm64-generated-'+str(index))
        out = root_output
        for level in ('O1','O3'):
            effect = [r for r in receipt['registerChecks'] if r['optimization']==level]
            actual = [r for r in receipt['registerCoreChecks'] if r['optimization']==level]
            assert [r['destinationRegister']for r in effect]==[2,3]
            assert [r['destinationRegister']for r in actual]==[2,3]
            receipt['checks'].append(dict(optimization=level, destinationRegisters=[2,3],
                intelCases=sum(r['intelCases']for r in effect),
                sourceAliasCases=sum(r['sourceAliasCases']for r in effect),
                rejections=sum(r['rejections']for r in effect), intelHardwareOracle=True,
                fullCPUCompared=True,m128ReadableSubset=True,gameplay=False))
            receipt['coreChecks'].append(dict(optimization=level,destinationRegisters=[2,3],
                realCoreCases=sum(r['realCoreCases']for r in actual),
                memoryPermissionsAndInstructionGuards=True,nondefaultFPControlsPreserved=True,gameplay=False))
        decoder.close();decoder = None
        assert all(sha(ROOT/n) == h for n,h in receipt['sourceSHA256'].items())
        assert all(sha(frozen/n) == h for n,h in runtime['runtimeSHA256'].items())
        receipt['artifactSHA256'] = {str(p.relative_to(out)):sha(p)
            for p in sorted(out.rglob('*')) if p.is_file() and p.name != 'receipt.json'}
        receipt.update(status=STATUS,completedUTC=datetime.now(timezone.utc).isoformat(),
                       arm64CompilationOnly=True,registerFormsUnchanged=64)
    except BaseException as error:
        receipt['failure'] = type(error).__name__+': '+str(error)
        raise
    finally:
        if decoder is not None: decoder.close()
        out = locals().get('root_output',out)
        (out/'receipt.json').write_text(json.dumps(receipt,indent=2)+'\n')
        with lane.open('a') as log:log.write('JSNOW RIP UNPACK MEMORY DONE '+receipt['status']+' lane released\n')
    print(json.dumps(dict(status=receipt['status'],checks=receipt['checks'],coreChecks=receipt['coreChecks'])))


if __name__ == '__main__':
    main()
