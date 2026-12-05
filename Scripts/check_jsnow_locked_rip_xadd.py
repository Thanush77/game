#!/usr/bin/env python3
"""Qualify original Bink's RIP-relative LOCK XADD, without running Bink."""
import argparse
from datetime import datetime,timezone
import hashlib,json,struct,subprocess,sys
from pathlib import Path
sys.dont_write_bytecode=True
ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/'Reports/local/jsnow-gta-intake-20261109'
sys.path.insert(0,str(ROOT/'jsnow/Compiler'))
from PrepareInstructions import special_instruction,SPECIAL_HELPERS
from CompileBlocks import legacy,HELPERS64
from PreparePE import prepare,PE
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--original-export-receipt',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();out=args.output.resolve();previous=args.original_export_receipt.resolve()
    if out.parent!=BASE or out.exists():raise ValueError('Fresh private intake output required')
    previous.relative_to(BASE);prior=json.loads(previous.read_bytes())
    if prior['status']!='ORIGINAL_REACHED_BINK_EXPORT_AND_ENTRY_GRAPHS_COMPILED_NOT_LINKED_INITIALIZED_OR_EXECUTED':
        raise ValueError('Original reached export graph evidence required')
    for name,digest in prior['sourceSHA256'].items():
        if sha(previous.parent/'sources'/name)!=digest:raise ValueError('Prior sources changed')
        if name!='jsnow/Compiler/PrepareInstructions.py' and sha(ROOT/name)!=digest:
            raise ValueError('Unexpected source change: '+name)
    manifest_path=previous.parent/'prepared/manifest.json'
    if sha(manifest_path)!=prior['manifestSHA256']:raise ValueError('Original graph changed')
    manifest=json.loads(manifest_path.read_bytes());original=BASE/'middleware-live-v3/Source/bink2w64.dll'
    if sha(original)!=prior['inputSHA256']:raise ValueError('Original DLL changed')
    pe=PE(original.read_bytes(),backend_imports=True,allow_exports=True,preserve_delay_import_metadata=True,
        preserve_chained_unwind_metadata=True,preserve_v2_unwind_metadata=True,preserve_xfg_fallback_metadata=True)
    actual=pe.read(0x4d3b4,8,5)
    if actual.hex()!='f00fc11d6c7c0300' or manifest['operations']['316340']['control']!='unsupported':
        raise ValueError('Exact original static atomic boundary required')
    decoder=ROOT/'Reports/local/jsnow-m6-20261105/gta-startup-v13-page-tail/decode-pe'
    if sha(decoder)!=prior['decoderSHA256']:raise ValueError('Qualified decoder changed')
    busy={'clang','clang++','make','cmake','xcodebuild','swiftc','swift-frontend','ld','owned-startup'}
    if any(Path(n.strip()).name in busy for n in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines()):
        raise ValueError('Sole build lane required')
    names=set(prior['sourceSHA256'])|{'Scripts/check_jsnow_locked_rip_xadd.py',
        'Tests/PreparedLockedRipXaddNativeOracle.c','Tests/PreparedLockedRipXaddChecks.c',
        'Tests/PreparedLockedRipXaddPEChecks.c','Tests/Fixtures/JsnowLockedRipXadd.c'}
    out.mkdir(mode=0o700)
    report=dict(status='INCOMPLETE',startedUTC=datetime.now(timezone.utc).isoformat(),
        sourceSHA256={n:sha(ROOT/n) for n in sorted(names)},decoderSHA256=sha(decoder),
        originalExportReceiptSHA256=sha(previous),originalInputSHA256=sha(original),
        originalAtomicRVA=0x4d3b4,originalAtomicBytes=actual.hex(),originalBoundaryWasStatic=True,
        commands=[],checks=[],originalDLLExecuted=False,originalGtaReplayed=False,phoneUsed=False,
        gameplayQualified=False,fps120Qualified=False,phone10PercentQualified=False,sixHourHeatQualified=False)
    lane=ROOT/'Reports/local/wine-pipeline.log'
    with lane.open('a')as f:f.write('\nJSNOW RIP LOCK XADD sole Intel/core/PE/ARM64 lane '+out.name+'\n')
    def run(command,label):
        command=list(map(str,command));report['commands'].append(command)
        result=subprocess.run(command,cwd=ROOT,capture_output=True,text=True,timeout=180)
        (out/(label+'.stdout')).write_text(result.stdout);(out/(label+'.stderr')).write_text(result.stderr)
        result.check_returncode();return result.stdout
    def decode(raw):
        result=subprocess.run([str(decoder),'--one',raw.hex()],capture_output=True,text=True,timeout=5)
        if result.returncode:return None
        op=json.loads(result.stdout)['operations'][0]
        return dict(op,bytes=raw.hex()) if op['length']==len(raw) else None
    try:
        for name in names:
            p=out/'sources'/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes((ROOT/name).read_bytes())
        mac=run(['xcrun','--sdk','macosx','--show-sdk-path'],'mac-sdk').strip()
        ios=run(['xcrun','--sdk','iphoneos','--show-sdk-path'],'ios-sdk').strip()
        flags=['-std=c11','-Wall','-Wextra','-Werror','-isysroot',mac,'-I',ROOT/'jsnow/Windows','-I',out]
        oracle=out/'intel-reference'
        run(['xcrun','clang',*flags,'-O2','-mno-red-zone',ROOT/'Tests/PreparedLockedRipXaddNativeOracle.c','-o',oracle],'intel-build')
        reference=json.loads(run([oracle],'intel-reference'));assert reference['caseCount']==len(reference['cases'])==512
        actual_op=decode(actual);assert actual_op and special_instruction(actual_op,pe.base+0x4d3b4)
        assert pe.base+0x4d3b4+8+actual_op['displacement']==pe.base+0x85028
        rejected=[]
        for raw in ['0fc11d00000000','f00fc01d00000000','f00fc1db','f0480fc11d00000000',
                    'f0660fc11d00000000','f0440fc11d00000000','f00fc10d00000000','f00fc11b','f00fc11c25ff000000']:
            op=decode(bytes.fromhex(raw));assert op is None or special_instruction(op,0x140001000) is None;rejected.append(raw)
        for prefix in ['f2','f3','67','2e','64','65']:
            raw=bytes.fromhex(prefix)+actual;op=decode(raw)
            assert op is None or special_instruction(op,pe.base+0x4d3b4) is None;rejected.append(raw.hex())
        for field,value in [('displacement',0),('reg',0),('ripRelative',False),('length',7),('locked',0),('opcode',0x1c0)]:
            changed={**actual_op,field:value};assert special_instruction(changed,pe.base+0x4d3b4) is None
            rejected.append('operand-metadata:'+field)
        assert special_instruction(actual_op,(1<<64)-1) is None
        report['rejectedEncodingAndMetadataCases']=len(rejected)+1
        helpers=legacy.HELPERS[legacy.HELPERS.index('static inline __attribute__((always_inline)) uint32_t flags32'):]
        helpers=helpers.replace('PCAotReplayState','JNPreparedCPU').replace('static inline','static inline __attribute__((unused))')
        header=helpers+HELPERS64.replace('PCAotReplayState','JNPreparedCPU')+SPECIAL_HELPERS
        valid=[0x140001004,0x140001ffc,0x70000020,0x7000fffc]
        invalid=[0,(1<<64)-1,0x140000000,0x140001005,0x140002000,0x7000fffe,0x70010000,0x72000000,0x55550000]
        for group,targets in [('valid',valid),('invalid',invalid)]:
            pcs=[]
            for i,target in enumerate(targets):
                pc=max(0,target-256);displacement=target-(pc+8)
                raw=b'\xf0\x0f\xc1\x1d'+struct.pack('<i',displacement)
                op=decode(raw);assert op
                body=special_instruction(op,pc);assert body;pcs.append(pc)
                header+='\nstatic int '+group+'_'+str(i)+'(JNPreparedCPU *cpu){\n'+'\n'.join(body)+'\nreturn 1;}\n'
            header+='static int (*const '+group+'_forms[])(JNPreparedCPU *)={'+','.join(group+'_'+str(i) for i in range(len(targets)))+'};\n'
            if group=='valid':
                header+='static const uint64_t valid_targets[]={'+','.join(hex(n)+'ULL' for n in targets)+'};\n'
                header+='static const uint64_t valid_pcs[]={'+','.join(hex(n)+'ULL' for n in pcs)+'};\n'
        header+='typedef struct {uint32_t memory,source,before_flags,after_memory,after_rbx,after_flags;}Vector;\nstatic const Vector vectors[]={\n'
        for v in reference['cases']:
            assert v['afterRbx']==v['memory'] and v['afterMemory']==(v['memory']+v['source'])&0xffffffff
            header+='{'+','.join(str(v[k])+'U' for k in ['memory','source','beforeFlags','afterMemory','afterRbx','afterFlags'])+'},\n'
        (out/'LockedRipXaddForms.inc').write_text(header+'};\n')
        sanitize=['-fsanitize=address,undefined','-fno-sanitize-recover=all']
        for level in ['O1','O3']:
            binary=out/('core-'+level)
            run(['xcrun','clang',*flags,*sanitize,'-'+level,ROOT/'Tests/PreparedLockedRipXaddChecks.c',ROOT/'jsnow/Windows/PreparedPE.c','-o',binary],level+'-core-build')
            result=json.loads(run([binary],level+'-core-check'))
            assert result['intelMatchedCpuAndMemoryCases']==2048 and result['rejectedMemoryCases']==11
            report['checks'].append(dict(optimization=level,**result))
        cc=ROOT/'ThirdParty/downloads/llvm-mingw-20260421-ucrt-macos-universal/bin/x86_64-w64-mingw32-clang'
        exe=out/'owned.exe'
        run([cc,'-O1','-nostdlib','-fno-builtin','-Wl,--entry,RipXaddMain','-Wl,--no-insert-timestamp',ROOT/'Tests/Fixtures/JsnowLockedRipXadd.c','-lkernel32','-o',exe],'owned-windows')
        prepared=out/'prepared';m=prepare(exe,decoder,prepared,backend_imports=True,partial=True)
        assert not m['unsupportedInstructions']
        matches=[rva for rva,op in m['operations'].items() if op['bytes'].startswith('f00fc11d')]
        assert len(matches)==1;report['ownedManifestSHA256']=sha(prepared/'manifest.json')
        symbols={}
        for line in run([cc.parent/'llvm-nm','-n',exe],'owned-symbols').splitlines():
            fields=line.split()
            if len(fields)==3 and fields[2]=='JsnowRipXaddValue':symbols[fields[2]]=int(fields[0],16)
        assert len(symbols)==1
        definitions=['-DRIP_XADD='+hex(PE(exe.read_bytes(),True).base+matches[0]),'-DRIP_VALUE='+hex(symbols['JsnowRipXaddValue'])]
        units=[prepared/n for n in m['translationUnits']] or [prepared/'PreparedProgram.c']
        report['ownedPEChecks']=[]
        for level in ['O1','O3']:
            binary=out/('pe-'+level)
            run(['xcrun','clang',*flags,*sanitize,'-'+level,*definitions,*units,ROOT/'Tests/PreparedLockedRipXaddPEChecks.c','-o',binary],level+'-pe-build')
            result=json.loads(run([binary],level+'-pe-check'));assert all(result.values())
            report['ownedPEChecks'].append(dict(optimization=level,**result))
        for name,source in [('core',ROOT/'Tests/PreparedLockedRipXaddChecks.c'),('prepared',units[0])]:
            run(['xcrun','clang','-std=c11','-O1','-Wall','-Wextra','-Werror','-target','arm64-apple-ios18.0','-isysroot',ios,
                 '-I',ROOT/'jsnow/Windows','-I',out,'-c',source,'-o',out/(name+'-arm64.o')],name+'-arm64')
        assert sha(original)==report['originalInputSHA256']
        assert all(sha(ROOT/n)==h for n,h in report['sourceSHA256'].items())
        report.update(status='ORIGINAL_BINK_RIP_XADD_MATCHES_INTEL_AND_GUARDED_OWNED_PE_NOT_ORIGINAL_DLL_EXECUTION',arm64CompilationOnly=True)
    except BaseException as error:
        report['failure']=type(error).__name__+': '+str(error);raise
    finally:
        report['finishedUTC']=datetime.now(timezone.utc).isoformat()
        report['artifactSHA256']={str(p.relative_to(out)):sha(p) for p in out.rglob('*') if p.is_file()}
        (out/'receipt.json').write_text(json.dumps(report,indent=2)+'\n')
        with lane.open('a')as f:f.write('JSNOW RIP LOCK XADD DONE '+report['status']+' lane released\n')
    print(json.dumps({k:report[k] for k in ['status','checks','ownedPEChecks','rejectedEncodingAndMetadataCases']}))


if __name__=='__main__':main()
