#!/usr/bin/env python3
"""Qualify the captured floating prefix against Intel without executing its tails."""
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
    assert len(rows)==25 and ledger['actualStop']=='0x1417fa0c0'
    start=int(ledger['actualStop'],16);exits=[int(x,16)for x in ledger['prefixExits']]
    assert exits==[0x1417fa3b3,0x1417fa140,0x1417fa290]
    literal_page=int(ledger['literalPage'],16);literal=bytes.fromhex(ledger['literalPageHex'])
    assert literal_page==0x141ba0000 and len(literal)==4096 and literal[0x230:0x238].hex()=='000000000000e03f'
    manifest=core.read(folder/'prepared/manifest.json');assert core.sha(folder/'prepared/manifest.json')==recipe['manifestSHA256']
    order=[int(r['address'],16)-0x140000000 for r in rows]
    for row,address in zip(rows,order,strict=True):
        op=manifest['operations'][str(address)]
        assert op.get('control')!='unsupported' and op['bytes']==op['guardExpectedBytes']==row['bytes']
    terminal=manifest['operations'][str(order[-1])]
    assert terminal['opcode']==0xe9 and terminal['successors']==[exits[2]-0x140000000]
    owners={a:g for g,addresses in enumerate(core.read(folder/'layout.json')['groups'])for a in addresses}
    texts=[(folder/'prepared'/f'PreparedGroup-{g}.c').read_text()for g in sorted({owners[x]for x in order})]
    bodies,functions={},{}
    for text in texts:bodies.update(sections(text));functions.update(core.functions(text))
    for address in order:
        assert 'jn_prepared_instruction_guard_expected'in bodies[address]
        assert {int(x,16)for x in re.findall(r'goto prepared_([0-9a-f]+);',bodies[address])}<=set(order)|{x-0x140000000 for x in exits}
    lane=core.ROOT/'Reports/local/wine-pipeline.log';assert lane.read_text().splitlines()[-1].endswith('lane released')
    busy={'owned-startup','clang','clang++','ld','make','cmake','xcodebuild','swiftc','swift-frontend'}
    assert not any(Path(n.strip()).name in busy for n in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines())
    sources=('Scripts/check_jsnow_float_prefix.py','Tests/PreparedCapturedFloatPrefixChecks.c',
             'Tests/PreparedInitializerNative.S','Tests/PreparedVirtualMethodNative.S')
    report=dict(status='INCOMPLETE',sourceSHA256={n:core.sha(core.ROOT/n)for n in sources},
                preparationReceiptSHA256=core.sha(folder/'receipt.json'),planningReceiptSHA256=core.sha(plan/'receipt.json'),
                manifestSHA256=recipe['manifestSHA256'],captureReceiptSHA256=planning['captureReceiptSHA256'],
                commands=[],checks=[],ownedGuardMemoryAndTargetAdmissionScaffold=True,
                originalGamePatched=False,wholeMathRoutineBehaviorQualified=False,
                gameFrameProduced=False,phoneUsed=False)
    out.mkdir()
    with lane.open('a')as log:log.write('\nJSNOW FLOAT PREFIX sole qualification lane '+out.name+'\n')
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
        (out/'CapturedFloatPrefixInputs.h').write_text('\n'.join([
            '#define FLOAT_PREFIX_START '+hex(start)+'ULL',
            '#define FLOAT_PREFIX_CLASS_TARGET '+hex(exits[0])+'ULL',
            '#define FLOAT_PREFIX_LARGE_TARGET '+hex(exits[1])+'ULL',
            '#define FLOAT_PREFIX_TAIL_TARGET '+hex(exits[2])+'ULL',
            '#define FLOAT_PREFIX_LITERAL_PAGE '+hex(literal_page)+'ULL',
            '#define FLOAT_PREFIX_LITERAL_ADDRESS '+hex(literal_page+0x230)+'ULL',
            'static const uint8_t float_prefix_code[]='+array(code)+';',
            'static const unsigned float_prefix_offsets[]={'+','.join(str(int(r['address'],16)-start)for r in rows)+'};',
            'static const uint8_t float_prefix_projected[]={'+','.join('1'if 'block_prepared_'in bodies[x]else '0'for x in order)+'};',
            'static const uint8_t float_prefix_literal_page[]='+array(literal)+';',
            'static const uint64_t captured_reg[]={'+','.join(v+'ULL'for v in snap['registers'])+'};',
            'static const uint8_t captured_xmm[16][16]={'+','.join(array(bytes.fromhex(v))for v in snap['xmm'])+'};',
            'static const unsigned captured_flags='+str(snap['flags'])+';'])+'\n')
        prefix=next(text[:BLOCK.search(text).start()]for text in texts if BLOCK.search(text))
        wanted=set().union(*(set(re.findall(r'\b(block_prepared_[0-9a-f]+)\(',bodies[x]))for x in order))
        program=prefix+'\n'+'\n'.join(functions[n]for n in sorted(wanted))
        program+='\nint captured_float_prefix_execute(JNPreparedCPU *cpu){goto prepared_dispatch;\nprepared_dispatch:\n'
        program+='switch(cpu->ip){\n'
        program+=''.join(f'case UINT64_C({0x140000000+x}):goto prepared_{x:x};\n'for x in order)
        program+='default:return jn_prepared_stop(cpu,JN_PREPARED_UNSUPPORTED,cpu->ip); }\n'
        program+=''.join(f'prepared_{x:x}: {{\n'+bodies[x]+'\n'for x in order)
        program+=''.join(f'prepared_{x-0x140000000:x}:return jn_prepared_stop(cpu,JN_PREPARED_UNSUPPORTED,cpu->ip);\n'for x in exits)+'}\n'
        (out/'CapturedFloatPrefixProgram.c').write_text(program)
        for level in('O1','O3'):
            binary=out/level
            run(['xcrun','clang','-std=c11','-'+level,'-g','-mno-red-zone','-Wall','-Wextra','-Werror',
                 '-fsanitize=address,undefined','-fno-sanitize-recover=all','-I',out/'sources/jsnow/Windows','-I',out,
                 out/'CapturedFloatPrefixProgram.c',out/'sources/Tests/PreparedCapturedFloatPrefixChecks.c',
                 out/'sources/Tests/PreparedInitializerNative.S',out/'sources/Tests/PreparedVirtualMethodNative.S','-o',binary],level+'-build')
            result=json.loads(run([binary],level+'-run'))
            assert result==dict(instructions=25,bytes=115,intelCases=10233,rejections=109,
                                nativeExitDestinations=3,capturedMXCSRObserved=False,
                                fixtureDefaultMXCSRDeclared=True,unknownTailExecuted=False,gameplay=False)
            report['checks'].append(dict(optimization=level,result=result))
        assert all(core.sha(core.ROOT/n)==h for n,h in report['sourceSHA256'].items())
        report['status']='CAPTURED_FLOAT_PREFIX_INTEL_STATE_MEMORY_REJECTIONS_CHECKED_NOT_GAMEPLAY'
    except BaseException as error:report['failure']=type(error).__name__+': '+str(error);raise
    finally:
        report['artifactSHA256']={str(p.relative_to(out)):core.sha(p)for p in out.rglob('*')if p.is_file()and p.name!='receipt.json'}
        (out/'receipt.json').write_text(json.dumps(report,indent=2)+'\n')
        with lane.open('a')as log:log.write('JSNOW FLOAT PREFIX DONE '+report['status']+' lane released\n')
    print(json.dumps(dict(status=report['status'],checks=report['checks'])))


if __name__=='__main__':main()
