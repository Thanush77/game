#!/usr/bin/env python3
"""Check repaired captured MOV/LEA boundaries against Intel, not GTA gameplay."""
import argparse
import json
from pathlib import Path
import re
import subprocess
import sys

sys.dont_write_bytecode=True
import check_jsnow_constructor_batch_model as core
from compare_jsnow_stable_indexed_progress import sections
from prepare_jsnow_compact_state import BLOCK
ROOT,BASE,read,sha=core.ROOT,core.BASE,core.read,core.sha


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('candidate','plan','audit','output'):parser.add_argument('--'+name,type=Path,required=True)
    args=parser.parse_args()
    folder,plan_dir,audit,out=[getattr(args,n).resolve()for n in ('candidate','plan','audit','output')]
    for p in (folder,plan_dir,audit,out):p.relative_to(BASE)
    assert not out.exists()
    recipe,plan=read(folder/'receipt.json'),read(plan_dir/'receipt.json')
    core.verify_files(folder,recipe);core.verify_files(plan_dir,plan)
    proof=read(audit)
    assert proof['priorSupportedOperationSemanticsUnchanged'] and proof['inheritedExplicitStopsPreserved']==10
    assert proof['evidenceSHA256'][str((folder/'receipt.json').relative_to(ROOT))]==sha(folder/'receipt.json')
    assert recipe['planningReceiptSHA256']==sha(plan_dir/'receipt.json') and plan['newCapturedBytes']==0
    manifest=read(folder/'prepared/manifest.json');groups=read(folder/'layout.json')['groups']
    owners={a:g for g,addresses in enumerate(groups)for a in addresses}
    selected={r['rva']:r for r in plan['repairs']};bodies={};functions={};prefix=None
    for g in sorted({owners[a]for a in selected}):
        text=(folder/'prepared'/f'PreparedGroup-{g}.c').read_text()
        bodies.update(sections(text))
        for name,value in core.functions(text).items():
            assert name not in functions or functions[name]==value
            functions[name]=value
        if prefix is None and BLOCK.search(text):prefix=text[:BLOCK.search(text).start()]
    assert prefix is not None
    rows=[]
    for a,r in sorted(selected.items()):
        op=manifest['operations'][str(a)];d=r['decoded']
        assert op.get('control')!='unsupported' and op['bytes']==op['guardExpectedBytes']==r['exactHex']
        assert op['length']==r['completeLength'] and d['opcode']in (137,139,141,198,199)
        assert not d['locked'] and not d['repeat'] and d['segment']==0
        assert 'jn_prepared_instruction_guard_expected'in bodies[a] and 'jn_prepared_budget(cpu,1)'in bodies[a]
        memory=not d['registerOperand'] and d['opcode']!=141
        rip=0x140000000+a+d['length']+d['displacement']if memory and d['ripRelative']else 0
        rows.append(dict(address=0x140000000+a,length=d['length'],bytes=r['exactHex'],
                         width=d['width'],memory_operand=int(memory),rip_memory=rip,
                         projected_accounting=int(bool(re.search(r'\bblock_prepared_[0-9a-f]+\(',bodies[a])))))
    busy={'owned-startup','clang','clang++','ld','make','cmake','xcodebuild','swiftc','swift-frontend'}
    assert not any(Path(n.strip()).name in busy for n in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines())
    lane=ROOT/'Reports/local/wine-pipeline.log';assert lane.read_text().splitlines()[-1].endswith('lane released')
    out.mkdir()
    source_names=('Scripts/check_jsnow_frontier_splits.py','Tests/PreparedCapturedSplitChecks.c',
                  'Tests/PreparedInitializerNative.S','Tests/PreparedVirtualMethodNative.S',
                  'Scripts/check_jsnow_constructor_batch_model.py','Scripts/compare_jsnow_stable_indexed_progress.py',
                  'Scripts/prepare_jsnow_compact_state.py')
    frozen=BASE/'gta-object-reset-startup-v1/sources'
    headers=('jsnow/Windows/PreparedPE.h','jsnow/Windows/PreparedFloatingPoint.h','jsnow/Windows/PreparedAddressSpace.h')
    assert all(sha(frozen/n)==manifest['sourceSHA256'][n]for n in headers)
    report=dict(status='INCOMPLETE',sourceSHA256={n:sha(ROOT/n)for n in source_names},
        preparationReceiptSHA256=sha(folder/'receipt.json'),planReceiptSHA256=sha(plan_dir/'receipt.json'),
        candidateAuditSHA256=sha(audit),commands=[],checks=[],selectedInstructions=rows,
        boundedOriginalStartupExperimentOnly=True,wholeFunctionsIndependentlyQualified=False,
        runtimeChanged=False,originalGamePatched=False,ownedGuardAndMemoryScaffold=True,
        gameFrameProduced=False,phoneUsed=False)
    with lane.open('a')as log:log.write('\nJSNOW CAPTURED SPLITS sole qualification lane '+out.name+'\n')
    def run(cmd,label):
        cmd=list(map(str,cmd));report['commands'].append(cmd)
        result=subprocess.run(cmd,cwd=ROOT,capture_output=True,text=True,timeout=180)
        (out/(label+'.stdout')).write_text(result.stdout);(out/(label+'.stderr')).write_text(result.stderr)
        assert result.returncode==0,(label,result.returncode,result.stderr[-2000:])
        return result.stdout
    try:
        for name in source_names+headers:
            target=out/'sources'/name;target.parent.mkdir(parents=True,exist_ok=True)
            target.write_bytes((frozen/name if name in headers else ROOT/name).read_bytes())
        wanted=set().union(*(set(re.findall(r'\b(block_prepared_[0-9a-f]+)\(',bodies[a]))for a in selected))
        program=prefix+'\n'+'\n'.join(functions[n]for n in sorted(wanted))+'\n'
        program+='int captured_split_execute(JNPreparedCPU *cpu){\ngoto prepared_dispatch;\nprepared_dispatch:\nswitch(cpu->ip){\n'
        program+=''.join(f'case UINT64_C({0x140000000+a}):goto prepared_{a:x};\n'for a in sorted(selected))
        program+='default:return jn_prepared_stop(cpu,JN_PREPARED_UNSUPPORTED,cpu->ip);}\n'
        for a in sorted(selected):
            body=re.sub(r'goto prepared_([0-9a-f]+);',lambda m:m[0]if int(m[1],16)in selected else'return 2;',bodies[a])
            program+=f'prepared_{a:x}: {{\n'+body+'\n'
        program+='}\n';(out/'CapturedSplitProgram.c').write_text(program)
        inputs=['#define IMAGE_BASE UINT64_C(0x140000000)',f'#define IMAGE_BYTES {manifest["imageBytes"]}U',
                'typedef struct { uint64_t address;unsigned length;uint8_t bytes[15];unsigned width,memory_operand;uint64_t rip_memory;unsigned projected_accounting;} SplitInput;',
                'static const SplitInput split_inputs[]={']
        for row in rows:
            data='{'+','.join(map(str,bytes.fromhex(row['bytes'])))+'}'
            inputs.append('{'+','.join((f'UINT64_C({row["address"]})',str(row['length']),data,str(row['width']),
                                       str(row['memory_operand']),f'UINT64_C({row["rip_memory"]})',str(row['projected_accounting'])))+'},')
        (out/'CapturedSplitInputs.h').write_text('\n'.join(inputs+['};'])+'\n')
        for level in ('O1','O3'):
            binary=out/('split-'+level)
            run(['xcrun','clang','-std=c11','-'+level,'-g','-mno-red-zone','-Wall','-Wextra','-Werror',
                 '-fsanitize=address,undefined','-fno-sanitize-recover=all','-I',out/'sources/jsnow/Windows','-I',out,
                 out/'CapturedSplitProgram.c',out/'sources/Tests/PreparedCapturedSplitChecks.c',
                 out/'sources/Tests/PreparedInitializerNative.S',out/'sources/Tests/PreparedVirtualMethodNative.S',
                 '-o',binary],level+'-build')
            result=json.loads(run([binary],level+'-run'))
            assert result==dict(splitInstructions=len(rows),intelCases=len(rows)*4096,
                rejections=len(rows)*4+sum(r['memory_operand']for r in rows),wholeCPUAndMemoryCompared=True,gameplay=False)
            report['checks'].append(dict(optimization=level,result=result))
        assert all(sha(ROOT/n)==h for n,h in report['sourceSHA256'].items())
        report['status']='REPAIRED_CAPTURED_SPLIT_INSTRUCTIONS_INTEL_STATE_MEMORY_AND_REJECTIONS_CHECKED_NOT_GAMEPLAY'
    except BaseException as error:
        report['failure']=type(error).__name__+': '+str(error);raise
    finally:
        report['artifactSHA256']={str(p.relative_to(out)):sha(p)for p in out.rglob('*')if p.is_file()and p.name!='receipt.json'}
        (out/'receipt.json').write_text(json.dumps(report,indent=2)+'\n')
        with lane.open('a')as log:log.write('JSNOW CAPTURED SPLITS DONE '+report['status']+' lane released\n')
    print(json.dumps(dict(status=report['status'],checks=report['checks'])))


if __name__=='__main__':main()
