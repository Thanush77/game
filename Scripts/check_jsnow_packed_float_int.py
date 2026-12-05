#!/usr/bin/env python3
"""Qualify the reached packed conversions/shifts against Intel and the frozen core."""
import argparse
from datetime import datetime,timezone
import json
from pathlib import Path
import subprocess
import sys
import check_jsnow_constructor_batch_model as core
from jsnow_packed_float_int import floating,vector,install
from jsnow_post_stop_requests import _StreamDecoder,DECODER

ROOT,BASE,read,sha=core.ROOT,core.BASE,core.read,core.sha


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',type=Path,required=True)
    out=parser.parse_args().output.resolve();out.relative_to(BASE)
    busy={'clang','clang++','ld','make','cmake','xcodebuild','swiftc','swift-frontend','owned-startup'}
    assert not any(Path(n.strip()).name in busy for n in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines())
    out.mkdir(exist_ok=False)
    names=('Scripts/check_jsnow_packed_float_int.py','Scripts/jsnow_packed_float_int.py',
           'Tests/PreparedPackedFloatIntChecks.c','Tests/PreparedPackedFloatIntSessionChecks.c',
           'Tests/Fixtures/JsnowPackedFloatInt.S','Scripts/jsnow_post_stop_requests.py')
    receipt=dict(status='INCOMPLETE',startedUTC=datetime.now(timezone.utc).isoformat(),
        sourceSHA256={n:sha(ROOT/n)for n in names},commands=[],checks=[],coreChecks=[],
        runtimeChanged=False,gameFrameProduced=False,phoneUsed=False,
        referenceURL='https://cdrdv2-public.intel.com/868140/253666-089-sdm-vol-2a.pdf',
        referencePages=[366,367,368],hostFloatingPointUsedByConversion=False,
        supportedForms=['f30f5bc8','660f73d804','660f73d80c','660f73d908'],
        guestMXCSRContract='default controls, all exceptions masked, all six prior sticky flags preserved')
    lane=ROOT/'Reports/local/wine-pipeline.log';decoder=_StreamDecoder()
    def decode(value):
        raw=bytes.fromhex(value);op=decoder.one(raw)
        return dict(op,bytes=raw.hex()) if op['length']==len(raw)else None
    def run(command,label,timeout=180):
        command=list(map(str,command));receipt['commands'].append(command)
        with(out/(label+'.stdout')).open('w')as so,(out/(label+'.stderr')).open('w')as se:
            subprocess.run(command,cwd=ROOT,stdout=so,stderr=se,check=True,timeout=timeout)
        return(out/(label+'.stdout')).read_text()
    with lane.open('a')as log:log.write('\nJSNOW PACKED FLOAT INT sole qualification lane '+out.name+'\n')
    try:
        compiler=BASE/'constructor-complete-profile-design-v1/compiler-tree/jsnow/Compiler'
        sys.path.insert(0,str(compiler));import PrepareInstructions as pi
        pf,pv=install(pi)
        forms=[]
        for name,value in zip(('convert','shift4','shift12','shift8'),receipt['supportedForms'],strict=True):
            operation=decode(value);assert operation
            emitter=floating if name=='convert'else vector
            prior=pf if name=='convert'else pv
            assert prior(operation,0x141959042)is None
            lines=emitter(operation,0x141959042);assert lines
            assert pi.special_instruction(operation,0x141959042)==lines
            forms.append('static int '+name+'(JNPreparedCPU *cpu){\n'+'\n'.join(lines)+'\nreturn 1;}\n')
        (out/'PackedFloatIntForms.inc').write_text('\n'.join(forms))
        rejected=[]
        values=['f30f5bc0','f30f5bca','f30f5b00','0f5bc8','660f5bc8','f20f5bc8',
                'f0f30f5bc8','67f30f5bc8','64f30f5bc8','f3440f5bc8','f3480f5bc8',
                '660f73d800','660f73d810','660f73d80400','660f73f804','f3660f73d804',
                '67660f73d804','64660f73d804','66410f73d804','660f73da08']
        for value in values:
            try:op=decode(value)
            except ValueError:op=None
            assert op is None or floating(op,0)is None and vector(op,0)is None
            rejected.append(value)
        receipt['rejectedEncodings']=rejected
        for level in ('O1','O3'):
            binary=out/('forms-'+level)
            run(['xcrun','clang','-std=c11','-'+level,'-g','-Wall','-Wextra','-Werror',
                 '-fsanitize=address,undefined','-fno-sanitize-recover=all','-mno-red-zone',
                 '-I',ROOT/'jsnow/Windows','-I',out,ROOT/'Tests/PreparedPackedFloatIntChecks.c','-o',binary],level+'-build')
            result=json.loads(run([binary],level+'-run'))
            assert result==dict(conversionCases=65536,shiftCases=1536,controlRejections=8,gameplay=False)
            receipt['checks'].append(dict(optimization=level,**result))
        sdk=run(['xcrun','--sdk','iphoneos','--show-sdk-path'],'sdk').strip()
        run(['xcrun','clang','-std=c11','-O2','-Wall','-Wextra','-Werror','-target','arm64-apple-ios18.0',
             '-isysroot',sdk,'-I',ROOT/'jsnow/Windows','-I',out,'-c',ROOT/'Tests/PreparedPackedFloatIntChecks.c',
             '-o',out/'forms-arm64.o'],'arm64')
        cc=ROOT/'ThirdParty/downloads/llvm-mingw-20260421-ucrt-macos-universal/bin/x86_64-w64-mingw32-clang'
        owned=out/'packed-owned.exe'
        run([cc,'-nostdlib','-Wl,--entry,PackedMain','-Wl,--subsystem,console','-Wl,--no-insert-timestamp',
             ROOT/'Tests/Fixtures/JsnowPackedFloatInt.S','-lkernel32','-o',owned],'owned-build')
        import PreparePE
        pe=PreparePE.PE(owned.read_bytes());data=pe.read(pe.entry,20,5)
        assert data.hex()==''.join(receipt['supportedForms'])+'c3'
        p,t=PreparePE.partition_dispatch,PreparePE.translation_units
        PreparePE.partition_dispatch=lambda body,ops,base:p(body,ops,base,chunk_size=1)
        PreparePE.translation_units=lambda dec,body,meta,ops,groups:t(dec,body,meta,ops,groups,chunk_size=1)
        prepared=out/'prepared'
        try:manifest=PreparePE.prepare(owned,DECODER,prepared,partial=True,
            execution_windows=[dict(rva=pe.entry,hex=data.hex(),provenanceSHA256=sha(owned))])
        finally:PreparePE.partition_dispatch,PreparePE.translation_units=p,t
        assert all(op.get('control')!='unsupported'for op in manifest['operations'].values())
        frozen=BASE/'gta-object-reset-startup-v1/sources/jsnow/Windows'
        target=out/'core-sources/jsnow/Windows';target.mkdir(parents=True)
        for source in frozen.glob('Prepared*'):
            if source.is_file():(target/source.name).write_bytes(source.read_bytes())
        test=out/'core-sources/Tests/PreparedPackedFloatIntSessionChecks.c';test.parent.mkdir(parents=True)
        test.write_bytes((ROOT/'Tests/PreparedPackedFloatIntSessionChecks.c').read_bytes())
        units=[prepared/n for n in manifest['translationUnits']]
        for level in ('O1','O3'):
            binary=out/('core-'+level)
            run(['xcrun','clang','-std=c11','-'+level,'-g','-Wall','-Wextra','-Werror',
                 '-fsanitize=address,undefined','-fno-sanitize-recover=all','-I',target,*units,test,'-pthread','-o',binary],level+'-core-build')
            result=json.loads(run([binary],level+'-core-run'))
            assert result==dict(realCoreCases=8,generatedBudgetAndGuards=True,gameplay=False)
            receipt['coreChecks'].append(dict(optimization=level,**result))
        for i,unit in enumerate(units):
            run(['xcrun','clang','-std=c11','-O2','-Wall','-Wextra','-Werror','-target','arm64-apple-ios18.0',
                 '-isysroot',sdk,'-I',target,'-c',unit,'-o',out/('generated-arm64-'+str(i)+'.o')],'arm64-generated-'+str(i))
        receipt.update(status='EXACT_PACKED_FLOAT_INTEGER_AND_BYTE_SHIFTS_INTEL_AND_FROZEN_CORE_QUALIFIED_NOT_GAMEPLAY',
            arm64CompilationOnly=True,hostMXCSRPreserved=True,nanInfinityAndSubnormalCasesIncluded=True,
            invalidAndPrecisionStickyFlagsCompared=True)
    except BaseException as error:
        receipt['failure']=type(error).__name__+': '+str(error);raise
    finally:
        decoder.close()
        for n in names:
            target=out/'sources'/n;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes((ROOT/n).read_bytes())
        receipt['artifactSHA256']={str(p.relative_to(out)):sha(p)for p in out.rglob('*')if p.is_file()and p.name!='receipt.json'}
        receipt['finishedUTC']=datetime.now(timezone.utc).isoformat()
        (out/'receipt.json').write_text(json.dumps(receipt,indent=2)+'\n')
        with lane.open('a')as log:log.write('JSNOW PACKED FLOAT INT DONE '+receipt['status']+' lane released\n')
    print(json.dumps({k:receipt[k]for k in ('status','checks','coreChecks')}))


if __name__=='__main__':main()
