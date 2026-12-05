#!/usr/bin/env python3
"""Qualify bounded local post-stop READ diagnostics against the frozen real core.

The owned PE is reused byte-for-byte; its guest execution is cancelled before
the protocol checks. This command builds sequentially and must own the Mac
lane. Merely importing or reading this file performs no compilation.
"""
import argparse
from datetime import datetime,timezone
import hashlib
import json
from pathlib import Path
import subprocess

ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/'Reports/local/jsnow-gta-intake-20261109'
def read(path):return json.loads(Path(path).read_bytes())
def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    actual_path=BASE/'gta-initializer-startup-v1/receipt.json';actual=read(actual_path)
    frozen=Path(actual['actualCompiledSourceRoot'])
    runtime_names={name:digest for name,digest in actual['compiledRuntimeSourceSHA256'].items()
        if name=='jsnow/Windows/PreparedPE.c' or name.startswith('jsnow/Windows/')and name.endswith(('.h','.inc'))}
    assert 'jsnow/Windows/PreparedPE.c'in runtime_names and 'jsnow/Windows/PreparedPE.h'in runtime_names
    assert all(sha(frozen/name)==digest for name,digest in runtime_names.items())
    fixture_dir=BASE/'constructor-intake-qualified-v1';fixture_receipt=read(fixture_dir/'receipt.json')
    fixture_manifest=read(fixture_dir/'prepared/manifest.json')
    assert sha(fixture_dir/'prepared/manifest.json')==fixture_receipt['manifestSHA256']
    unit_names=list(fixture_manifest['translationUnits']) or ['PreparedProgram.c']
    for name in unit_names:assert sha(fixture_dir/'prepared'/name)==fixture_receipt['artifactSHA256']['prepared/'+name]
    fixture=BASE/'cpuid-v2/cpuid.exe'
    assert sha(fixture)==fixture_receipt['ownedFixtureSHA256']
    old=read(BASE/'cpuid-v2/receipt.json')
    assert sha(fixture)==old['artifactSHA256']['cpuid.exe']
    busy={'clang','clang++','ld','make','cmake','xcodebuild','swiftc','swift-frontend','owned-startup'}
    assert not any(Path(name.strip()).name in busy for name in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines())
    out=args.output.resolve();out.relative_to(BASE);out.mkdir(exist_ok=False)
    names=('Scripts/check_jsnow_post_stop_reads.py','Tests/PreparedPostStopReadProtocol.h',
           'Tests/PreparedPostStopReadProtocolChecks.c','Tests/PreparedTerminalImageObservation.h',
           'Tests/PreparedPostStopReadPump.h','Tests/PreparedPostStopReadPumpChecks.c')
    report=dict(status='INCOMPLETE',startedUTC=datetime.now(timezone.utc).isoformat(),
        sourceSHA256={name:sha(ROOT/name)for name in names},actualRuntimeReceiptSHA256=sha(actual_path),
        frozenRuntimeSourceRoot=str(frozen),frozenRuntimeSourceSHA256=runtime_names,
        ownedFixtureQualificationSHA256=sha(fixture_dir/'receipt.json'),ownedFixtureSHA256=sha(fixture),
        ownedPreparedManifestSHA256=sha(fixture_dir/'prepared/manifest.json'),commands=[],checks=[],
        runtimeChanged=False,guestCodeChanged=False,gameExecuted=False,phoneUsed=False,
        protocolIntegratedIntoOriginalHost=False,callerMustIrreversiblyStopBeforeDiagnostic=True,
        callerMustPollInputToEnforceDeadline=True,blockingInputPerformedByProtocol=False)
    lane=ROOT/'Reports/local/wine-pipeline.log'
    def run(command,label):
        command=list(map(str,command));report['commands'].append(command)
        with(out/(label+'.stdout')).open('w')as so,(out/(label+'.stderr')).open('w')as se:
            subprocess.run(command,cwd=ROOT,stdout=so,stderr=se,check=True,timeout=180)
        return(out/(label+'.stdout')).read_text()
    with lane.open('a')as stream:stream.write('\nJSNOW POST STOP READS sole sequential qualification lane '+out.name+'\n')
    try:
        for name in names:
            target=out/'sources'/name;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes((ROOT/name).read_bytes())
        for name in runtime_names:
            target=out/'sources'/name;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes((frozen/name).read_bytes())
        prepared=out/'prepared';prepared.mkdir()
        for name in unit_names:(prepared/name).write_bytes((fixture_dir/'prepared'/name).read_bytes())
        # Small owned preparation can have binary-image assets/headers in newer
        # layouts. Copy only its declared dependencies, never an original game.
        for name,digest in fixture_manifest.get('binaryAssets',{}).items():
            source=fixture_dir/'prepared'/name;assert sha(source)==digest;(prepared/name).write_bytes(source.read_bytes())
        for name,digest in fixture_manifest.get('auxiliaryHeaders',{}).items():
            source=fixture_dir/'prepared'/name;assert sha(source)==digest;(prepared/name).write_bytes(source.read_bytes())
        symbol_command=next(command for command in old['commands']if Path(command[0]).name=='llvm-nm')
        symbols={v[2]:int(v[0],16)for line in run(symbol_command,'symbols').splitlines()if len(v:=line.split())==3}
        units=[prepared/name for name in unit_names]
        common=['-std=c11','-Wall','-Wextra','-Werror','-I',out/'sources/jsnow/Windows','-I',out/'sources/Tests',
                '-DTEST_CODE='+hex(symbols['CpuInstruction']),'-DTEST_DATA='+hex(symbols['CpuSystemInfo'])]
        for optimization in ('O1','O3'):
            binary=out/optimization
            run(['xcrun','clang',*common,'-'+optimization,'-fsanitize=address,undefined','-fno-sanitize-recover=all',
                 *units,out/'sources/Tests/PreparedPostStopReadProtocolChecks.c','-pthread','-o',binary],optimization+'-build')
            result=json.loads(run([binary],optimization+'-run'))
            assert result['cases']>=100
            assert {k:v for k,v in result.items()if k!='cases'}==dict(
                wholeCPUResultSnapshotAndRemainingUnchanged=True,requestLimit=32,rangeLimit=4096,
                bothCopiesByteLimit=262144,deadlineNanoseconds=30000000000,realCheckedReaderUsed=True,
                guestWasPermanentlyCancelled=True,realPumpEndToEndCases=6,inputFlagsRestored=True,gameExecuted=False)
            pump=out/('pump-framing-'+optimization)
            run(['xcrun','clang','-std=c11','-Wall','-Wextra','-Werror','-'+optimization,
                 '-fsanitize=address,undefined','-fno-sanitize-recover=all','-I',out/'sources/Tests',
                 out/'sources/Tests/PreparedPostStopReadPumpChecks.c','-o',pump],optimization+'-pump-build')
            framing=run([pump],optimization+'-pump-run').strip()
            assert framing=='post-stop pump framing/I/O checks passed; mock protocol, no guest execution or image qualification'
            report['checks'].append(dict(optimization=optimization,**result,isolatedMockProtocolPumpFramingPassed=True))
        assert report['checks'][0]['cases']==report['checks'][1]['cases']
        sdk=run(['xcrun','--sdk','iphoneos','--show-sdk-path'],'sdk').strip()
        arm=out/'protocol-checks-arm64.o'
        run(['xcrun','clang',*common,'-O2','-target','arm64-apple-ios18.0','-isysroot',sdk,
             '-c',out/'sources/Tests/PreparedPostStopReadProtocolChecks.c','-o',arm],'arm64-compile')
        report['arm64CompileOnlySHA256']=sha(arm)
        assert all(sha(ROOT/name)==digest for name,digest in report['sourceSHA256'].items())
        assert all(sha(frozen/name)==digest for name,digest in runtime_names.items())
        report['status']='BOUNDED_READ_ONLY_POST_STOP_PROTOCOL_REAL_CORE_STATE_AND_LIMITS_QUALIFIED_NOT_GAMEPLAY'
    except BaseException as error:report['failure']=type(error).__name__+': '+str(error);raise
    finally:
        report['finishedUTC']=datetime.now(timezone.utc).isoformat()
        report['artifactSHA256']={str(path.relative_to(out)):sha(path)for path in out.rglob('*')if path.is_file()and path.name!='receipt.json'}
        (out/'receipt.json').write_text(json.dumps(report,indent=2)+'\n')
        with lane.open('a')as stream:stream.write('JSNOW POST STOP READS DONE '+report['status']+' lane released\n')
    print(json.dumps(dict(status=report['status'],checks=report['checks'])))


if __name__=='__main__':main()
