#!/usr/bin/env python3
"""Root-run qualifier for exact declared RET transfer; not a GTA execution.

Runs ordinary and extended owned PE programs through the same frozen core,
plus an independent Intel exact-five-byte oracle. Original files are read only
to bind the reached requirement. The oracle observes RBP, stack/RSP delta,
arithmetic flags and its owned landing; full CPU/XMM preservation is core-only.
"""
import argparse
import copy
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import platform
import subprocess
import sys
from types import SimpleNamespace

sys.dont_write_bytecode = True
from jsnow_declared_ret_transfer import BASE as IMAGE_BASE, STUB, RET, TARGET, PRODUCER, JUMP
from jsnow_declared_ret_transfer import bind_title, digest, install, _install, return_lines
from jsnow_post_stop_requests import DECODER, DECODER_SHA256, _StreamDecoder

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT/'Reports/local/jsnow-gta-intake-20261109'
STATUS = 'EXACT_DECLARED_RET_TRANSFER_MATCHES_INTEL_AND_CORE_WITH_SITE_LOCAL_POLICY_NOT_GAMEPLAY'
OWN = ('Scripts/jsnow_declared_ret_transfer.py', 'Scripts/check_jsnow_declared_ret_transfer.py',
       'Scripts/jsnow_post_stop_requests.py',
       'Tests/PreparedDeclaredRetTransferSessionChecks.c', 'Tests/Fixtures/JsnowDeclaredRetTransfer.S',
       'Tests/PreparedDeclaredRetTransferIntel.S')
CORE_CASES = 54


def sha(path):
    with Path(path).open('rb') as stream:return hashlib.file_digest(stream, 'sha256').hexdigest()


