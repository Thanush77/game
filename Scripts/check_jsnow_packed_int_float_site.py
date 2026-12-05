#!/usr/bin/env python3
"""Bind the reached CVTDQ2PS site to the unchanged Intel-qualified emitter.

Only this conversion is qualified here. The remaining six captured instructions
and the original game's floating-point control state are not qualified by it.
"""
import argparse
import json
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace
sys.dont_write_bytecode=True
import check_jsnow_constructor_batch_model as core
from compare_jsnow_stable_indexed_progress import sections
from jsnow_packed_int_float import emit,install

SITE=0x14196a14d
OLD_SITE=0x140da65bf
DECODER=core.ROOT/'Reports/local/jsnow-m6-20261105/gta-startup-v13-page-tail/decode-pe'
COMPILER=core.BASE/'constructor-complete-profile-design-v1/compiler-tree/jsnow/Compiler'


def address(value):
    return int(value,0)if isinstance(value,str)else value


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in('candidate','plan','output'):parser.add_argument('--'+name,type=Path,required=True)
    args=parser.parse_args()
    folder,plan,out=[getattr(args,name).resolve()for name in('candidate','plan','output')]
    for path in(folder,plan,out):path.relative_to(core.BASE)
    assert not out.exists()
    recipe,planning=[core.read(path/'receipt.json')for path in(folder,plan)]
    core.verify_files(folder,recipe);core.verify_files(plan,planning)
    assert recipe['planningReceiptSHA256']==core.sha(plan/'receipt.json')
    ledger=core.read(plan/'code-provenance.json');rows=ledger['instructions'];snap=ledger['snapshot']
    assert ledger['schema']=='jsnow.actual-packed-conversion-site-capture/1'
    assert address(ledger['actualStop'])==address(ledger['conversionAddress'])==SITE
    assert ledger['originalMXCSRObserved']is False
    assert list(map(address,ledger['admittedPackedIntegerFloatAddresses']))==[OLD_SITE,SITE]
    assert len(rows)==7 and sum(len(bytes.fromhex(row['bytes']))for row in rows)==40
    assert address(rows[0]['address'])==SITE and rows[0]['bytes']=='0f5bc0'
    assert address(snap['ip'])==SITE and len(snap['xmm'])==16
    captured=bytes.fromhex(snap['xmm'][0]);assert captured==bytes.fromhex('186d0000000000000000000000000000')
    integers=[int.from_bytes(captured[i:i+4],'little')for i in range(0,16,4)]
    inherited=core.BASE/'packed-int-float-qualified-v2';proof=core.read(inherited/'receipt.json')
    core.verify_files(inherited,proof)
    assert proof['status']=='EXACT_PACKED_INTEGER_FLOAT_CONVERSION_MATCHES_INTEL_WITH_EXPLICIT_CONTROL_REJECTIONS_NOT_GAMEPLAY'
    assert proof['supportedBytes']=='0f5bc0'and address(proof['referenceInstructionAddress'])==OLD_SITE
    assert [check['optimization']for check in proof['checks']]==['O1','O3']
    assert all(check['stateCases']==32768 and check['controlRejections']==8 and check['intelHardwareOracle']for check in proof['checks'])
    assert all(check['realCoreCases']==5 and check['staleCodeRejected']and check['nonExecutableRejected']and
               check['unsupportedControlRejected']and check['emptyQuotaRejected']for check in proof['coreChecks'])
    assert proof['hostMxcsrNeverModifiedByEmitter']and proof['outsideAdmittedAddressUnchanged']
    assert core.sha(DECODER)==proof['decoderSHA256']
    assert all(core.sha(core.ROOT/name)==value for name,value in proof['sourceSHA256'].items())
    manifest=core.read(folder/'prepared/manifest.json')
    assert core.sha(folder/'prepared/manifest.json')==recipe['manifestSHA256']
    assert manifest['decoderSHA256']==proof['decoderSHA256']
    extension=manifest['packedIntegerFloatSiteExtension']
    assert extension['source']=='Scripts/jsnow_packed_int_float.py'
    assert extension['sourceSHA256']==core.sha(core.ROOT/extension['source'])
    assert extension['qualificationSHA256']==core.sha(inherited/'receipt.json')and extension['onlyExistingExactForm']is True
    assert list(map(address,extension['admittedAddresses']))==[OLD_SITE,SITE]
    operation=manifest['operations'][str(SITE-0x140000000)]
    assert operation.get('control')!='unsupported'and operation['bytes']==operation['guardExpectedBytes']=='0f5bc0'
    assert operation['length']==3 and operation['successors']==[SITE+3-0x140000000]
    lines=emit(operation,SITE);assert lines is not None and operation['special']==lines
    old_operation=manifest['operations'][str(OLD_SITE-0x140000000)]
    assert old_operation['special']==emit(old_operation,OLD_SITE)==lines
    groups=core.read(folder/'layout.json')['groups'];owner=next(i for i,items in enumerate(groups)if SITE-0x140000000 in items)
    unit=folder/'prepared'/f'PreparedGroup-{owner}.c'
    assert core.sha(unit)==manifest['translationUnits'][unit.name]
    body=sections(unit.read_text())[SITE-0x140000000]
    normalized=[line.strip()for line in body.splitlines()if line.strip()]
    expected=['if(!jn_prepared_budget(cpu,1))return 0;','static const uint8_t expected[]={15,91,192};',
              f'if(!jn_prepared_instruction_guard_expected(cpu,UINT64_C({SITE}),3,expected))return 0;',
              *[line.strip()for line in lines], 'if(!jn_prepared_account(cpu,1))return 0;',
              f'cpu->ip=UINT64_C({SITE+3});']
    assert normalized[:len(expected)]==expected
    assert normalized[len(expected):]in([
        f'if(cpu->ip==UINT64_C({SITE+3}))goto prepared_{SITE+3-0x140000000:x};','return 0;','}'],[
        f'if(cpu->ip==UINT64_C({SITE+3}))return 2;','return 0;','}'])
    lane=core.ROOT/'Reports/local/wine-pipeline.log';assert lane.read_text().splitlines()[-1].endswith('lane released')
    busy={'owned-startup','clang','clang++','ld','make','cmake','xcodebuild','swiftc','swift-frontend'}
    assert not any(Path(name.strip()).name in busy for name in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines())
    names=('Scripts/check_jsnow_packed_int_float_site.py','Scripts/jsnow_packed_int_float.py',
           'Tests/PreparedPackedIntFloatChecks.c','jsnow/Windows/PreparedPE.h')
    report=dict(status='INCOMPLETE',sourceSHA256={name:core.sha(core.ROOT/name)for name in names},
                preparationReceiptSHA256=core.sha(folder/'receipt.json'),planningReceiptSHA256=core.sha(plan/'receipt.json'),
                manifestSHA256=recipe['manifestSHA256'],captureReceiptSHA256=planning['captureReceiptSHA256'],
                inheritedQualificationSHA256=core.sha(inherited/'receipt.json'),decoderSHA256=core.sha(DECODER),
                currentAddress=hex(SITE),admittedAddresses=[hex(OLD_SITE),hex(SITE)],supportedBytes='0f5bc0',
                capturedXMM0=captured.hex(),capturedInputPerStickyFlagCombination=True,originalMXCSRObserved=False,
                testDefaultMaskedMXCSRDeclared=True,currentGeneratedGuardAndBodyChecked=True,
                inheritedCoreGuardChecks=proof['coreChecks'],freshCurrentSiteRuntimeSessionExecuted=False,
                wholeSevenInstructionTailQualified=False,originalGameExecuted=False,originalGamePatched=False,
                runtimeChanged=False,emitterChanged=False,phoneUsed=False,gameFrameProduced=False,
                commands=[],checks=[],scopeChecks={},rejectedEncodings=[])
    out.mkdir()
    with lane.open('a')as log:log.write('\nJSNOW PACKED INTEGER FLOAT SITE sole qualification lane '+out.name+'\n')
    decoder=None
    def run(command,label):
        cmd=list(map(str,command));report['commands'].append(cmd)
        result=subprocess.run(cmd,cwd=core.ROOT,text=True,capture_output=True,timeout=180)
        (out/(label+'.stdout')).write_text(result.stdout);(out/(label+'.stderr')).write_text(result.stderr)
        assert not result.returncode,(label,result.returncode,result.stderr[-3000:])
        return result.stdout
    try:
        for name in names:
            path=out/'sources'/name;path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes((core.ROOT/name).read_bytes())
        sys.path.insert(0,str(COMPILER));import PrepareInstructions
        assert Path(PrepareInstructions.__file__).resolve()==COMPILER/'PrepareInstructions.py'
        for name in('PrepareInstructions.py','PrepareFloatingInstructions.py','CompileBlocks.py'):
            digest=core.sha(COMPILER/name)
            assert digest==manifest['sourceSHA256']['jsnow/Compiler/'+name]
            report.setdefault('compilerSourceSHA256',{})[name]=digest
        prior=PrepareInstructions.floating_instruction
        original=SimpleNamespace(floating_instruction=prior);install(original,frozenset({OLD_SITE}))
        extended=SimpleNamespace(floating_instruction=prior);install(extended,frozenset({OLD_SITE,SITE}))
        assert original.floating_instruction(operation,OLD_SITE)==lines and original.floating_instruction(operation,SITE)is None
        for at in(OLD_SITE,SITE):assert extended.floating_instruction(operation,at)==lines
        outside=(OLD_SITE-1,OLD_SITE+1,OLD_SITE+3,SITE-1,SITE+1,SITE+3,SITE+4,0x140001000)
        for at in outside:assert extended.floating_instruction(operation,at)==prior(operation,at)is None
        report['scopeChecks']=dict(admittedSites=2,outsideAddressesRejected=len(outside),oldAdmissionUnchanged=True)
        report['decoderCommand']=[str(DECODER),'--stream']
        decoder=subprocess.Popen(report['decoderCommand'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True)
        def decode(data):
            assert 0<len(data)<=15
            decoder.stdin.write(data.hex()+'00'*(15-len(data))+'\n');decoder.stdin.flush()
            decoded=json.loads(decoder.stdout.readline())
            if not decoded.get('operations'):return None
            op=decoded['operations'][0]
            return dict(op,bytes=data.hex())if op['length']==len(data)else None
        decoded=decode(bytes.fromhex('0f5bc0'));assert decoded and emit(decoded,SITE)==lines
        for encoded in proof['rejectedEncodings']:
            other=decode(bytes.fromhex(encoded));assert other is None or emit(other,SITE)is None
            if other is not None:
                for at in(OLD_SITE,SITE):assert extended.floating_instruction(other,at)==prior(other,at)
            report['rejectedEncodings'].append(encoded)
        assert len(report['rejectedEncodings'])==76
        for encoded in('f30f59c1','f30f2ac0','f20f2ac0','0f58c1','0f2ec1'):
            other=decode(bytes.fromhex(encoded));assert other and prior(other,SITE)
            for at in(OLD_SITE,SITE,*outside):assert extended.floating_instruction(other,at)==prior(other,at)
        report['scopeChecks']['unchangedPriorForms']=5
        decoder.stdin.close();decoder.wait(timeout=10);assert decoder.returncode==0;decoder=None
        (out/'PackedIntFloatForm.inc').write_text('static int packed_int_float(JNPreparedCPU *cpu){\n'+'\n'.join(lines)+'\nreturn 1;}\n')
        test=(core.ROOT/'Tests/PreparedPackedIntFloatChecks.c').read_text()
        seed='UINT64_C(0x140da65bf)';assert test.count(seed)==2
        test=test.replace(seed,'UINT64_C('+hex(SITE)+')')
        needle='        memcpy(cpu.xmm[0],input,16);cpu.flags=(uint32_t)random_word(&seed);'
        assert test.count(needle)==1
        injection='        if(n==511) { const uint32_t captured[4]={'+','.join(hex(value)+'U'for value in integers)+'};memcpy(input,captured,16); }\n'
        test=test.replace(needle,injection+needle)
        adapted=out/'PreparedPackedIntFloatSiteChecks.c';adapted.write_text(test)
        report['testAdapter']=dict(ipSeedsChanged=2,randomCase511ReplacedWithCapturedOperand=True,
                                  capturedInputCases=64,rootTestSourceEdited=False)
        expected_result=dict(stateCases=32768,controlRejections=8,allFourLanes=True,
                             allStickyFlagCombinations=64,hostMxcsrUnchanged=True,intelHardwareOracle=True,gameplay=False)
        for level in('O1','O3'):
            binary=out/level
            run(['xcrun','clang','-std=c11','-'+level,'-g','-mno-red-zone','-Wall','-Wextra','-Werror',
                 '-fsanitize=address,undefined','-fno-sanitize-recover=all',
                 '-I',out/'sources/jsnow/Windows','-I',out,adapted,'-o',binary],level+'-build')
            result=json.loads(run([binary],level+'-run'));assert result==expected_result
            report['checks'].append(dict(optimization=level,**result,capturedInputCases=64))
        assert all(core.sha(core.ROOT/name)==value for name,value in report['sourceSHA256'].items())
        assert core.sha(inherited/'receipt.json')==report['inheritedQualificationSHA256']
        report['status']='EXACT_REACHED_PACKED_INTEGER_FLOAT_SITE_MATCHES_QUALIFIED_EMITTER_NOT_GAMEPLAY'
    except BaseException as error:report['failure']=type(error).__name__+': '+str(error);raise
    finally:
        if decoder is not None:
            decoder.stdin.close();decoder.wait(timeout=10)
        report['artifactSHA256']={str(path.relative_to(out)):core.sha(path)for path in out.rglob('*')if path.is_file()and path.name!='receipt.json'}
        (out/'receipt.json').write_text(json.dumps(report,indent=2)+'\n')
        with lane.open('a')as log:log.write('JSNOW PACKED INTEGER FLOAT SITE DONE '+report['status']+' lane released\n')
    print(json.dumps(dict(status=report['status'],checks=report['checks'],scopeChecks=report['scopeChecks'])))


if __name__=='__main__':main()
