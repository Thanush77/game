#!/usr/bin/env python3
"""Qualify CPUID lowering and an explicit one-CPU Mac reference configuration.

The reference machine's features are measured, not a declaration that every
instruction in those families is implemented. Unimplemented instructions and
unconfigured CPU queries keep their normal explicit stops. No phone power claim.
"""
import argparse
from datetime import datetime, timezone
import difflib
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'Reports/local/jsnow-gta-intake-20261109'
sys.path.insert(0, str(ROOT / 'jsnow/Compiler'))
from PreparePE import prepare
from PrepareInstructions import special_instruction


def read(path): return json.loads(path.read_bytes())
def sha(path): return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    old_folder = BASE / 'gta-initializer-register-startup-v1'
    prior = read(old_folder / 'receipt.json')
    analysis_path = BASE / 'cpuid-boundary-investigation-v1.json'
    analysis = read(analysis_path)
    assert analysis['captureReceiptSHA256'] == sha(old_folder / 'receipt.json')
    assert analysis['actualAddress'] == '0x141809c9f' and analysis['leaf'] == 1 and analysis['subleaf'] == 0
    changed = {'jsnow/Compiler/PrepareInstructions.py', 'jsnow/Windows/PreparedPE.c',
               'jsnow/Windows/PreparedPE.h', 'jsnow/Windows/PreparedWin32.c'}
    before = BASE / 'cpuid-before-v1'
    frozen = read(before / 'manifest.json')
    assert set(frozen['filesSHA256']) == changed
    for name, digest in prior['sourceSHA256'].items():
        assert sha(old_folder / 'sources' / name) == digest, name
        assert sha(before / name if name in changed else ROOT / name) == digest, name
    for name, digest in analysis['sourceSHA256'].items():
        assert sha(before / name if name in changed else ROOT / name) == digest, name
    busy = {'clang','clang++','ld','make','cmake','xcodebuild','swiftc','swift-frontend','owned-startup'}
    assert not any(Path(n.strip()).name in busy for n in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines())
    output = args.output.resolve(); output.relative_to(ROOT / 'Reports/local'); output.mkdir(parents=True, exist_ok=False)
    names = set(prior['sourceSHA256']) | {'Scripts/check_jsnow_cpuid.py', 'Tests/CpuidIntelOracle.c',
        'Tests/PreparedCpuidChecks.c', 'Tests/Fixtures/JsnowCpuid.c', 'Tests/PreparedMemoryProtectionChecks.c'}
    report = dict(status='INCOMPLETE', startedUTC=datetime.now(timezone.utc).isoformat(),
        captureReceiptSHA256=sha(old_folder / 'receipt.json'), investigationSHA256=sha(analysis_path),
        sourceBeforeManifestSHA256=sha(before / 'manifest.json'), intentionalChangedSources=sorted(changed),
        sourceSHA256={name:sha(ROOT / name) for name in sorted(names)}, commands=[], checks=[],
        cpuModelScope='explicit one-CPU Mac reference environment, not a phone profile or completed ISA implementation',
        fullInstructionFamilyCoverageQualified=False, phoneProfileQualified=False,
        originalGamePatched=False, phoneUsed=False, gameExecuted=False, gameplayQualified=False,
        fps120Qualified=False, phone10PercentQualified=False, fiveHourHeatQualified=False)
    lane = ROOT / 'Reports/local/wine-pipeline.log'
    def run(command, label, timeout=300):
        command=list(map(str,command));report['commands'].append(command)
        with (output/(label+'.stdout')).open('w') as so, (output/(label+'.stderr')).open('w') as se:
            subprocess.run(command,cwd=ROOT,stdout=so,stderr=se,check=True,timeout=timeout)
        return (output/(label+'.stdout')).read_text()
    with lane.open('a') as stream: stream.write('\nJSNOW CPUID sole sequential build lane '+output.name+'\n')
    try:
        for name in names:
            target=output/'sources'/name;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes((ROOT/name).read_bytes())
        patch=''.join(''.join(difflib.unified_diff((before/n).read_text().splitlines(True),(ROOT/n).read_text().splitlines(True),
                      fromfile='before/'+n,tofile='current/'+n)) for n in sorted(changed))
        (output/'intentional.patch').write_text(patch)
        oracle=output/'intel-oracle'
        run(['xcrun','clang','-std=c11','-O2','-Wall','-Wextra','-Werror','-mno-red-zone',
             output/'sources/Tests/CpuidIntelOracle.c','-o',oracle],'intel-build')
        hardware=json.loads(run([oracle],'intel-run'));assert hardware['intelCases']==320
        report['intelOracle']=hardware
        host=hardware['captured'];assert len(host)==3 and all(len(row)==4 for row in host)
        profile=dict(version=1,leaf0=list(host[0]),leaf1=list(host[1]),leaf7=list(host[2]))
        # Virtualize only the declared query limit and existing one-CPU topology.
        # All returned instruction feature bits remain the measured reference's.
        profile['leaf0'][0]=7;profile['leaf1'][1]=(host[1][1]&0xffff)|0x10000
        profile['leaf1'][3]&=~(1<<28);profile['leaf7'][0]=0
        assert profile['leaf1'][2]==host[1][2] and profile['leaf7'][1:]==host[2][1:]
        report['referenceProfile']=profile
        report['referenceProfileAdjustments']=['max basic leaf7; unspecified leaves stop','one logical CPU, APIC ID0, HTT clear','leaf7 subleaf0 only']
        (output/'reference-profile.json').write_text(json.dumps(profile,indent=2)+'\n')
        initializer='{1,'+','.join('{'+','.join(map(str,profile[n]))+'}' for n in ('leaf0','leaf1','leaf7'))+'}'
        (output/'reference-profile.h').write_text('static const JNPreparedCPUProfile reference_profile='+initializer+';\n')
        decoder=ROOT/'Reports/local/jsnow-m6-20261105/gta-startup-v13-page-tail/decode-pe'
        report['decoderSHA256']=sha(decoder)
        prefixes=[0x66,0x67,0xf0,0xf2,0xf3,0x64,0x65,0x40,0x48,0x4f,0x2e]
        encodings=sorted({b'\x0f\xa2'}|{bytes([p])+b'\x0f\xa2' for p in prefixes}|
                         {bytes([p,q])+b'\x0f\xa2' for p in prefixes for q in prefixes})
        decoded=subprocess.run([decoder,'--stream'],input=''.join(v.hex()+'\n' for v in encodings),capture_output=True,text=True,check=True,timeout=60)
        (output/'decoder.stdout').write_text(decoded.stdout);(output/'decoder.stderr').write_text(decoded.stderr)
        for code,line in zip(encodings,decoded.stdout.splitlines(),strict=True):
            op=json.loads(line)['operations'][0];op['bytes']=code[:op['length']].hex()
            assert (special_instruction(op,0x140001000) is not None)==(code==b'\x0f\xa2'),code.hex()
        report['prefixFormsChecked']=len(encodings)
        cc=ROOT/'ThirdParty/downloads/llvm-mingw-20260421-ucrt-macos-universal/bin/x86_64-w64-mingw32-clang'
        fixture=output/'cpuid.exe'
        run([cc,'-O0','-Wall','-Wextra','-Werror','-nostdlib','-fno-builtin','-Wl,--entry,CpuMain',
             '-Wl,--subsystem,console','-Wl,--no-insert-timestamp',output/'sources/Tests/Fixtures/JsnowCpuid.c','-lkernel32','-o',fixture],'fixture')
        symbols={}
        for line in run([cc.parent/'llvm-nm','-n',fixture],'symbols').splitlines():
            parts=line.split()
            if len(parts)==3 and parts[2].startswith('Cpu'):symbols[parts[2]]=int(parts[0],16)
        manifest=prepare(fixture,decoder,output/'prepared',backend_imports=True,partial=True)
        assert not manifest['unsupportedInstructions'] and not manifest['runtimeCodeGeneration']
        report['preparedManifestSHA256']=sha(output/'prepared/manifest.json')
        units=[output/'prepared'/n for n in manifest['translationUnits']] or [output/'prepared/PreparedProgram.c']
        defines=['-D'+re.sub(r'(?<!^)(?=[A-Z])','_',n).upper()+'='+hex(v) for n,v in symbols.items()]
        flags=['-std=c11','-Wall','-Wextra','-Werror','-I',output/'sources/jsnow/Windows','-I',output]
        support=[output/'sources/jsnow/Windows/PreparedGDI.c',output/'sources/jsnow/Windows/PreparedText.m']
        frameworks=['-framework','CoreGraphics','-framework','CoreText','-framework','CoreFoundation','-pthread']
        for level in ('O1','O3'):
            binary=output/level
            run(['xcrun','clang',*flags,'-'+level,'-fsanitize=address,undefined','-fno-sanitize-recover=all',
                 *defines,*units,output/'sources/Tests/PreparedCpuidChecks.c',*support,*frameworks,'-o',binary],level+'-build')
            result=json.loads(run([binary],level+'-run'))
            assert result==dict(sdkCases=1,acceptedStateCases=324,rejectedStateCases=7,configurationCases=14,gameExecuted=False),result
            report['checks'].append(dict(optimization=level,**result))
        guard=output/'memory-guards'
        run(['xcrun','clang',*flags,'-O2','-fsanitize=address,undefined','-fno-sanitize-recover=all',
             output/'sources/Tests/PreparedMemoryProtectionChecks.c',output/'sources/jsnow/Windows/PreparedPE.c','-o',guard],'guard-build')
        report['rebuiltCoreGuards']=json.loads(run([guard],'guard-run'));assert report['rebuiltCoreGuards']['cases']==5
        sdk=run(['xcrun','--sdk','iphoneos','--show-sdk-path'],'sdk').strip();objects=[]
        for i,source in enumerate([output/'sources/jsnow/Windows/PreparedPE.c',output/'sources/jsnow/Windows/PreparedWin32.c',*units]):
            target=output/f'arm64-{i}.o'
            run(['xcrun','clang',*flags,'-O2','-target','arm64-apple-ios18.0','-isysroot',sdk,'-c',source,'-o',target],f'arm64-{i}')
            objects.append(target)
        archive=output/'libJsnowCpuid-arm64.a';run(['xcrun','libtool','-static','-o',archive,*objects],'archive')
        report['partialArm64ArchiveInfo']=run(['xcrun','lipo','-info',archive],'archive-info').strip()
        assert all(sha(ROOT/name)==digest for name,digest in report['sourceSHA256'].items())
        report['status']='BOUNDED_CPUID_AND_EXPLICIT_MAC_REFERENCE_PROFILE_QUALIFIED_NOT_COMPLETE_ISA_OR_GAMEPLAY'
    except BaseException as error:
        report['failure']=type(error).__name__+': '+str(error);raise
    finally:
        report['finishedUTC']=datetime.now(timezone.utc).isoformat()
        report['artifactSHA256']={str(p.relative_to(output)):sha(p) for p in output.rglob('*') if p.is_file() and p.name!='receipt.json'}
        (output/'receipt.json').write_text(json.dumps(report,indent=2)+'\n')
        with lane.open('a') as stream:stream.write('JSNOW CPUID DONE '+report['status']+' lane released\n')
    print(json.dumps({k:report[k] for k in ('status','checks','intelOracle','prefixFormsChecked')}))


if __name__=='__main__': main()