def binding_controls(manifest, windows, raw):
    """Small explicitly owned model exercises the actual binding function.

    The separately bound complete original manifest/raw are not repeatedly
    copied or mutated. These controls do not simulate original execution.
    """
    selected = (STUB, PRODUCER, JUMP, TARGET)
    owned_m = dict(inputSHA256=manifest['inputSHA256'], returnSites=[],
                   operations={str(a-IMAGE_BASE): copy.deepcopy(manifest['operations'][str(a-IMAGE_BASE)]) for a in selected})
    ranges = [(PRODUCER, 12), (TARGET, 4)]
    owned_w = [copy.deepcopy(w) for w in windows if any(w['rva'] <= a-IMAGE_BASE and
        a-IMAGE_BASE+n <= w['rva']+len(bytes.fromhex(w['hex'])) for a,n in ranges)]
    page = [copy.deepcopy(p) for p in raw['postStopCodeBand']['pages'] if p['first']['address']=='0x140cf5000']
    owned_r = {k: copy.deepcopy(raw[k]) for k in ('status','stopAddress','stopTarget','resumeAddress',
                                                 'postStopCodeBandCPUResultAndSnapshotUnchanged')}
    owned_r['sliceSamples']=[copy.deepcopy(raw['sliceSamples'][-1])]
    owned_r['postStopCodeBand']=dict(copies=2,pages=page)
    assert bind_title(owned_m, owned_w, owned_r)
    def operation(model,address):return model[0]['operations'][str(address-IMAGE_BASE)]
    def change_window(model,address):
        for w in model[1]:
            offset=address-IMAGE_BASE-w['rva'];data=bytearray.fromhex(w['hex'])
            if 0<=offset<len(data):data[offset]^=1;w['hex']=data.hex();return
        raise AssertionError('Owned window not found')
    mutations = [
        ('input',lambda z:z[0].update(inputSHA256='0'*64)),
        ('status',lambda z:z[2].update(status=9)),
        ('resume',lambda z:z[2].update(resumeAddress=hex(STUB+1))),
        ('stop-target',lambda z:z[2].update(stopTarget=hex(STUB+1))),
        ('last-ip',lambda z:z[2]['sliceSamples'][0].update(ip=hex(STUB+1))),
        ('rbp',lambda z:z[2]['sliceSamples'][0]['registers'].__setitem__(5,hex(TARGET+1))),
        ('rsp-outside',lambda z:z[2]['sliceSamples'][0]['registers'].__setitem__(4,'0x660000000000')),
        ('stack-unreadable',lambda z:z[2]['sliceSamples'][0]['stackMemory'].update(readable=False)),
        ('placeholder',lambda z:operation(z,STUB).update(bytes='90')),
        ('placeholder-guard',lambda z:operation(z,STUB).update(guardExpectedBytes='6c')),
        ('producer-bytes',lambda z:operation(z,PRODUCER).update(bytes='488d2dbed9cffd')),
        ('producer-register',lambda z:operation(z,PRODUCER).update(reg=4)),
        ('producer-target',lambda z:operation(z,PRODUCER).update(displacement=0)),
        ('producer-successor',lambda z:operation(z,PRODUCER).update(successors=[])),
        ('producer-guard',lambda z:operation(z,PRODUCER).pop('guardExpectedBytes')),
        ('producer-window-sha',lambda z:operation(z,PRODUCER).update(codeWindowSHA256='0'*64)),
        ('producer-window-bytes',lambda z:change_window(z,PRODUCER)),
        ('jump-bytes',lambda z:operation(z,JUMP).update(bytes='e995a91ffd')),
        ('jump-target',lambda z:operation(z,JUMP).update(displacement=0)),
        ('jump-successor',lambda z:operation(z,JUMP).update(successors=[])),
        ('target-bytes',lambda z:operation(z,TARGET).update(bytes='4883ec20')),
        ('target-unsupported',lambda z:operation(z,TARGET).update(control='unsupported')),
        ('target-window-bytes',lambda z:change_window(z,TARGET)),
        ('global-return-already-present',lambda z:z[0]['returnSites'].append(TARGET)),
        ('snapshot-changed',lambda z:z[2].update(postStopCodeBandCPUResultAndSnapshotUnchanged=False)),
        ('missing-snapshot-marker',lambda z:z[2].pop('postStopCodeBandCPUResultAndSnapshotUnchanged')),
        ('pair-copies',lambda z:z[2]['postStopCodeBand'].update(copies=1)),
        ('pair-not-admitted',lambda z:z[2]['postStopCodeBand']['pages'][0].update(requestAdmitted=False)),
        ('pair-missing-admission',lambda z:z[2]['postStopCodeBand']['pages'][0].pop('requestAdmitted')),
        ('pair-unreadable',lambda z:z[2]['postStopCodeBand']['pages'][0]['first'].update(readable=False)),
        ('pair-mismatch',lambda z:z[2]['postStopCodeBand']['pages'][0]['second'].update(hex='00'*4096)),
        ('pair-absent',lambda z:z[2]['postStopCodeBand'].update(pages=[])),
        ('pair-wrong-page',lambda z:z[2]['postStopCodeBand']['pages'][0]['first'].update(address='0x140cf6000')),
    ]
    rejected=[]
    for name, mutate in mutations:
        model=copy.deepcopy((owned_m,owned_w,owned_r));mutate(model);before=copy.deepcopy(model)
        try:bind_title(*model)
        except (AssertionError, KeyError, ValueError, TypeError):pass
        else:raise AssertionError('Binding accepted damaged '+name)
        assert model==before,'Binding mutated input on rejection';rejected.append(name)
    return rejected


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--parent',type=Path,default=BASE/'gta-observed-object-constructor-code-v3')
    parser.add_argument('--capture',type=Path,default=BASE/'gta-object-constructor-startup-v4')
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();out=args.output.resolve();out.relative_to(BASE)
    assert not out.exists(),'Fresh output required'
    assert platform.machine()=='x86_64'
    vendor=subprocess.check_output(['sysctl','-n','machdep.cpu.vendor'],text=True).strip()
    translated=subprocess.run(['sysctl','-in','sysctl.proc_translated'],capture_output=True,text=True,check=False)
    assert vendor=='GenuineIntel' and translated.stdout.strip()!='1'
    lane=ROOT/'Reports/local/wine-pipeline.log'
    assert lane.read_text().splitlines()[-1].endswith('lane released')
    busy={'clang','clang++','ld','make','cmake','xcodebuild','swiftc','swift-frontend','owned-startup'}
    assert not any(Path(x.strip()).name in busy for x in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines())
    frozen=BASE/'registry-runtime-v2';runtime_file=frozen/'runtime-manifest.json'
    runtime=json.loads(runtime_file.read_text())['runtimeSHA256']
    assert all(sha(frozen/k)==v for k,v in runtime.items())
    parent=args.parent.resolve();capture=args.capture.resolve()
    parent_receipt=json.loads((parent/'receipt.json').read_text());capture_receipt=json.loads((capture/'receipt.json').read_text())
    manifest_file=parent/'prepared/manifest.json';manifest=json.loads(manifest_file.read_text())
    windows=json.loads((parent/'execution-windows.json').read_text());raw=capture_receipt['result']
    assert parent_receipt['status']=='CURRENT_CAPTURED_FRONTIERS_PRODUCTION_GRAPH_PREPARED_NOT_QUALIFIED_OR_EXECUTED'
    assert parent_receipt.get('stage') is None
    assert capture_receipt['status']=='BOUNDED_ORIGINAL_GTA_BATCH_OBSERVED_NOT_GAMEPLAY' and capture_receipt['stage']=='complete'
    assert parent_receipt['artifactSHA256']['prepared/manifest.json']==sha(manifest_file)==parent_receipt['manifestSHA256']
    assert parent_receipt['artifactSHA256']['execution-windows.json']==sha(parent/'execution-windows.json')
    raw_file=capture/'reentry.stdout'
    assert capture_receipt['artifactSHA256']['reentry.stdout']==sha(raw_file)
    assert json.loads(raw_file.read_text())==raw
    inherited_sources={}
    for receipt in (parent_receipt,capture_receipt):
        for name,value in receipt['sourceSHA256'].items():
            assert name not in inherited_sources or inherited_sources[name]==value
            assert sha(ROOT/name)==value;inherited_sources[name]=value
    assert sha(DECODER)==manifest['decoderSHA256']==DECODER_SHA256
    assert capture_receipt['preparedReceiptSHA256']==sha(parent/'receipt.json')
    assert capture_receipt['manifestSHA256']==sha(manifest_file)
    title_binding=bind_title(manifest,windows,raw)
    evidence={str(p.relative_to(ROOT)):sha(p) for p in
              (parent/'receipt.json',manifest_file,parent/'execution-windows.json',capture/'receipt.json',raw_file)}
    out.mkdir()
    report=dict(schema='jsnow.exact-declared-ret-transfer-qualification/1',status='INCOMPLETE',
        startedUTC=datetime.now(timezone.utc).isoformat(),sourceSHA256={n:sha(ROOT/n)for n in OWN},
        runtimeSHA256=runtime,runtimeManifestSHA256=sha(runtime_file),evidenceSHA256=evidence,
        inheritedSourceSHA256=inherited_sources,
        titleBinding=title_binding,titleBindingSHA256=title_binding['bindingSHA256'],
        hostOracleArchitecture=platform.machine(),hostOracleVendor=vendor,hostOracleProcessTranslated=False,
        intelOracleFields=['RBP','RSP-delta','exchanged-stack-qword','controlled-owned-landing','arithmetic-flags'],
        fullCPUOracle='actual-core fullCPU/XMM/flags/stack preservation; not a full-register Intel snapshot',
        commands=[],checks=[],coreChecks=[],originalGameExecuted=False,actualGameSiteAdmitted=False,
        instructionEffectsProvenExecuted=False,frozenRuntimeEdited=False,globalReturnSitesUnchanged=True,
        targetGuardAfterRetCommit=True,wholeWindowsBehaviorQualified=False,phoneUsed=False,gameplayQualified=False)
    decoder=None
    def run(command,name,timeout=180):
        command=list(map(str,command));report['commands'].append(command)
        with (out/(name+'.stdout')).open('w')as stdout,(out/(name+'.stderr')).open('w')as stderr:
            subprocess.run(command,cwd=ROOT,stdout=stdout,stderr=stderr,check=True,timeout=timeout)
        return (out/(name+'.stdout')).read_text()
    with lane.open('a')as log:log.write('\nJSNOW DECLARED RET TRANSFER sole qualification lane '+out.name+'\n')
    try:
        for name in OWN:
            target=out/'sources'/name;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes((ROOT/name).read_bytes())
        report['bindingRejections']=binding_controls(manifest,windows,raw)
        compiler=BASE/'constructor-complete-profile-design-v1/compiler-tree/jsnow/Compiler'
        compiler_sources={str(p.relative_to(compiler)):sha(p)for p in compiler.rglob('*.py')}
        report['compilerSourceSHA256']=compiler_sources;sys.path.insert(0,str(compiler))
        import PreparePE
        assert Path(PreparePE.__file__).resolve()==compiler/'PreparePE.py'
        report['decoderSHA256']=sha(DECODER);decoder=_StreamDecoder()
        decoded=[]
        for code in ('48872c24','c3'):
            op=decoder.one(bytes.fromhex(code)+bytes(15-len(bytes.fromhex(code))))
            assert op['length']==len(bytes.fromhex(code));decoded.append(dict(op,bytes=code))
        report['decoderBindings']=decoded
        cc=ROOT/'ThirdParty/downloads/llvm-mingw-20260421-ucrt-macos-universal/bin/x86_64-w64-mingw32-clang'
        owned=out/'declared-ret-owned.exe'
        run([cc,'-nostdlib','-Wl,--entry,DeclaredRetMain','-Wl,--subsystem,console','-Wl,--no-insert-timestamp',
             out/'sources/Tests/Fixtures/JsnowDeclaredRetTransfer.S','-lkernel32','-o',owned],'owned-pe-build')
        pe=PreparePE.PE(owned.read_bytes());entry=pe.entry;target=entry+4096;ret=pe.base+entry+4
        assert pe.read(entry,5,5).hex()=='48872c24c3'
        assert pe.read(entry+16,1,5).hex()=='c3' and pe.read(entry+32,1,5).hex()=='e8'
        assert pe.read(target,2,5).hex()=='90c3'
        provenance=sha(owned);owned_windows=[dict(rva=entry,hex=pe.read(entry,38,5).hex(),provenanceSHA256=provenance),
            dict(rva=target,hex='90c3',provenanceSHA256=provenance)]
        roots=[dict(rva=rva,provenanceSHA256=provenance)for rva in (entry+16,entry+32,target)]
        original_partition=PreparePE.partition_dispatch;original_units=PreparePE.translation_units
        PreparePE.partition_dispatch=lambda body,ops,base:original_partition(body,ops,base,chunk_size=2)
        PreparePE.translation_units=lambda declarations,body,metadata,ops,groups:original_units(declarations,body,metadata,ops,groups,chunk_size=2)
        try:
            ordinary=PreparePE.prepare(owned,DECODER,out/'ordinary',partial=True,execution_windows=owned_windows,execution_entry_roots=roots)
            _install(PreparePE,ret,pe.base+target)
            extended=PreparePE.prepare(owned,DECODER,out/'extended',partial=True,execution_windows=owned_windows,execution_entry_roots=roots)
        finally:
            PreparePE.partition_dispatch=original_partition;PreparePE.translation_units=original_units
        report['ownedDispatchGroupMaximumInstructions']=2
        assert ordinary['nativeDispatchGroups']>1 and extended['nativeDispatchGroups']==ordinary['nativeDispatchGroups']
        assert ordinary['operations']==extended['operations'] and ordinary['returnSites']==extended['returnSites']
        assert pe.base+target not in extended['returnSites'] and extended['returnSites']==[pe.base+entry+37]
        report['ownedManifestOperationsIdentical']=True
        report['ordinaryReturnSites']=extended['returnSites'];report['ownedPEInputSHA256']=provenance
        report['ordinaryManifestSHA256']=sha(out/'ordinary/manifest.json');report['extendedManifestSHA256']=sha(out/'extended/manifest.json')
        # Production installation is separately checked against actual-title
        # evidence; this call executes only its metadata/line-transform wrapper.
        fake=SimpleNamespace(partition_dispatch=lambda body,ops,base,*a,**k:body)
        install(fake,title_binding)
        op=dict(bytes='c3',length=1,control='return',successors=[],guardExpectedBytes='c3')
        label=f'prepared_{RET-IMAGE_BASE:x}: {{'
        body=[label,'    if(!jn_prepared_stack_return(cpu) || !jn_prepared_account(cpu,1))return 0;','}']
        transformed=fake.partition_dispatch(body,{RET-IMAGE_BASE:op},IMAGE_BASE)
        assert transformed==[label,*return_lines(RET,TARGET),'}'] and body[1].startswith('    if(!jn_prepared_stack_return')
        report['productionAdapterExactLineChecked']=True
        core=out/'core-sources';headers=core/'jsnow/Windows';headers.mkdir(parents=True)
        for name,value in runtime.items():
            if name.startswith('jsnow/Windows/'):
                destination=core/name;destination.parent.mkdir(parents=True,exist_ok=True);destination.write_bytes((frozen/name).read_bytes())
        test=core/'Tests/PreparedDeclaredRetTransferSessionChecks.c';test.parent.mkdir(parents=True)
        test.write_bytes((ROOT/'Tests/PreparedDeclaredRetTransferSessionChecks.c').read_bytes())
        (out/'DeclaredRetAddresses.inc').write_text('\n'.join('#define '+name+' UINT64_C('+str(value)+')'for name,value in
            [('DECLARED_STUB',pe.base+entry),('DECLARED_RET',ret),('DECLARED_OTHER',pe.base+entry+16),
             ('DECLARED_TARGET',pe.base+target),('DECLARED_ORDINARY_RETURN',pe.base+entry+37)])+'\n')
        sdk=run(['xcrun','--sdk','iphoneos','--show-sdk-path'],'sdk').strip()
        for optimization in ('O1','O3'):
            for name,compiled in [('ordinary',ordinary),('extended',extended)]:
                units=[out/name/unit for unit in (compiled['translationUnits'] or ['PreparedProgram.c'])]
                binary=out/(name+'-'+optimization)
                run(['xcrun','clang','-std=c11','-'+optimization,'-g','-Wall','-Wextra','-Werror',
                     '-fsanitize=address,undefined','-fno-sanitize-recover=all','-DDECLARED_EXPECT_EXTENSION='+str(int(name=='extended')),
                     '-I',headers,'-I',out,*units,test,out/'sources/Tests/PreparedDeclaredRetTransferIntel.S','-pthread','-o',binary],
                    name+'-'+optimization+'-build')
                result=json.loads(run([binary],name+'-'+optimization+'-run'))
                assert result['coreCases']==CORE_CASES and result['intelCases']==4096
                assert result['declaredExtension']==(name=='extended') and result['oldABIRejectionAfterXchgQualified']==(name=='ordinary')
                assert result['fullCPUAndStackCompared'] and result['ordinaryReturnsAndCoreGateDelegation'] and result['targetGuardAfterRetCommit']
                report['coreChecks'].append(dict(optimization=optimization,variant=name,**result))
            report['checks'].append(dict(optimization=optimization,intelExactStubCasesPerVariant=4096,
                ordinaryCoreCases=CORE_CASES,extendedCoreCases=CORE_CASES,globalReturnSitesUnchanged=True,targetGuardAfterRetCommit=True))
        for name,compiled in [('ordinary',ordinary),('extended',extended)]:
            units=[out/name/unit for unit in (compiled['translationUnits'] or ['PreparedProgram.c'])]
            for number,unit in enumerate([*units,test]):
                run(['xcrun','clang','-std=c11','-O2','-Wall','-Wextra','-Werror','-target','arm64-apple-ios18.0',
                     '-isysroot',sdk,'-DDECLARED_EXPECT_EXTENSION='+str(int(name=='extended')),'-I',headers,'-I',out,
                     '-c',unit,'-o',out/(name+'-arm64-'+str(number)+'.o')],name+'-arm64-'+str(number))
        assert all(sha(ROOT/name)==value for name,value in report['sourceSHA256'].items())
        assert all(sha(frozen/name)==value for name,value in runtime.items())
        assert all(sha(compiler/name)==value for name,value in compiler_sources.items())
        assert all(sha(ROOT/name)==value for name,value in inherited_sources.items())
        assert sha(DECODER)==DECODER_SHA256
        assert all(sha(ROOT/name)==value for name,value in evidence.items())
        report.update(status=STATUS,completedUTC=datetime.now(timezone.utc).isoformat(),arm64CompilationOnly=True)
    except BaseException as error:
        report['failure']=type(error).__name__+': '+str(error);raise
    finally:
        if decoder is not None:decoder.close()
        report['artifactSHA256']={str(p.relative_to(out)):sha(p)for p in sorted(out.rglob('*'))if p.is_file()and p.name!='receipt.json'}
        (out/'receipt.json').write_text(json.dumps(report,indent=2)+'\n')
        with lane.open('a')as log:log.write('JSNOW DECLARED RET TRANSFER DONE '+report['status']+' lane released\n')
    print(json.dumps(dict(status=report['status'],checks=report['checks'],coreChecks=report['coreChecks'])))


if __name__=='__main__':main()
