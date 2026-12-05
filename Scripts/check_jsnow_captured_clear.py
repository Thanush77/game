#!/usr/bin/env python3
"""Qualify an observed integer clear leaf; no fabricated callee or API result."""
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
from plan_jsnow_observed_windows import field
from jsnow_post_stop_requests import _paired_spans,_captured
ROOT,BASE,read,sha=core.ROOT,core.BASE,core.read,core.sha


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for n in ('candidate','capture','investigation','output'):parser.add_argument('--'+n,type=Path,required=True)
    a=parser.parse_args();folder,capture,investigation,out=[getattr(a,n).resolve()for n in ('candidate','capture','investigation','output')]
    for p in (folder,capture,investigation,out):p.relative_to(BASE)
    assert not out.exists()
    recipe=read(folder/'receipt.json');core.verify_files(folder,recipe)
    analysis=read(investigation)
    assert analysis['status']=='ACTUAL_CAPTURED_FIELD_CLEAR_DECODED_NOT_PREPARED_OR_EXECUTED'
    assert analysis['captureReceiptSHA256']==recipe['captureReceiptSHA256']==sha(capture/'receipt.json')
    assert analysis['rawSHA256']==sha(capture/'reentry.stdout')
    manifest=read(folder/'prepared/manifest.json');assert sha(folder/'prepared/manifest.json')==recipe['manifestSHA256']
    selected={int(r['address'],16)-0x140000000:r for r in analysis['instructions']};order=sorted(selected)
    assert len(order)==22 and analysis['bytes']==143
    assert selected[order[0]]['bytes']=='33c0'and selected[order[-1]]['bytes']=='c3'
    stores=[]
    for index,at in enumerate(order):
        row=selected[at];d=row['decoded'];op=manifest['operations'][str(at)]
        assert op.get('control')!='unsupported'and op['bytes']==op['guardExpectedBytes']==row['bytes']
        if 0<index<len(order)-1:
            assert d['opcode']==137 and d['width']==8 and not d['registerOperand']and d['base']==1 and d['index']==-1
            assert d['reg']==0 and d['displacement']>=0 and not d['segment']and not d['locked']and not d['repeat']
            stores.append(d['displacement'])
    assert len(stores)==20 and stores==sorted(stores)
    p=capture/'reentry.stdout'
    responses=[json.loads(l)for l in (capture/'post-stop-responses.jsonl').read_text().splitlines()]
    spans=_paired_spans(dict(postStopCodeBand=field(p,'postStopCodeBand'),responses=responses))
    snapshot=analysis['snapshot'];operand=int(snapshot['registers'][1],16)
    object_bytes=_captured(spans,operand,max(stores)+8);assert len(object_bytes)==max(stores)+8
    assert _captured(spans,int(analysis['address'],16),analysis['bytes']).hex()==analysis['hex']
    groups=read(folder/'layout.json')['groups'];owners={x:g for g,items in enumerate(groups)for x in items}
    texts=[(folder/'prepared'/f'PreparedGroup-{g}.c').read_text()for g in sorted({owners[x]for x in order})]
    bodies={};functions={}
    for text in texts:
        bodies.update(sections(text))
        for name,value in core.functions(text).items():
            assert name not in functions or functions[name]==value;functions[name]=value
    for at in order:
        assert 'jn_prepared_instruction_guard_expected'in bodies[at]and'jn_prepared_budget(cpu,1)'in bodies[at]
        assert {int(v,16)for v in re.findall(r'goto prepared_([0-9a-f]+);',bodies[at])}<=set(order)
    busy={'owned-startup','clang','clang++','ld','make','cmake','xcodebuild','swiftc','swift-frontend'}
    assert not any(Path(n.strip()).name in busy for n in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines())
    lane=ROOT/'Reports/local/wine-pipeline.log';assert lane.read_text().splitlines()[-1].endswith('lane released')
    out.mkdir();frozen=BASE/'gta-object-reset-startup-v1/sources'
    headers=('jsnow/Windows/PreparedPE.h','jsnow/Windows/PreparedFloatingPoint.h','jsnow/Windows/PreparedAddressSpace.h')
    assert all(sha(frozen/n)==manifest['sourceSHA256'][n]for n in headers)
    sources=('Scripts/check_jsnow_captured_clear.py','Tests/PreparedCapturedFieldClearChecks.c',
        'Tests/PreparedInitializerNative.S','Tests/PreparedVirtualMethodNative.S',
        'Scripts/check_jsnow_constructor_batch_model.py','Scripts/compare_jsnow_stable_indexed_progress.py',
        'Scripts/prepare_jsnow_compact_state.py','Scripts/plan_jsnow_observed_windows.py','Scripts/jsnow_post_stop_requests.py')
    report=dict(status='INCOMPLETE',sourceSHA256={n:sha(ROOT/n)for n in sources},
        preparationReceiptSHA256=sha(folder/'receipt.json'),manifestSHA256=recipe['manifestSHA256'],
        captureReceiptSHA256=sha(capture/'receipt.json'),investigationSHA256=sha(investigation),
        commands=[],checks=[],instructions=len(order),stores=stores,
        exactCapturedCodeAndInputRebasedToOwnedStorage=True,originalStackReturnRebasedOnlyInFixture=True,
        actualMXCSRNotCaptured=True,fixtureMXCSRVaried=True,undefinedAFIgnoredOnlyAfterXOR=True,
        ownedGuardMemoryAndStackScaffold=True,newInstructionEmitters=False,
        wholeOtherBatchFunctionsQualified=False,wholeWindowsOracle=False,gameFrameProduced=False,phoneUsed=False)
    with lane.open('a')as log:log.write('\nJSNOW CAPTURED FIELD CLEAR sole qualification lane '+out.name+'\n')
    def run(cmd,label):
        cmd=list(map(str,cmd));report['commands'].append(cmd)
        result=subprocess.run(cmd,cwd=ROOT,capture_output=True,text=True,timeout=180)
        (out/(label+'.stdout')).write_text(result.stdout);(out/(label+'.stderr')).write_text(result.stderr)
        assert result.returncode==0,(label,result.returncode,result.stderr[-2000:])
        return result.stdout
    try:
        for name in sources+headers:
            target=out/'sources'/name;target.parent.mkdir(parents=True,exist_ok=True)
            target.write_bytes((frozen/name if name in headers else ROOT/name).read_bytes())
        array=lambda data:'{'+','.join(map(str,data))+'}'
        inputs=[f'#define START UINT64_C({int(analysis["address"],16)})',f'#define INSTRUCTIONS {len(order)}U',
            f'#define STORES {len(stores)}U','static const uint8_t original_code[]='+array(bytes.fromhex(analysis['hex']))+';',
            'static const unsigned instruction_offsets[]={'+','.join(str(x-order[0])for x in order)+'};',
            'static const unsigned store_offsets[]={'+','.join(map(str,stores))+'};',
            'static const uint64_t captured_reg[16]={'+','.join(v+'ULL'for v in snapshot['registers'])+'};',
            'static const uint8_t captured_xmm[16][16]={'+','.join(array(bytes.fromhex(v))for v in snapshot['xmm'])+'};',
            'static const unsigned captured_flags='+str(snapshot['flags'])+';',
            'static const uint8_t captured_object[]='+array(object_bytes)+';']
        (out/'CapturedFieldClearInputs.h').write_text('\n'.join(inputs)+'\n')
        prefix=next(t[:BLOCK.search(t).start()]for t in texts if BLOCK.search(t))
        wanted=set().union(*(set(re.findall(r'\b(block_prepared_[0-9a-f]+)\(',bodies[x]))for x in order))
        program=prefix+'\n'+'\n'.join(functions[n]for n in sorted(wanted))+'\n'
        program+='int captured_field_clear_execute(JNPreparedCPU *cpu){\ngoto prepared_dispatch;\nprepared_dispatch:\nif(jn_prepared_has_exited(cpu))return 1;switch(cpu->ip){\n'
        program+=''.join(f'case UINT64_C({0x140000000+x}):goto prepared_{x:x};\n'for x in order)
        program+='default:return jn_prepared_stop(cpu,JN_PREPARED_UNSUPPORTED,cpu->ip);}\n'
        program+=''.join(f'prepared_{x:x}: {{\n'+bodies[x]+'\n'for x in order)+'}\n'
        (out/'CapturedFieldClearProgram.c').write_text(program)
        for level in ('O1','O3'):
            binary=out/('clear-'+level)
            run(['xcrun','clang','-std=c11','-'+level,'-g','-mno-red-zone','-Wall','-Wextra','-Werror',
                '-fsanitize=address,undefined','-fno-sanitize-recover=all','-I',out/'sources/jsnow/Windows','-I',out,
                out/'CapturedFieldClearProgram.c',out/'sources/Tests/PreparedCapturedFieldClearChecks.c',
                out/'sources/Tests/PreparedInitializerNative.S',out/'sources/Tests/PreparedVirtualMethodNative.S','-o',binary],level+'-build')
            result=json.loads(run([binary],level+'-run'))
            assert result==dict(intelCases=8193,rejections=92,instructions=22,stores=20,definedFlagsCompared=True,gameplay=False)
            report['checks'].append(dict(optimization=level,result=result))
        assert all(sha(ROOT/n)==h for n,h in report['sourceSHA256'].items())
        report['status']='CAPTURED_FIELD_CLEAR_INTEL_DEFINED_FLAGS_MEMORY_REJECTIONS_CHECKED_NOT_GAMEPLAY'
    except BaseException as error:
        report['failure']=type(error).__name__+': '+str(error);raise
    finally:
        report['artifactSHA256']={str(p.relative_to(out)):sha(p)for p in out.rglob('*')if p.is_file()and p.name!='receipt.json'}
        (out/'receipt.json').write_text(json.dumps(report,indent=2)+'\n')
        with lane.open('a')as log:log.write('JSNOW CAPTURED FIELD CLEAR DONE '+report['status']+' lane released\n')
    print(json.dumps(dict(status=report['status'],checks=report['checks'])))


if __name__=='__main__':main()
