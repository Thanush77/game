#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Intel oracle, owned PE dispatch and ARM64 compilation for GTA's next arithmetic."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/'Reports/local/jsnow-gta-intake-20261109'
sys.path.insert(0,str(ROOT/'jsnow/Compiler'))
from PrepareInstructions import special_instruction
from PreparePE import prepare

def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def read(path):return json.loads(Path(path).read_bytes())

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ['capture','decoder','output']:
        parser.add_argument('--'+name,type=Path,required=True)
    parser.add_argument('--reuse-oracle',type=Path)
    args=parser.parse_args()
    frozen=BASE/'consumer-arithmetic-before-v1'
    before=read(frozen/'manifest.json')
    assert before['priorReceiptSHA256']==sha(args.capture)
    changed='jsnow/Compiler/PrepareInstructions.py'
    assert sha(frozen/changed)==before['filesSHA256'][changed]
    assert sha(ROOT/changed)!=before['filesSHA256'][changed]
    capture=read(args.capture)
    assert capture['result']['resumeAddress']=='0x1412e5118'
    busy={'clang','clang++','make','cmake','xcodebuild','swiftc','swift-frontend','ld','owned-startup'}
    assert not any(Path(s.strip()).name in busy for s in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines())
    out=args.output.resolve();out.relative_to(ROOT/'Reports/local');out.mkdir(parents=True,exist_ok=False)
    names=set(before['filesSHA256'])|{
        'Tests/PreparedConsumerArithmeticChecks.py','Tests/ConsumerArithmeticIntelOracle.c',
        'Tests/Fixtures/JsnowConsumerArithmetic.c','Tests/PreparedPEChecks.c'}
    names|={str(p.relative_to(ROOT)) for p in (ROOT/'jsnow/Compiler').glob('*.py')}
    names|={str(p.relative_to(ROOT)) for p in (ROOT/'jsnow/Windows').glob('*.h')}
    names|={str(p.relative_to(ROOT)) for p in (ROOT/'jsnow/Windows').glob('*.inc')}
    names|={'jsnow/Windows/PreparedPE.c','jsnow/Windows/PreparedProgram.inc'}
    names={n for n in names if (ROOT/n).is_file()}
    proof=dict(status='INCOMPLETE',startedUTC=datetime.now(timezone.utc).isoformat(),
        sourceBeforeManifestSHA256=sha(frozen/'manifest.json'),priorCaptureSHA256=sha(args.capture),
        intentionalChangedSources=[changed],sourceSHA256={n:sha(ROOT/n) for n in sorted(names)},
        decoderSHA256=sha(args.decoder),commands=[],gameExecuted=False,phoneUsed=False,
        gameplayQualified=False,fps120Qualified=False,phone10PercentQualified=False,
        fiveHourHeatQualified=False,guestDivideExceptionDeliveryImplemented=False,
        references=['https://www.intel.com/content/www/us/en/developer/articles/technical/intel-sdm.html'])
    lane=ROOT/'Reports/local/wine-pipeline.log'
    with lane.open('a') as f:f.write('\nJSNOW CONSUMER ARITHMETIC sole sequential Intel/PE/iOS checks '+out.name+'\n')
    def run(cmd,label,timeout=120):
        command=list(map(str,cmd));proof['commands'].append(command)
        result=subprocess.run(command,cwd=ROOT,capture_output=True,text=True,timeout=timeout)
        (out/(label+'.log')).write_text(result.stdout+result.stderr)
        result.check_returncode();return result.stdout
    def decode(raw):
        result=subprocess.run([str(args.decoder),raw.hex()],capture_output=True,text=True,timeout=5)
        if result.returncode:return None
        operation=json.loads(result.stdout)['operations'][0]
        operation['bytes']=raw[:operation['length']].hex();return operation
    try:
        for name in names:
            destination=out/'sources'/name;destination.parent.mkdir(parents=True,exist_ok=True)
            subprocess.run(['cp','-c',ROOT/name,destination],check=True)
        if args.reuse_oracle:
            prior=read(args.reuse_oracle/'receipt.json')
            assert prior['decoderSHA256']==sha(args.decoder)
            assert prior['priorCaptureSHA256']==sha(args.capture)
            for name,digest in prior['sourceSHA256'].items():
                if name!='Tests/PreparedConsumerArithmeticChecks.py':assert sha(ROOT/name)==digest,name
            for name,digest in prior['artifactSHA256'].items():assert sha(args.reuse_oracle/name)==digest,name
            assert len(prior['hardware'])==2 and prior['unsupportedEncodingsRejected']==3006
            (out/'consumer-forms.h').write_bytes((args.reuse_oracle/'consumer-forms.h').read_bytes())
            proof['reusedOracleReceiptSHA256']=sha(args.reuse_oracle/'receipt.json')
            proof['priorCheckerFailureRetained']=prior.get('failure')
            proof['unsupportedPrefixEvidenceReusedWithExactCompilerDecoder']=True
            rejected=prior['unsupportedEncodingsRejected']
            proof['hardware']=[]
            flags=['-std=c11','-Wall','-Wextra','-Werror','-fsanitize=address,undefined','-fno-sanitize-recover=all',
                   '-I',out/'sources/jsnow/Windows','-I',out]
            for previous in prior['hardware']:
                level=previous['optimization'];binary=args.reuse_oracle/('oracle-'+level)
                observed=json.loads(run([binary],level+'-Intel-recheck'))
                assert dict(optimization=level,**observed)==previous
                proof['hardware'].append(dict(optimization=level,**observed))
        else:
            forms=['typedef int (*ArithmeticForm)(JNPreparedCPU *);'];rejected=0
            prefixes=[b'\x66',b'\x67',b'\xf0',b'\xf2',b'\xf3',b'\x2e',b'\x36',b'\x3e',b'\x26',b'\x64',b'\x65']
            for destination in range(16):
                for source in range(16):
                    raw=bytes([0x48|((destination>>3)<<2)|(source>>3),0x0f,0xbd,0xc0|((destination&7)<<3)|(source&7)])
                    operation=decode(raw);body=special_instruction(operation,0x1000)
                    assert body and operation['reg']==destination and operation['rm']==source
                    forms.append('static int bsr_'+str(destination)+'_'+str(source)+'(JNPreparedCPU *cpu){\n'+'\n'.join(body)+'\nreturn 1;}')
                    for prefix in prefixes:
                        operation=decode(prefix+raw)
                        assert operation is None or special_instruction(operation,0x1000) is None
                        rejected+=1
            for source in range(16):
                raw=(b'\x41' if source>=8 else b'')+bytes([0xf7,0xf8|(source&7)])
                operation=decode(raw);body=special_instruction(operation,0x1000)
                assert body and operation['rm']==source
                forms.append('static int idiv_'+str(source)+'(JNPreparedCPU *cpu){\n'+'\n'.join(body)+'\nreturn 1;}')
                for prefix in prefixes:
                    operation=decode(prefix+raw)
                    assert operation is None or special_instruction(operation,0x1000) is None
                    rejected+=1
            for encoded in ['0fbdc1','660fbdc1','480fbd01','480fbd0424','480fbd0500000000',
                            'f7f9','66f7f9','48f7f9','f739','f73c24','f73d00000000','40f7f9','42f7f9','44f7f9','46f7f9']:
                # f7f9 is supported IDIV ECX; the other requested widths/memory or
                # redundant REX encodings must remain explicit stops.
                if encoded=='f7f9':continue
                operation=decode(bytes.fromhex(encoded))
                assert operation is None or special_instruction(operation,0x1000) is None,encoded
                rejected+=1
            forms.append('static const ArithmeticForm bsr_forms[16][16]={'+','.join(
                '{'+','.join('bsr_'+str(d)+'_'+str(s) for s in range(16))+'}' for d in range(16))+'};')
            forms.append('static const ArithmeticForm idiv_forms[16]={'+','.join('idiv_'+str(s) for s in range(16))+'};')
            (out/'consumer-forms.h').write_text('\n'.join(forms)+'\n')
            flags=['-std=c11','-Wall','-Wextra','-Werror','-fsanitize=address,undefined','-fno-sanitize-recover=all',
                   '-I',out/'sources/jsnow/Windows','-I',out]
            proof['hardware']=[]
            for level in ['O1','O3']:
                binary=out/('oracle-'+level)
                run(['xcrun','clang',*flags,'-'+level,out/'sources/Tests/ConsumerArithmeticIntelOracle.c','-o',binary],level+'-build')
                observed=json.loads(run([binary],level+'-Intel'))
                assert observed['bsrHardwareVectors']==24576 and observed['idivHardwareVectors']==6144
                proof['hardware'].append(dict(optimization=level,**observed))
        proof['unsupportedEncodingsRejected']=rejected
        compiler=ROOT/'ThirdParty/downloads/llvm-mingw-20260421-ucrt-macos-universal/bin/x86_64-w64-mingw32-clang'
        proof['peCases']=[]
        for scenario in range(9):
            name='fixture-'+str(scenario);exe=out/(name+'.exe');expected_status=9 if scenario in [5,6,7] else 0
            run([compiler,'-O1','-Wall','-Wextra','-Werror','-nostdlib','-fno-builtin','-Wl,--entry,ArithmeticMain',
                 '-Wl,--subsystem,console','-Wl,--no-insert-timestamp','-DARITHMETIC_SCENARIO='+str(scenario),
                 out/'sources/Tests/Fixtures/JsnowConsumerArithmetic.c','-lkernel32','-o',exe],name+'-PE')
            folder=out/(name+'-prepared');manifest=prepare(exe,args.decoder.resolve(),folder,backend_imports=True)
            assert not manifest['unsupportedInstructions'],manifest['unsupportedInstructions']
            units=[folder/n for n in manifest['translationUnits']] or [folder/'PreparedProgram.c']
            binary=out/(name+'-check')
            run(['xcrun','clang',*flags,'-O1',*units,out/'sources/jsnow/Windows/PreparedPE.c',
                 out/'sources/Tests/PreparedPEChecks.c','-o',binary],name+'-build')
            observed=json.loads(run([binary,exe,'0','',str(expected_status)],name+'-dispatch'))
            assert observed['passed']
            assert observed['expectedStatus']==expected_status
            proof['peCases'].append(dict(scenario=scenario,**observed))
        sdk=run(['xcrun','--sdk','iphoneos','--show-sdk-path'],'sdk').strip()
        (out/'arm64-emitter.c').write_text('#include "PreparedPE.h"\n#include "consumer-forms.h"\n'
            'int jsnow_arithmetic_arm64(JNPreparedCPU *cpu,unsigned destination,unsigned source,unsigned divide){\n'
            'if(destination>=16 || source>=16)return 0;return divide ? idiv_forms[source](cpu):bsr_forms[destination][source](cpu);}\n')
        arm=out/'arm64-emitter.o'
        run(['xcrun','clang','-std=c11','-O2','-Wall','-Wextra','-Werror','-target','arm64-apple-ios18.0',
             '-isysroot',sdk,'-I',out/'sources/jsnow/Windows','-I',out,'-c',out/'arm64-emitter.c','-o',arm],'arm64-build')
        proof['arm64ObjectSHA256']=sha(arm)
        assert all(sha(ROOT/name)==digest for name,digest in proof['sourceSHA256'].items())
        proof['status']='CONSUMER_BSR64_IDIV32_INTEL_AND_PREPARED_PE_QUALIFIED_NOT_GAMEPLAY'
    except BaseException as error:
        proof['failure']=type(error).__name__+': '+str(error);raise
    finally:
        proof['finishedUTC']=datetime.now(timezone.utc).isoformat()
        proof['artifactSHA256']={str(p.relative_to(out)):sha(p) for p in out.rglob('*') if p.is_file() and p.name!='receipt.json'}
        (out/'receipt.json').write_text(json.dumps(proof,indent=2)+'\n')
        with lane.open('a') as f:f.write('JSNOW CONSUMER ARITHMETIC DONE '+proof['status']+' lane released\n')
    print(json.dumps({key:proof[key] for key in ['status','unsupportedEncodingsRejected','hardware']}))

if __name__=='__main__':main()
