#!/usr/bin/env python3
"""Qualify the actually reached unlocked memory BTR against Intel and owned PE code."""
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
from jsnow_btr_provenance import verify

def read(p):return json.loads(Path(p).read_bytes())
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    capture_path=BASE/'gta-memory-bts-startup-v1/receipt.json';capture=read(capture_path)
    assert capture['status']=='ORIGINAL_GTA_MEMORY_BTS_CONTINUATION_OBSERVED_NOT_GAMEPLAY'
    assert not capture.get('failure') and capture['result']['status']==9
    assert capture['result']['resumeAddress']=='0x1417f8778'
    assert read(capture_path.parent/'reentry.stdout')==capture['result']
    verify(capture_path.parent,capture)
    probe=capture['result']['finalCodeObservation']['imageProbes'][-1]
    assert probe['readable'] and probe['address']=='0x1417f8778' and probe['hex'].startswith('0fba71180f')
    decoder=ROOT/'Reports/local/jsnow-m6-20261105/gta-startup-v13-page-tail/decode-pe'
    out=args.output.resolve();out.relative_to(ROOT/'Reports/local');out.mkdir(parents=True,exist_ok=False)
    names=set(capture['sourceSHA256'])|{
        'Scripts/check_jsnow_memory_btr.py','Scripts/jsnow_btr_provenance.py',
        'Tests/PreparedMemoryBitResetChecks.c','Tests/WebKitMemoryBitMutationNativeOracle.c',
        'Tests/Fixtures/JsnowMemoryBitReset.c','Tests/PreparedPEChecks.c'}
    report=dict(status='INCOMPLETE',captureReceiptSHA256=sha(capture_path),commands=[],
        startedUTC=datetime.now(timezone.utc).isoformat(),actualInstructionAddress='0x1417f8778',
        actualInstructionBytes='0fba71180f',intentionalChangedSources=['jsnow/Compiler/PrepareInstructions.py'],
        sourceBeforeManifestSHA256=sha(BASE/'memory-btr-before-v1/manifest.json'),
        sourceSHA256={n:sha(ROOT/n)for n in sorted(names)},decoderSHA256=sha(decoder),
        referenceURL='https://www.intel.com/content/dam/www/public/us/en/documents/manuals/64-ia-32-architectures-software-developer-vol-2a-manual.pdf',
        referencePages=[218,219],onlyUnlockedMemoryBTRImmediateAdded=True,
        undefinedArithmeticFlagsPreservedByPolicy=True,ZFUnchangedRequired=True,
        actualNewGTAInstructionExecuted=False,gameFrameProduced=False,phoneUsed=False,
        fps120Qualified=False,phone10PercentQualified=False,fiveHourHeatQualified=False)
    busy={'clang','clang++','make','cmake','xcodebuild','swiftc','swift-frontend','ld','owned-startup'}
    assert not any(Path(n.strip()).name in busy for n in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines())
    lane=ROOT/'Reports/local/wine-pipeline.log'
    with lane.open('a')as f:f.write('\nJSNOW reached memory BTR sole sequential qualification '+out.name+'\n')
    def run(command,label,timeout=180):
        command=list(map(str,command));report['commands'].append(command)
        result=subprocess.run(command,cwd=ROOT,capture_output=True,text=True,timeout=timeout)
        (out/(label+'.log')).write_text(result.stdout+result.stderr)
        result.check_returncode();return result.stdout
    def decode(raw):
        r=subprocess.run([str(decoder),raw.hex()],capture_output=True,text=True,timeout=5)
        if r.returncode:return None
        op=json.loads(r.stdout)['operations'][0]
        if op['length']!=len(raw):return None
        op['bytes']=raw.hex();return op
    try:
        for name in sorted(names):
            target=out/'sources'/name;target.parent.mkdir(parents=True,exist_ok=True)
            subprocess.run(['cp','-c',ROOT/name,target],check=True)
        oracle=out/'native-reference'
        run(['xcrun','clang','-std=c11','-O2','-mno-red-zone','-Wall','-Wextra','-Werror',
             ROOT/'Tests/WebKitMemoryBitMutationNativeOracle.c','-o',oracle],'oracle-build')
        full=json.loads(run([oracle],'oracle'))
        assert full['architecture']=='x86_64' and full['caseCount']==len(full['cases'])==720
        reference=[v for v in full['cases']if v['operation']=='btr'];assert len(reference)==240
        (out/'reference.json').write_text(json.dumps(full,indent=2)+'\n')
        immediates=[0,1,2,15,16,31,32,63,127,255];functions=[];encodings=[];rejected=[]
        for width in [16,32,64]:
            for immediate in immediates:
                for mode in range(4):
                    prefix=b'\x66'if width==16 else b''
                    rex=(8 if width==64 else 0)|(1 if mode==1 else 0)
                    if rex:prefix+=bytes([0x40|rex])
                    if mode==0:body=bytes.fromhex('0fba31')
                    elif mode==1:body=bytes.fromhex('0fba745208')
                    elif mode==2:body=bytes.fromhex('0fba71f8')
                    else:
                        length=len(prefix)+8
                        body=bytes.fromhex('0fba35')+(64-0x1000-length).to_bytes(4,'little',signed=True)
                    raw=prefix+body+bytes([immediate]);op=decode(raw)
                    assert op and op['alu']==6 and not op['registerOperand']
                    lines=special_instruction(op,0x140001000);assert lines
                    functions.append('static int form_'+str(len(functions))+'(JNPreparedCPU *cpu){\n'+'\n'.join(lines)+'\nreturn 1;}')
                    encodings.append(raw.hex())
                for prefix in [b'\xf0',b'\xf2',b'\xf3',b'\x67',b'\x2e',b'\x64',b'\x65']:
                    raw=prefix+(b'\x66'if width==16 else b'\x48'if width==64 else b'')+bytes.fromhex('0fba31')+bytes([immediate])
                    op=decode(raw);assert op is None or special_instruction(op,0x140001000)is None
                    rejected.append(raw.hex())
        # BTC and register-offset memory strings remain unsupported; BTS stays qualified.
        for raw in ['0fba390f','0fab21','0fb321']:
            op=decode(bytes.fromhex(raw));assert op is None or special_instruction(op,0x140001000)is None
            rejected.append(raw)
        vectors=[]
        for v in reference:
            form=[16,32,64].index(v['width'])*10+immediates.index(v['immediate'])
            vectors.append('{UINT64_C(0x'+v['value']+'),UINT64_C(0x'+v['after']+'),'+
                ','.join(map(str,[form,v['carry'],v['width'],v['immediate']]))+'}')
        header='#define MEMORY_BIT_RESET_FORMS_VERSION 1\n'+'\n'.join(functions)
        header+='\ntypedef int (*Form)(JNPreparedCPU *);\nstatic const Form forms[]={'+','.join('form_'+str(i)for i in range(len(functions)))+'};\n'
        header+='typedef struct{uint64_t value,after;unsigned form,carry,width,immediate;}Vector;\nstatic const Vector vectors[]={'+','.join(vectors)+'};\n'
        for name,raw in [('form_invalid_write','0fba310f'),('form_original_btr','0fba71180f')]:
            op=decode(bytes.fromhex(raw));lines=special_instruction(op,0x140001000);assert lines
            header+='static int '+name+'(JNPreparedCPU *cpu){\n'+'\n'.join(lines)+'\nreturn 1;}\n'
        # Separate successful RIP-relative destination, inside the RW image page.
        raw=bytes.fromhex('0fba35')+(8256-0x1000-8).to_bytes(4,'little',signed=True)+b'\x0f'
        lines=special_instruction(decode(raw),0x140001000);assert lines
        header+='static int form_rip_write(JNPreparedCPU *cpu){\n'+'\n'.join(lines)+'\nreturn 1;}\n'
        (out/'MemoryBitResetForms.inc').write_text(header)
        flags=['-std=c11','-Wall','-Wextra','-Werror','-fsanitize=address,undefined','-fno-sanitize-recover=undefined',
               '-I',ROOT/'jsnow/Windows','-I',out]
        report['hardwareAndPermissionChecks']=[]
        for level in ['O1','O3']:
            binary=out/('memory-'+level)
            run(['xcrun','clang',*flags,'-'+level,ROOT/'Tests/PreparedMemoryBitResetChecks.c',
                 ROOT/'jsnow/Windows/PreparedPE.c','-o',binary],level+'-build')
            result=json.loads(run([binary],level+'-check'))
            assert result['hardwareMatchedAddressFlagCases']==1440 and result['readOnlyRejections']==480
            assert result['rejectedWritesAtomic']
            report['hardwareAndPermissionChecks'].append(dict(optimization=level,**result))
        report['unsupportedEncodingsRejected']=rejected;report['supportedEncodingCount']=len(encodings)
        cc=ROOT/'ThirdParty/downloads/llvm-mingw-20260421-ucrt-macos-universal/bin/x86_64-w64-mingw32-clang'
        report['peCases']=[]
        for name,defines,status in [('zero',['-DBTR_VALUE=0'],0),('one',['-DBTR_VALUE=0x8000'],0),
            ('readonly',['-DBTR_READONLY=1'],3),('null',['-DBTR_ADDRESS=0'],3),
            ('short',['-DBTR_ADDRESS=0x7000ffff'],3)]:
            exe=out/(name+'.exe')
            run([cc,'-O1','-Wall','-Wextra','-Werror','-nostdlib','-fno-builtin','-Wl,--entry,BitResetMain',
                '-Wl,--subsystem,console','-Wl,--no-insert-timestamp',*defines,
                ROOT/'Tests/Fixtures/JsnowMemoryBitReset.c','-lkernel32','-o',exe],name+'-fixture')
            prepared=out/('pe-'+name);manifest=prepare(exe,decoder,prepared,backend_imports=True)
            assert not manifest['unsupportedInstructions']
            # Owned complete PE input has no mutable captured execution windows;
            # guardExpectedBytes is metadata of that separate preparation mode.
            assert any(op['bytes']=='0fba71180f' and op['opcode']==0x1ba and op['alu']==6
                       and not op['registerOperand'] and op['allowed'] for op in manifest['operations'].values())
            units=[prepared/n for n in manifest['translationUnits']]or[prepared/'PreparedProgram.c']
            binary=out/('pe-check-'+name)
            run(['xcrun','clang',*flags,'-O1',*units,ROOT/'jsnow/Windows/PreparedPE.c',
                 ROOT/'Tests/PreparedPEChecks.c','-o',binary],name+'-pe-build')
            result=json.loads(run([binary,exe,'0','',str(status)],name+'-pe-check'))
            assert result['passed'];report['peCases'].append(dict(case=name,**result))
        guards=BASE/'virtual-memory-v4/guards';proof=read(guards.parent/'receipt.json')
        assert sha(guards)==proof['artifactSHA256']['guards']
        report['reusedCoreGuardBinarySHA256']=sha(guards)
        report['coreGuards']=json.loads(run([guards],'core-guards'))
        sdk=run(['xcrun','--sdk','iphoneos','--show-sdk-path'],'sdk').strip();arm=out/'memory-btr-arm64.o'
        run(['xcrun','clang','-std=c11','-O2','-Wall','-Wextra','-Werror','-target','arm64-apple-ios18.0',
            '-isysroot',sdk,'-I',ROOT/'jsnow/Windows','-I',out,'-c',ROOT/'Tests/PreparedMemoryBitResetChecks.c','-o',arm],'arm64-build')
        report['arm64ObjectSHA256']=sha(arm)
        assert all(sha(ROOT/n)==digest for n,digest in report['sourceSHA256'].items())
        report['status']='REACHED_MEMORY_BTR_IMMEDIATE_MATCHES_INTEL_AND_CHECKED_WRITES_NOT_GAMEPLAY'
    except BaseException as error:
        report['failure']=type(error).__name__+': '+str(error);raise
    finally:
        report['finishedUTC']=datetime.now(timezone.utc).isoformat()
        report['artifactSHA256']={str(p.relative_to(out)):sha(p)for p in out.rglob('*')if p.is_file()and p.name!='receipt.json'}
        (out/'receipt.json').write_text(json.dumps(report,indent=2)+'\n')
        with lane.open('a')as f:f.write('JSNOW reached memory BTR DONE '+report['status']+' lane released\n')
    print(json.dumps({k:report[k]for k in ['status','supportedEncodingCount','hardwareAndPermissionChecks']}))

if __name__=='__main__':main()
