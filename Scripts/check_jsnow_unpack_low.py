#!/usr/bin/env python3
"""Qualify the reached original register shuffle without changing frozen code."""
import argparse
from datetime import datetime,timezone
import json
from pathlib import Path
import subprocess
import sys
import check_jsnow_constructor_batch_model as core
from jsnow_unpack_low import emit,install

ROOT,BASE,read,sha=core.ROOT,core.BASE,core.read,core.sha
DECODER=ROOT/'Reports/local/jsnow-m6-20261105/gta-startup-v13-page-tail/decode-pe'
COMPILER=BASE/'constructor-static-profile-design-v1/compiler-tree/jsnow/Compiler'


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();out=a.output.resolve();out.relative_to(BASE);out.mkdir(exist_ok=False)
    capture=BASE/'gta-rng-window-startup-v2';raw=read(capture/'receipt.json');core.verify_files(capture,raw)
    assert raw['status']=='INCOMPLETE'and raw['result']==read(capture/'reentry.stdout')
    b=raw['result'];assert b['status']==9 and b['resumeAddress']=='0x14194e19f'
    manifest=read(BASE/'gta-rng-table-code-v1/prepared/manifest.json')
    actual=manifest['operations'][str(0x194e19f)]
    assert actual['bytes']==actual['guardExpectedBytes']=='0f14c8'and actual['control']=='unsupported'
    assert b['sliceSamples'][-1]['imageProbes'][0]['hex'][54:60]=='0f14c8'
    names=('Scripts/check_jsnow_unpack_low.py','Scripts/jsnow_unpack_low.py','Tests/PreparedUnpackLowChecks.c')
    r=dict(status='INCOMPLETE',startedUTC=datetime.now(timezone.utc).isoformat(),commands=[],checks=[],
           captureReceiptSHA256=sha(capture/'receipt.json'),actualInstruction='0x14194e19f',actualBytes='0f14c8',
           sourceSHA256={n:sha(ROOT/n)for n in names},decoderSHA256=sha(DECODER),
           referenceURL='https://www.intel.com/content/dam/www/public/us/en/documents/manuals/64-ia-32-architectures-software-developer-vol-2b-manual.pdf',
           referencePages=[701,704],newGameInstructionExecuted=False,gameFrameProduced=False,phoneUsed=False)
    lane=ROOT/'Reports/local/wine-pipeline.log'
    def run(command,label):
        command=list(map(str,command));r['commands'].append(command)
        result=subprocess.run(command,cwd=ROOT,capture_output=True,text=True,timeout=180)
        (out/(label+'.stdout')).write_text(result.stdout);(out/(label+'.stderr')).write_text(result.stderr)
        result.check_returncode();return result.stdout
    try:
        sys.path.insert(0,str(COMPILER));import PrepareInstructions
        prior=install(PrepareInstructions)
        def decode(raw):
            result=subprocess.run([str(DECODER),raw.hex()],capture_output=True,text=True,timeout=5)
            if result.returncode:return None
            op=json.loads(result.stdout)['operations'][0]
            if op['length']!=len(raw):return None
            return dict(op,bytes=raw.hex())
        functions=[]
        for dst in range(8):
            for src in range(8):
                raw=bytes((15,20,192+8*dst+src));op=decode(raw);assert op
                assert prior(op,0x140001000)is None
                lines=PrepareInstructions.special_instruction(op,0x140001000);assert lines==emit(op,0x140001000)
                functions.append('static int form_'+str(len(functions))+'(JNPreparedCPU *cpu){\n'+'\n'.join(lines)+'\nreturn 1;}')
        rejected=[]
        for raw in ['0f1400','0f1408','0f140d00000000','410f14c8','440f14c8','480f14c8',
                    'f20f14c8','f30f14c8','f00f14c8','670f14c8','2e0f14c8','640f14c8','650f14c8']:
            op=decode(bytes.fromhex(raw));assert op is None or emit(op,0x140001000)is None
            rejected.append(raw)
        # Prefix66 is UNPCKLPD: its existing different-lane emitter stays exact.
        old=decode(bytes.fromhex('660f14c8'));assert old and prior(old,0x140001000)
        assert PrepareInstructions.special_instruction(old,0x140001000)==prior(old,0x140001000)
        for raw in ('0f28c8','0f57d2','660f60c8','660f61c8','660f62c8','660f6cc8'):
            op=decode(bytes.fromhex(raw));assert op and prior(op,0x140001000)
            assert PrepareInstructions.special_instruction(op,0x140001000)==prior(op,0x140001000)
        (out/'UnpackLowForms.inc').write_text('\n'.join(functions)+'\ntypedef int(*Form)(JNPreparedCPU*);\nstatic const Form forms[]={'+','.join('form_'+str(i)for i in range(64))+'};\n')
        busy={'clang','clang++','ld','make','cmake','xcodebuild','swiftc','swift-frontend','owned-startup'}
        assert not any(Path(n.strip()).name in busy for n in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines())
        with lane.open('a')as f:f.write('\nJSNOW UNPCKLPS sole qualification lane '+out.name+'\n')
        for opt in ('O1','O3'):
            binary=out/('unpack-'+opt)
            run(['xcrun','clang','-std=c11','-'+opt,'-g','-Wall','-Wextra','-Werror','-fsanitize=address,undefined',
                 '-fno-sanitize-recover=undefined','-I',ROOT/'jsnow/Windows','-I',out,
                 ROOT/'Tests/PreparedUnpackLowChecks.c','-o',binary],opt+'-build')
            result=json.loads(run([binary],opt+'-check'))
            assert result==dict(stateCases=5120,aliasCases=640,intelHardwareOracle=True,registersFlagsMemoryAndOtherVectorsUnchanged=True,gameplay=False)
            r['checks'].append(dict(optimization=opt,**result))
        sdk=run(['xcrun','--sdk','iphoneos','--show-sdk-path'],'sdk').strip()
        run(['xcrun','clang','-std=c11','-O2','-Wall','-Wextra','-Werror','-target','arm64-apple-ios18.0','-isysroot',sdk,
             '-I',ROOT/'jsnow/Windows','-I',out,'-c',ROOT/'Tests/PreparedUnpackLowChecks.c','-o',out/'unpack-arm64.o'],'arm64')
        r.update(status='REACHED_REGISTER_UNPCKLPS_MATCHES_INTEL_WITH_STATE_AND_PREFIX_REJECTIONS_NOT_GAMEPLAY',
                 supportedForms=64,rejectedForms=rejected,priorDifferentInstructionsPreserved=True,
                 arm64CompilationOnly=True,arm64ObjectSHA256=sha(out/'unpack-arm64.o'),runtimeUnchanged=True)
    except BaseException as error:r['failure']=type(error).__name__+': '+str(error);raise
    finally:
        for name in names:
            dest=out/'sources'/name;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes((ROOT/name).read_bytes())
        r['artifactSHA256']={str(p.relative_to(out)):sha(p)for p in out.rglob('*')if p.is_file()and p.name!='receipt.json'}
        (out/'receipt.json').write_text(json.dumps(r,indent=2)+'\n')
        with lane.open('a')as f:f.write('JSNOW UNPCKLPS DONE '+r['status']+' lane released\n')
    print(json.dumps(dict(status=r['status'],checks=r['checks'])))


if __name__=='__main__':main()
