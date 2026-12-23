#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Qualify immediate memory BT against Intel hardware and checked PE memory."""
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

def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def read(p):return json.loads(Path(p).read_bytes())

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ['capture','decoder','output']:parser.add_argument('--'+name,type=Path,required=True)
    args=parser.parse_args();prior=read(args.capture)
    changed='jsnow/Compiler/PrepareInstructions.py';frozen=BASE/'memory-bt-before-v1'
    assert prior['status']=='LOCAL_GTA_CURRENT_WINDOW_REPLAY_OBSERVED_NOT_GAMEPLAY'
    assert prior['result']['resumeAddress']=='0x1417fa3d0'
    view=prior['result']['finalCodeObservation']['imageProbes'][-1]
    actual=bytes.fromhex(view['hex']);assert actual[:20].hex()=='4c8bd94983f808726b0fb6d20fba2528c2770101'
    assert int(prior['result']['sliceSamples'][-1]['registers'][8],16)==257
    before=read(frozen/'manifest.json');assert before['priorCaptureSHA256']==sha(args.capture)
    for name,digest in prior['sourceSHA256'].items():
        assert sha(frozen/name if name==changed else ROOT/name)==digest,name
    busy={'clang','clang++','make','cmake','xcodebuild','swiftc','swift-frontend','ld','owned-startup'}
    assert not any(Path(s.strip()).name in busy for s in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines())
    out=args.output.resolve();out.relative_to(ROOT/'Reports/local');out.mkdir(parents=True,exist_ok=False)
    names=set(prior['sourceSHA256'])|{'Tests/PreparedMemoryBitChecks.py','Tests/PreparedMemoryBitChecks.c',
        'Tests/PreparedMemoryBitNativeOracle.c','Tests/Fixtures/JsnowMemoryBit.c','Tests/PreparedPEChecks.c'}
    report=dict(status='INCOMPLETE',commands=[],startedUTC=datetime.now(timezone.utc).isoformat(),
        priorCaptureSHA256=sha(args.capture),intentionalChangedSources=[changed],decoderSHA256=sha(args.decoder),
        sourceSHA256={n:sha(ROOT/n)for n in sorted(names)},gameExecuted=False,phoneUsed=False,
        sourceBeforeManifestSHA256=sha(frozen/'manifest.json'),actualCapturedInstructionAddress='0x1417fa3dc',
        instructionReachedInFullReplay=False,straightLinePathCondition={'r8':257,'comparedTo':8,'unsignedBelow':False})
    lane=ROOT/'Reports/local/wine-pipeline.log'
    with lane.open('a')as stream:stream.write('\nJSNOW memory BT sole sequential Intel/PE/ARM64 checks '+out.name+'\n')
    def run(command,label,timeout=180):
        command=list(map(str,command));report['commands'].append(command)
        result=subprocess.run(command,cwd=ROOT,capture_output=True,text=True,timeout=timeout)
        (out/(label+'.log')).write_text(result.stdout+result.stderr);result.check_returncode();return result.stdout
    def decode(raw):
        r=subprocess.run([str(args.decoder),raw.hex()],capture_output=True,text=True,timeout=5)
        if r.returncode:return None
        op=json.loads(r.stdout)['operations'][0]
        if op['length']!=len(raw):return None
        op['bytes']=raw.hex();return op
    try:
        for name in names:
            path=out/'sources'/name;path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes((ROOT/name).read_bytes())
        # Primary reference is the actual instruction, not an algebraic oracle
        # copied from the emitter. High immediate bits are tested on Intel.
        oracle=out/'native-reference'
        run(['xcrun','clang','-std=c11','-O2','-mno-red-zone','-Wall','-Wextra','-Werror',
            ROOT/'Tests/PreparedMemoryBitNativeOracle.c','-o',oracle],'reference-build')
        reference=json.loads(run([oracle],'reference'))
        assert reference['caseCount']==len(reference['cases'])==240
        assert all(v['value']==v['after'] and v['zeroBefore']==v['zeroAfter']for v in reference['cases'])
        (out/'reference.json').write_text(json.dumps(reference,indent=2)+'\n')
        immediates=[0,1,2,15,16,31,32,63,127,255];functions=[];encodings=[];rejected=0
        for width in [16,32,64]:
            for immediate in immediates:
                for mode in range(4):
                    prefix=b'\x66'if width==16 else b''
                    rex=(8 if width==64 else 0)|(1 if mode==1 else 0)
                    if rex:prefix+=bytes([0x40|rex])
                    if mode==0:body=bytes.fromhex('0fba21')
                    elif mode==1:body=bytes.fromhex('0fba645208')
                    elif mode==2:body=bytes.fromhex('0fba61f8')
                    else:
                        length=len(prefix)+8
                        body=bytes.fromhex('0fba25')+(-0x1000-length).to_bytes(4,'little',signed=True)
                    raw=prefix+body+bytes([immediate]);op=decode(raw)
                    assert op and op['alu']==4 and not op['registerOperand']
                    lines=special_instruction(op,0x140001000);assert lines
                    functions.append('static int form_'+str(len(functions))+'(JNPreparedCPU *cpu){\n'+'\n'.join(lines)+'\nreturn 1;}')
                    encodings.append(raw.hex())
                for prefix in [b'\xf0',b'\xf2',b'\xf3',b'\x67',b'\x2e',b'\x64',b'\x65']:
                    raw=prefix+(b'\x66'if width==16 else b'\x48'if width==64 else b'')+bytes.fromhex('0fba21')+bytes([immediate])
                    op=decode(raw);assert op is None or special_instruction(op,0x140001000)is None
                    rejected+=1
        for raw in ['0fba2901','0fba3101','0fba3901','0fa321']:
            op=decode(bytes.fromhex(raw));assert op is None or special_instruction(op,0x140001000)is None;rejected+=1
        op=decode(actual[12:20]);assert op and special_instruction(op,0x1417fa3dc)
        # Exact RIP displacement decoding from the actual captured instruction.
        assert 0x1417fa3dc+op['length']+op['displacement']==0x142f7660c
        invalid=special_instruction(decode(bytes.fromhex('0fba2101')),0x140001000)
        vectors=[]
        for v in reference['cases']:
            form=[16,32,64].index(v['width'])*10+immediates.index(v['immediate'])
            vectors.append('{UINT64_C(0x'+v['value']+'),'+','.join(map(str,[form,v['carry'],v['width'],v['immediate']]))+'}')
        header='\n'.join(functions)+'\ntypedef int (*Form)(JNPreparedCPU *);\nstatic const Form forms[]={'+','.join('form_'+str(i)for i in range(len(functions)))+'};\n'
        header+='typedef struct{uint64_t value;unsigned form,carry,width,immediate;}Vector;\nstatic const Vector vectors[]={'+','.join(vectors)+'};\n'
        header+='static int form_invalid_read(JNPreparedCPU *cpu){\n'+'\n'.join(invalid)+'\nreturn 1;}\n'
        (out/'MemoryBitForms.inc').write_text(header)
        flags=['-std=c11','-Wall','-Wextra','-Werror','-fsanitize=address,undefined','-fno-sanitize-recover=undefined',
            '-I',ROOT/'jsnow/Windows','-I',out]
        report['hardwareAndMemoryChecks']=[]
        for level in ['O1','O3']:
            binary=out/('memory-'+level)
            run(['xcrun','clang',*flags,'-'+level,ROOT/'Tests/PreparedMemoryBitChecks.c',ROOT/'jsnow/Windows/PreparedPE.c','-o',binary],level+'-build')
            result=json.loads(run([binary],level+'-check'))
            assert result['hardwareMatchedAddressCases']==720 and result['readOnlyCases']==240 and result['rejectedReads']==5
            report['hardwareAndMemoryChecks'].append(dict(optimization=level,**result))
        report['unsupportedEncodingsRejected']=rejected;report['supportedEncodingCount']=len(encodings)
        cc=ROOT/'ThirdParty/downloads/llvm-mingw-20260421-ucrt-macos-universal/bin/x86_64-w64-mingw32-clang'
        report['peCases']=[]
        for name,defines,status in [('zero',['-DBT_VALUE=0'],0),('one',['-DBT_VALUE=2'],0),
                ('null',['-DBT_ADDRESS=0'],3),('short',['-DBT_ADDRESS=0x7000ffff'],3)]:
            exe=out/('bit-'+name+'.exe')
            run([cc,'-O1','-Wall','-Wextra','-Werror','-nostdlib','-fno-builtin','-Wl,--entry,BitMain','-Wl,--subsystem,console',
                '-Wl,--no-insert-timestamp',*defines,ROOT/'Tests/Fixtures/JsnowMemoryBit.c','-lkernel32','-o',exe],name+'-fixture')
            directory=out/('pe-'+name);manifest=prepare(exe,args.decoder.resolve(),directory,backend_imports=True)
            assert not manifest['unsupportedInstructions']
            assert any(op['opcode']==0x1ba and not op['registerOperand']for op in manifest['operations'].values())
            binary=out/('pe-check-'+name);units=[directory/n for n in manifest['translationUnits']]or[directory/'PreparedProgram.c']
            run(['xcrun','clang',*flags,'-O1',*units,ROOT/'jsnow/Windows/PreparedPE.c',ROOT/'Tests/PreparedPEChecks.c','-o',binary],name+'-pe-build')
            result=json.loads(run([binary,exe,'0','',str(status)],'pe-'+name))
            assert result['passed'];report['peCases'].append(dict(case=name,**result))
        guards=BASE/'file-type-v3/memory-O3';guard_proof=read(guards.parent/'receipt.json')
        assert sha(guards)==guard_proof['artifactSHA256']['memory-O3']
        report['coreGuards']=json.loads(run([guards],'core-guards'))
        # Compile the same emitted bodies for iOS. This is not phone execution.
        sdk=run(['xcrun','--sdk','iphoneos','--show-sdk-path'],'sdk').strip()
        arm=out/'memory-bit-arm64.o'
        run(['xcrun','clang','-std=c11','-O2','-Wall','-Wextra','-Werror','-target','arm64-apple-ios18.0','-isysroot',sdk,
            '-I',ROOT/'jsnow/Windows','-I',out,'-c',ROOT/'Tests/PreparedMemoryBitChecks.c','-o',arm],'arm64-build')
        report['arm64ObjectSHA256']=sha(arm)
        assert all(sha(ROOT/n)==h for n,h in report['sourceSHA256'].items())
        report['status']='MEMORY_BT_IMMEDIATE_MATCHES_INTEL_AND_CHECKED_READS_NOT_GAMEPLAY'
    except BaseException as error:report['failure']=type(error).__name__+': '+str(error);raise
    finally:
        report['finishedUTC']=datetime.now(timezone.utc).isoformat()
        report['artifactSHA256']={str(p.relative_to(out)):sha(p)for p in out.rglob('*')if p.is_file()and p.name!='receipt.json'}
        (out/'receipt.json').write_text(json.dumps(report,indent=2)+'\n')
        with lane.open('a')as stream:stream.write('JSNOW memory BT DONE '+report['status']+' lane released\n')
    print(json.dumps({k:report[k]for k in ['status','hardwareAndMemoryChecks','unsupportedEncodingsRejected','supportedEncodingCount']}))

if __name__=='__main__':main()
