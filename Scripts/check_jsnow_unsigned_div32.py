#!/usr/bin/env python3
"""Qualify captured insertion-helper DIV ECX/EBP before title integration."""
import argparse
from datetime import datetime,timezone
import hashlib,json,subprocess,sys
from pathlib import Path
from jsnow_unsigned_div32 import unsigned_div32,install
from jsnow_post_stop_requests import _StreamDecoder

ROOT=Path(__file__).resolve().parents[1]
ADDRESS=0x1405e79df


def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True)
    out=p.parse_args().output.resolve()
    # One tiny sequential compiler lane. A retained startup process may keep
    # executing; this check neither samples nor claims its timing/performance.
    busy={'clang','clang++','ld','make','cmake','xcodebuild','swiftc','swift-frontend'}
    assert not any(Path(v.strip()).name in busy for v in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines())
    out.mkdir(parents=True,exist_ok=False)
    names=['Scripts/check_jsnow_unsigned_div32.py','Scripts/jsnow_unsigned_div32.py','Tests/PreparedUnsignedDiv32Checks.c',
           'Scripts/jsnow_post_stop_requests.py','jsnow/Windows/PreparedPE.h']
    report={'status':'INCOMPLETE','startedUTC':datetime.now(timezone.utc).isoformat(),
            'sourceSHA256':{n:sha(ROOT/n) for n in names},'commands':[],'checks':[],
            'titleIntegration':False,'gameExecuted':False,'phoneUsed':False,
            'scope':'Bare DIV ECX/EBP with Intel quotient/remainder oracle; not a game caller or startup completion'}
    for n in names:
        target=out/'sources'/n;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes((ROOT/n).read_bytes())
    lane=ROOT/'Reports/local/wine-pipeline.log'
    def run(label,command):
        command=list(map(str,command));report['commands'].append(command)
        with (out/(label+'.stdout')).open('w') as so,(out/(label+'.stderr')).open('w') as se:
            subprocess.run(command,cwd=ROOT,stdout=so,stderr=se,check=True,timeout=90)
        return (out/(label+'.stdout')).read_text()
    decoder=_StreamDecoder()
    def decode(raw):
        data=bytes.fromhex(raw);op=decoder.one(data)
        return dict(op,bytes=raw) if op['length']==len(data) else None
    with lane.open('a') as f:f.write('\nJSNOW DIV ECX sole qualification lane '+out.name+'\n')
    try:
        op=decode('f7f1');lines=unsigned_div32(op,ADDRESS);assert lines
        code='int jn_div_ecx_emitted(JNPreparedCPU *cpu){\n'+'\n'.join(lines)+'\nreturn 1;\n}\n'
        (out/'DivECXForms.inc').write_text(code)
        compiler=ROOT/'Reports/local/jsnow-gta-intake-20261109/constructor-complete-profile-design-v1/compiler-tree/jsnow/Compiler'
        sys.path.insert(0,str(compiler));import PrepareInstructions as pi
        previous=install(pi,{ADDRESS});assert previous(op,ADDRESS) is None
        assert pi.special_instruction(op,ADDRESS)==lines and pi.special_instruction(op,ADDRESS+1) is None
        for raw in ['f7f9','48f7f1']:
            retained=decode(raw);before=previous(retained,ADDRESS)
            assert before is not None and pi.special_instruction(retained,ADDRESS)==before
        report['retainedPriorSignedAnd64BitEmissionUnchanged']=True
        rejected=[]
        for raw in ['f7f0','f7f2','f7f3','f7f9','66f7f1','48f7f1','41f7f1','f0f7f1','f3f7f1','67f7f1','64f7f1','f731','f7f100']:
            try:bad=decode(raw)
            except ValueError:bad=None
            assert bad is None or unsigned_div32(bad,ADDRESS) is None,raw
            rejected.append(raw)
        report['rejectedEncodings']=rejected
        for key,value in [('width',8),('rm',2),('alu',7),('opcode',0xf6),('registerOperand',False),('address64',False),('reg',7)]:
            altered=dict(op);altered[key]=value;assert unsigned_div32(altered,ADDRESS) is None,key
        report['alteredMetadataRejections']=7
        for register,raw in [(1,'f7f1'),(5,'f7f5')]:
            form=unsigned_div32(decode(raw),ADDRESS);assert form
            code='int jn_div_ecx_emitted(JNPreparedCPU *cpu){\n'+'\n'.join(form)+'\nreturn 1;\n}\n'
            (out/'DivECXForms.inc').write_text(code)
            (out/('div-register-'+str(register)+'.inc')).write_text(code)
            for level in ['O1','O3']:
                label='reg'+str(register)+'-'+level;binary=out/('div-'+label)
                run(label+'-build',['xcrun','clang','-std=c11','-'+level,'-g','-Wall','-Wextra','-Werror',
                                  '-DJN_DIVISOR_REGISTER='+str(register),'-fsanitize=address,undefined','-fno-sanitize-recover=all',
                                  '-I',ROOT/'jsnow/Windows','-I',out,ROOT/'Tests/PreparedUnsignedDiv32Checks.c','-o',binary])
                result=json.loads(run(label+'-run',[binary]));assert result=={'intelCases':8237,'faultRejections':32,'gameExecuted':False}
                report['checks'].append(dict(optimization=level,divisorRegister=register,**result))
        arm=out/'div-arm64.c'
        combined='\n'.join((out/('div-register-'+str(reg)+'.inc')).read_text().replace('jn_div_ecx_emitted','jn_div_r'+str(reg)) for reg in (1,5))
        arm.write_text('#include "PreparedPE.h"\n'+combined)
        sdk=run('sdk',['xcrun','--sdk','iphoneos','--show-sdk-path']).strip()
        run('arm64-compile',['xcrun','clang','-std=c11','-O2','-Wall','-Wextra','-Werror','-target','arm64-apple-ios18.0',
                             '-isysroot',sdk,'-I',ROOT/'jsnow/Windows','-c',arm,'-o',out/'div-arm64.o'])
        assert all(sha(ROOT/n)==v for n,v in report['sourceSHA256'].items())
        report['status']='DIV_ECX_EBP_INTEL_AND_REJECTED_FORMS_QUALIFIED_NOT_TITLE_INTEGRATION'
    finally:
        decoder.close();report['finishedUTC']=datetime.now(timezone.utc).isoformat()
        report['artifactSHA256']={str(p.relative_to(out)):sha(p) for p in out.rglob('*') if p.is_file() and p.name!='receipt.json'}
        (out/'receipt.json').write_text(json.dumps(report,indent=2)+'\n')
        with lane.open('a') as f:f.write('JSNOW DIV ECX DONE '+report['status']+' lane released\n')
    print(report['status'])


if __name__=='__main__':main()
