#!/usr/bin/env python3
"""Compare the needed packed conversion with exact Intel instruction execution."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace
import check_jsnow_constructor_batch_model as core
from jsnow_packed_int_float import emit, install

ROOT, BASE, read, sha = core.ROOT, core.BASE, core.read, core.sha
DECODER = ROOT/'Reports/local/jsnow-m6-20261105/gta-startup-v13-page-tail/decode-pe'
COMPILER = BASE/'constructor-complete-profile-design-v1/compiler-tree/jsnow/Compiler'


def main():
    p = argparse.ArgumentParser(description=__doc__);p.add_argument('--output', type=Path, required=True)
    out = p.parse_args().output.resolve();out.relative_to(BASE)
    busy = {'clang', 'clang++', 'ld', 'make', 'cmake', 'xcodebuild', 'swiftc', 'swift-frontend', 'owned-startup'}
    assert not any(Path(n.strip()).name in busy for n in subprocess.check_output(['ps', '-Ao', 'comm='], text=True).splitlines())
    out.mkdir(exist_ok=False)
    names = ('Scripts/check_jsnow_packed_int_float.py', 'Scripts/jsnow_packed_int_float.py',
             'Tests/PreparedPackedIntFloatChecks.c', 'Tests/PreparedPackedIntFloatSessionChecks.c',
             'Tests/Fixtures/JsnowPackedIntFloat.S', 'jsnow/Windows/PreparedPE.h')
    r = dict(status='INCOMPLETE', startedUTC=datetime.now(timezone.utc).isoformat(),
             sourceSHA256={n: sha(ROOT/n) for n in names}, decoderSHA256=sha(DECODER),
             supportedBytes='0f5bc0', referenceInstructionAddress='0x140da65bf',
             referenceInstructionNotYetExecutedInGTA=True, commands=[], checks=[], rejectedEncodings=[],
             guestMxcsrContract='nearest-even, all exceptions masked, no DAZ/FTZ; existing six sticky flags preserved',
             hostFloatConversionUsed=False, runtimeChanged=False, phoneUsed=False, gameFrameProduced=False,
             scalarTestInputsOwnedNotActualGTAValues=True,
             referenceURLs=['https://www.intel.com/content/www/us/en/developer/articles/technical/intel-sdm.html',
                 'https://cdrdv2-public.intel.com/843827/253665-sdm-vol-1-dec-24.pdf'])
    lane = ROOT/'Reports/local/wine-pipeline.log'
    def run(command, label):
        command = list(map(str, command));r['commands'].append(command)
        with (out/(label+'.stdout')).open('w') as so, (out/(label+'.stderr')).open('w') as se:
            subprocess.run(command, cwd=ROOT, stdout=so, stderr=se, check=True, timeout=180)
        return (out/(label+'.stdout')).read_text()
    decoder = subprocess.Popen([DECODER, '--stream'], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
    def decode(data):
        assert 0 < len(data) <= 15
        decoder.stdin.write(data.hex()+'00'*(15-len(data))+'\n');decoder.stdin.flush()
        value = json.loads(decoder.stdout.readline())
        if not value.get('operations'): return None
        op = value['operations'][0]
        return dict(op, bytes=data.hex()) if op['length'] == len(data) else None
    with lane.open('a') as log: log.write('\nJSNOW PACKED INT FLOAT sole qualification lane '+out.name+'\n')
    try:
        sys.path.insert(0, str(COMPILER));import PrepareInstructions
        prior = install(PrepareInstructions)
        op = decode(bytes.fromhex('0f5bc0'));assert op and prior(op,0x140da65bf) is None
        lines = PrepareInstructions.special_instruction(op,0x140da65bf);assert lines == emit(op,0x140da65bf)
        scoped = SimpleNamespace(floating_instruction=prior);install(scoped, frozenset({0x140da65bf}))
        assert scoped.floating_instruction(op,0x140da65bf) == lines
        assert scoped.floating_instruction(op,0x140da65c2) is None
        for data in [bytes((15,91,192+reg*8+src)) for reg in range(8) for src in range(8) if reg or src] + [
            bytes.fromhex(h) for h in ('0f5b00','0f5b0500000000','660f5bc0','f20f5bc0','f30f5bc0',
                'f00f5bc0','670f5bc0','2e0f5bc0','640f5bc0','650f5bc0','410f5bc0','440f5bc0','480f5bc0')]:
            other = decode(data);assert other is None or emit(other,0x140da65bf) is None
            if other is not None:
                assert PrepareInstructions.floating_instruction(other,0x140da65bf) == prior(other,0x140da65bf)
            r['rejectedEncodings'].append(data.hex())
        for data in ('f30f59c1','f30f2ac0','f20f2ac0','0f58c1','0f2ec1'):
            other = decode(bytes.fromhex(data));assert other and prior(other,0x140da65bf)
            assert PrepareInstructions.floating_instruction(other,0x140da65bf) == prior(other,0x140da65bf)
        (out/'PackedIntFloatForm.inc').write_text('static int packed_int_float(JNPreparedCPU *cpu){\n'+'\n'.join(lines)+'\nreturn 1;}\n')
        for level in ('O1','O3'):
            binary = out/('packed-'+level)
            run(['xcrun','clang','-std=c11','-'+level,'-g','-mno-red-zone','-Wall','-Wextra','-Werror',
                '-fsanitize=address,undefined','-fno-sanitize-recover=all',
                '-I',ROOT/'jsnow/Windows','-I',out,ROOT/'Tests/PreparedPackedIntFloatChecks.c','-o',binary],level+'-build')
            result = json.loads(run([binary],level+'-run'))
            assert result == dict(stateCases=32768, controlRejections=8, allFourLanes=True,
                allStickyFlagCombinations=64, hostMxcsrUnchanged=True, intelHardwareOracle=True, gameplay=False)
            r['checks'].append(dict(optimization=level,**result))
        sdk = run(['xcrun','--sdk','iphoneos','--show-sdk-path'],'sdk').strip()
        run(['xcrun','clang','-std=c11','-O2','-Wall','-Wextra','-Werror','-target','arm64-apple-ios18.0','-isysroot',sdk,
            '-I',ROOT/'jsnow/Windows','-I',out,'-c',ROOT/'Tests/PreparedPackedIntFloatChecks.c','-o',out/'packed-arm64.o'],'arm64')
        # An owned Windows PE establishes the real compiler/guard/core path.
        # It is separate from original-game qualification and uses no GTA data.
        cc = ROOT/'ThirdParty/downloads/llvm-mingw-20260421-ucrt-macos-universal/bin/x86_64-w64-mingw32-clang'
        owned = out/'packed-owned.exe'
        run([cc,'-nostdlib','-Wl,--entry,PackedMain','-Wl,--subsystem,console','-Wl,--no-insert-timestamp',
             ROOT/'Tests/Fixtures/JsnowPackedIntFloat.S','-lkernel32','-o',owned],'owned-pe-build')
        import PreparePE
        from PreparePE import prepare, PE
        prepared = out/'prepared'
        image = PE(owned.read_bytes());owned_bytes = image.read(image.entry,4,5)
        assert owned_bytes.hex() == '0f5bc0c3'
        windows = [dict(rva=image.entry, hex=owned_bytes.hex(), provenanceSHA256=sha(owned))]
        # Exercise the same existing split-unit generator used for GTA. Keep
        # the one-instruction groups consistent in both compiler callbacks.
        partition,translation = PreparePE.partition_dispatch,PreparePE.translation_units
        PreparePE.partition_dispatch = lambda body,ops,base: partition(body,ops,base,chunk_size=1)
        PreparePE.translation_units = lambda declarations,body,metadata,ops,groups: translation(declarations,body,metadata,ops,groups,chunk_size=1)
        try: manifest = prepare(owned,DECODER,prepared,partial=True,execution_windows=windows)
        finally:
            PreparePE.partition_dispatch,PreparePE.translation_units = partition,translation
        r['ownedFixturePartitionSize'] = 1
        selected = next(v for v in manifest['operations'].values() if v['bytes']=='0f5bc0')
        assert selected['guardExpectedBytes']=='0f5bc0' and selected.get('control')!='unsupported'
        r['ownedManifestSHA256'] = sha(prepared/'manifest.json')
        frozen = BASE/'gta-object-reset-startup-v1/sources/jsnow/Windows'
        target = out/'core-sources/jsnow/Windows';target.mkdir(parents=True)
        for original in frozen.glob('Prepared*'):
            if original.is_file():(target/original.name).write_bytes(original.read_bytes())
        r['frozenCoreSHA256'] = sha(target/'PreparedPE.c')
        test = out/'core-sources/Tests/PreparedPackedIntFloatSessionChecks.c';test.parent.mkdir(parents=True)
        test.write_bytes((ROOT/'Tests/PreparedPackedIntFloatSessionChecks.c').read_bytes())
        units = [prepared/n for n in manifest['translationUnits']] or [prepared/'PreparedProgram.c']
        for index,unit in enumerate(units):
            run(['xcrun','clang','-std=c11','-O2','-Wall','-Wextra','-Werror','-target','arm64-apple-ios18.0','-isysroot',sdk,
                 '-I',target,'-c',unit,'-o',out/('packed-generated-arm64-'+str(index)+'.o')],'arm64-generated-'+str(index))
        r['coreChecks'] = []
        for level in ('O1','O3'):
            binary = out/('core-'+level)
            run(['xcrun','clang','-std=c11','-'+level,'-g','-Wall','-Wextra','-Werror',
                 '-fsanitize=address,undefined','-fno-sanitize-recover=all','-I',target,
                 *units,test,'-pthread','-o',binary],level+'-core-build')
            result = json.loads(run([binary],level+'-core-run'))
            assert result == dict(realCoreCases=5,generatedConversionOneBudgetUnit=True,staleCodeRejected=True,
                nonExecutableRejected=True,unsupportedControlRejected=True,emptyQuotaRejected=True,gameplay=False)
            r['coreChecks'].append(dict(optimization=level,**result))
        r.update(status='EXACT_PACKED_INTEGER_FLOAT_CONVERSION_MATCHES_INTEL_WITH_EXPLICIT_CONTROL_REJECTIONS_NOT_GAMEPLAY',
                 arm64CompilationOnly=True, hostMxcsrNeverModifiedByEmitter=True,
                 unmaskedExceptionDeliveryNotImplemented=True, outsideAdmittedAddressUnchanged=True,
                 otherInstructionsAndEncodingsUnchanged=True)
    except BaseException as error:
        r['failure'] = type(error).__name__+': '+str(error);raise
    finally:
        decoder.stdin.close();decoder.wait(timeout=10)
        for n in names:
            dest = out/'sources'/n;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes((ROOT/n).read_bytes())
        r['artifactSHA256'] = {str(p.relative_to(out)):sha(p) for p in out.rglob('*') if p.is_file() and p.name != 'receipt.json'}
        r['finishedUTC'] = datetime.now(timezone.utc).isoformat();(out/'receipt.json').write_text(json.dumps(r,indent=2)+'\n')
        with lane.open('a') as log:log.write('JSNOW PACKED INT FLOAT DONE '+r['status']+' lane released\n')
    print(json.dumps(dict(status=r['status'],checks=r['checks'],rejectedEncodings=len(r['rejectedEncodings']))))


if __name__ == '__main__':main()
