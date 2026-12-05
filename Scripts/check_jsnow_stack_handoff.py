#!/usr/bin/env python3
"""Qualify the eight actually captured handoff instructions against Intel."""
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


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for n in('candidate','plan','output'):parser.add_argument('--'+n,type=Path,required=True)
    args=parser.parse_args();folder,plan,out=[getattr(args,n).resolve()for n in('candidate','plan','output')]
    for p in(folder,plan,out):p.relative_to(core.BASE)
    assert not out.exists()
    recipe,planning=[core.read(p/'receipt.json')for p in(folder,plan)]
    core.verify_files(folder,recipe);core.verify_files(plan,planning)
    assert recipe['planningReceiptSHA256']==core.sha(plan/'receipt.json')
    ledger=core.read(plan/'code-provenance.json');rows=ledger['instructions']
    assert len(rows)==8 and ledger['actualStop']=='0x140a61df8'
    assert ledger['derivedHandoffDestination']=='0x1417f80e0' and ledger['handoffDestinationAlreadyPrepared']
    start=int(ledger['actualStop'],16);target=int(ledger['derivedHandoffDestination'],16)
    callback=int(rows[0]['address'],16)+rows[0]['decoded']['length']+rows[0]['decoded']['displacement']
    assert callback==0x14199fde0
    manifest=core.read(folder/'prepared/manifest.json');assert core.sha(folder/'prepared/manifest.json')==recipe['manifestSHA256']
    order=[int(r['address'],16)-0x140000000 for r in rows]
    for row,address in zip(rows,order,strict=True):
        op=manifest['operations'][str(address)]
        assert op.get('control')!='unsupported' and op['bytes']==op['guardExpectedBytes']==row['bytes']
    assert manifest['operations'][str(order[-1])]['control']=='indirect-jump'
    owners={a:g for g,addresses in enumerate(core.read(folder/'layout.json')['groups'])for a in addresses}
    texts=[(folder/'prepared'/f'PreparedGroup-{g}.c').read_text()for g in sorted({owners[x]for x in order})]
    bodies,functions={},{}
    for text in texts:bodies.update(sections(text));functions.update(core.functions(text))
    for address in order:
        assert 'jn_prepared_instruction_guard_expected'in bodies[address]
        assert {int(x,16)for x in re.findall(r'goto prepared_([0-9a-f]+);',bodies[address])}<=set(order)
    lane=core.ROOT/'Reports/local/wine-pipeline.log';assert lane.read_text().splitlines()[-1].endswith('lane released')
    busy={'owned-startup','clang','clang++','ld','make','cmake','xcodebuild','swiftc','swift-frontend'}
    assert not any(Path(n.strip()).name in busy for n in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines())
    sources=('Scripts/check_jsnow_stack_handoff.py','Tests/PreparedCapturedStackHandoffChecks.c',
             'Tests/PreparedInitializerNative.S','Tests/PreparedVirtualMethodNative.S')
    report=dict(status='INCOMPLETE',sourceSHA256={n:core.sha(core.ROOT/n)for n in sources},
                preparationReceiptSHA256=core.sha(folder/'receipt.json'),planningReceiptSHA256=core.sha(plan/'receipt.json'),
                manifestSHA256=recipe['manifestSHA256'],captureReceiptSHA256=planning['captureReceiptSHA256'],
                commands=[],checks=[],ownedGuardMemoryAndTargetAdmissionScaffold=True,
                originalGamePatched=False,wholeDestinationBehaviorQualified=False,
                gameFrameProduced=False,phoneUsed=False)
    out.mkdir()
    with lane.open('a')as log:log.write('\nJSNOW STACK HANDOFF sole qualification lane '+out.name+'\n')
    def run(command,label):
        cmd=list(map(str,command));report['commands'].append(cmd)
        result=subprocess.run(cmd,cwd=core.ROOT,text=True,capture_output=True,timeout=180)
        (out/(label+'.stdout')).write_text(result.stdout);(out/(label+'.stderr')).write_text(result.stderr)
        assert not result.returncode,(label,result.returncode,result.stderr[-2500:])
        return result.stdout
    try:
        frozen=core.BASE/'gta-object-reset-startup-v1/sources'
        for name in sources+('jsnow/Windows/PreparedPE.h','jsnow/Windows/PreparedFloatingPoint.h','jsnow/Windows/PreparedAddressSpace.h'):
            origin=(frozen if name.startswith('jsnow/')else core.ROOT)/name
            if name.startswith('jsnow/'):assert core.sha(origin)==manifest['sourceSHA256'][name]
            p=out/'sources'/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(origin.read_bytes())
        code=bytes.fromhex(''.join(r['bytes']for r in rows));array=lambda b:'{'+','.join(map(str,b))+'}'
        snap=ledger['snapshot']
        (out/'CapturedStackHandoffInputs.h').write_text('\n'.join([
            '#define HANDOFF_START '+hex(start)+'ULL','#define HANDOFF_TARGET '+hex(target)+'ULL',
            '#define HANDOFF_CALLBACK '+hex(callback)+'ULL',
            'static const uint8_t handoff_code[]='+array(code)+';',
            'static const unsigned handoff_offsets[]={'+','.join(str(int(r['address'],16)-start)for r in rows)+'};',
            'static const uint64_t handoff_pages[]={'+hex(start&~4095)+'ULL,'+hex(target&~4095)+'ULL};',
            'static const uint64_t captured_reg[]={'+','.join(v+'ULL'for v in snap['registers'])+'};',
            'static const uint8_t captured_xmm[16][16]={'+','.join(array(bytes.fromhex(v))for v in snap['xmm'])+'};',
            'static const unsigned captured_flags='+str(snap['flags'])+';'])+'\n')
        prefix=next(text[:BLOCK.search(text).start()]for text in texts if BLOCK.search(text))
        wanted=set().union(*(set(re.findall(r'\b(block_prepared_[0-9a-f]+)\(',bodies[x]))for x in order))
        program=prefix+'\n'+'\n'.join(functions[n]for n in sorted(wanted))
        program+='\nint captured_stack_handoff_execute(JNPreparedCPU *cpu){goto prepared_dispatch;\nprepared_dispatch:\n'
        program+=f'if(cpu->ip==UINT64_C({target}))return jn_prepared_stop(cpu,JN_PREPARED_UNSUPPORTED,cpu->ip);\nswitch(cpu->ip){{\n'
        program+=''.join(f'case UINT64_C({0x140000000+x}):goto prepared_{x:x};\n'for x in order)
        program+='default:return jn_prepared_stop(cpu,JN_PREPARED_UNSUPPORTED,cpu->ip);}\n'
        program+=''.join(f'prepared_{x:x}: {{\n'+bodies[x]+'\n'for x in order)+'}\n'
        (out/'CapturedStackHandoffProgram.c').write_text(program)
        for level in('O1','O3'):
            binary=out/level
            run(['xcrun','clang','-std=c11','-'+level,'-g','-mno-red-zone','-Wall','-Wextra','-Werror',
                 '-fsanitize=address,undefined','-fno-sanitize-recover=all','-I',out/'sources/jsnow/Windows','-I',out,
                 out/'CapturedStackHandoffProgram.c',out/'sources/Tests/PreparedCapturedStackHandoffChecks.c',
                 out/'sources/Tests/PreparedInitializerNative.S',out/'sources/Tests/PreparedVirtualMethodNative.S','-o',binary],level+'-build')
            result=json.loads(run([binary],level+'-run'))
            assert result==dict(instructions=8,intelCases=4097,rejections=29,destinationExecuted=False,gameplay=False)
            report['checks'].append(dict(optimization=level,result=result))
        assert all(core.sha(core.ROOT/n)==h for n,h in report['sourceSHA256'].items())
        report['status']='CAPTURED_STACK_HANDOFF_INTEL_STATE_MEMORY_REJECTIONS_CHECKED_NOT_GAMEPLAY'
    except BaseException as error:report['failure']=type(error).__name__+': '+str(error);raise
    finally:
        report['artifactSHA256']={str(p.relative_to(out)):core.sha(p)for p in out.rglob('*')if p.is_file()and p.name!='receipt.json'}
        (out/'receipt.json').write_text(json.dumps(report,indent=2)+'\n')
        with lane.open('a')as log:log.write('JSNOW STACK HANDOFF DONE '+report['status']+' lane released\n')
    print(json.dumps(dict(status=report['status'],checks=report['checks'])))


if __name__=='__main__':main()
