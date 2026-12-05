#!/usr/bin/env python3
"""Compare the captured allocation caller's prefix and declared suffix to Intel.

The original allocator never executes in this fixture. Its current GTA outcome
is unknown; separately declared suffix inputs do not supply an allocator model.
"""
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
    for name in('candidate','plan','output'):
        parser.add_argument('--'+name,type=Path,required=True)
    args=parser.parse_args()
    folder,plan,out=[getattr(args,name).resolve()for name in('candidate','plan','output')]
    for path in(folder,plan,out):path.relative_to(core.BASE)
    assert not out.exists()
    recipe,planning=[core.read(path/'receipt.json')for path in(folder,plan)]
    core.verify_files(folder,recipe);core.verify_files(plan,planning)
    assert recipe['planningReceiptSHA256']==core.sha(plan/'receipt.json')
    ledger=core.read(plan/'code-provenance.json');rows=ledger['instructions']
    assert ledger['schema']=='jsnow.actual-allocation-caller-capture/1'
    assert ledger['allocatorOutcomeObserved']is False and not ledger['calleesProvenExecuted']
    start,target,call_return,caller_return=[int(ledger[name],16)for name in
        ('actualStop','allocationCallTarget','allocationCallReturn','actualCallerReturn')]
    assert(start,target,call_return,caller_return)==(0x140954514,0x140001000,0x140954538,0x1408fafcb)
    assert len(rows)==24 and int(rows[0]['address'],16)==start and int(rows[8]['address'],16)==call_return
    code=bytes.fromhex(''.join(row['bytes']for row in rows))
    assert code.hex()==('40574883ec3048c7442420feffffff48895c2440498bf8488bdab948000000e8c8ca6aff'
        '48894424484885db7506488bd8488bf84885c07403488918488d48084885c97403488939'
        '488b5c24404883c4305fc3') and len(code)==83
    for index,row in enumerate(rows):
        address=int(row['address'],16)
        assert row['decoded']['length']==len(bytes.fromhex(row['bytes']))
        assert address==start+sum(len(bytes.fromhex(r['bytes']))for r in rows[:index])
    call=bytes.fromhex(rows[7]['bytes'])
    assert call[0]==0xe8 and int(rows[7]['address'],16)+len(call)==call_return
    assert call_return+int.from_bytes(call[1:],'little',signed=True)==target
    manifest=core.read(folder/'prepared/manifest.json')
    assert core.sha(folder/'prepared/manifest.json')==recipe['manifestSHA256']
    order=[int(row['address'],16)-0x140000000 for row in rows]
    for row,address in zip(rows,order,strict=True):
        operation=manifest['operations'][str(address)]
        assert operation.get('control')!='unsupported'
        assert operation['bytes']==operation['guardExpectedBytes']==row['bytes']
    assert manifest['operations'][str(order[7])]['control']=='call'
    assert manifest['operations'][str(order[-1])]['control']=='return'
    assert call_return in manifest['returnSites'] and caller_return in manifest['returnSites']
    assert manifest['operations'][str(target-0x140000000)].get('control')!='unsupported'
    owners={address:group for group,addresses in enumerate(core.read(folder/'layout.json')['groups'])for address in addresses}
    texts=[(folder/'prepared'/f'PreparedGroup-{group}.c').read_text()for group in sorted({owners[address]for address in order})]
    bodies,functions={},{}
    for text in texts:bodies.update(sections(text));functions.update(core.functions(text))
    exits={target-0x140000000,caller_return-0x140000000}
    for address in order:
        assert 'jn_prepared_instruction_guard_expected'in bodies[address]
        destinations={int(value,16)for value in re.findall(r'goto prepared_([0-9a-f]+);',bodies[address])}
        assert destinations<=set(order)|exits
    snap=ledger['snapshot'];stack=snap['stackMemory'];stack_bytes=bytes.fromhex(stack['hex'])
    assert snap['ip']==hex(start) and len(snap['registers'])==16 and len(snap['xmm'])==16
    assert all(len(bytes.fromhex(value))==16 for value in snap['xmm'])
    stack_address=int(stack['address'],16);rsp=int(snap['registers'][4],16)
    assert stack['readable']and len(stack_bytes)==stack['bytes']and stack_address<=rsp<=stack_address+len(stack_bytes)-8
    assert int.from_bytes(stack_bytes[rsp-stack_address:rsp-stack_address+8],'little')==caller_return
    assert int(snap['registers'][2],16)==int(snap['registers'][8],16)==0
    lane=core.ROOT/'Reports/local/wine-pipeline.log'
    assert lane.read_text().splitlines()[-1].endswith('lane released')
    busy={'owned-startup','clang','clang++','ld','make','cmake','xcodebuild','swiftc','swift-frontend'}
    assert not any(Path(name.strip()).name in busy for name in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines())
    sources=('Scripts/check_jsnow_allocation_caller.py','Tests/PreparedCapturedAllocationCallerChecks.c',
             'Tests/PreparedInitializerNative.S','Tests/PreparedVirtualMethodNative.S')
    report=dict(status='INCOMPLETE',sourceSHA256={name:core.sha(core.ROOT/name)for name in sources},
                preparationReceiptSHA256=core.sha(folder/'receipt.json'),planningReceiptSHA256=core.sha(plan/'receipt.json'),
                manifestSHA256=recipe['manifestSHA256'],captureReceiptSHA256=planning['captureReceiptSHA256'],
                commands=[],checks=[],ownedGuardMemoryAndTargetAdmissionScaffold=True,
                allocatorOutcomeObserved=False,allocatorResultsDeclared=True,unknownAllocatorExecuted=False,
                wholeAllocatorBehaviorQualified=False,originalGamePatched=False,gameFrameProduced=False,phoneUsed=False)
    out.mkdir()
    with lane.open('a')as log:log.write('\nJSNOW ALLOCATION CALLER sole qualification lane '+out.name+'\n')
    def run(command,label):
        cmd=list(map(str,command));report['commands'].append(cmd)
        result=subprocess.run(cmd,cwd=core.ROOT,text=True,capture_output=True,timeout=180)
        (out/(label+'.stdout')).write_text(result.stdout);(out/(label+'.stderr')).write_text(result.stderr)
        assert not result.returncode,(label,result.returncode,result.stderr[-3000:])
        return result.stdout
    try:
        frozen=core.BASE/'gta-object-reset-startup-v1/sources'
        for name in sources+('jsnow/Windows/PreparedPE.h','jsnow/Windows/PreparedFloatingPoint.h','jsnow/Windows/PreparedAddressSpace.h'):
            origin=(frozen if name.startswith('jsnow/')else core.ROOT)/name
            if name.startswith('jsnow/'):assert core.sha(origin)==manifest['sourceSHA256'][name]
            path=out/'sources'/name;path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(origin.read_bytes())
        array=lambda values:'{'+','.join(map(str,values))+'}'
        (out/'CapturedAllocationCallerInputs.h').write_text('\n'.join([
            '#define ALLOCATION_CALLER_START '+hex(start)+'ULL',
            '#define ALLOCATION_CALL_TARGET '+hex(target)+'ULL',
            '#define ALLOCATION_CALL_RETURN '+hex(call_return)+'ULL',
            '#define ALLOCATION_CALLER_RETURN '+hex(caller_return)+'ULL',
            '#define CAPTURED_STACK_ADDRESS '+hex(stack_address)+'ULL',
            'static const uint8_t allocation_caller_code[]='+array(code)+';',
            'static const unsigned allocation_caller_offsets[]={'+','.join(str(int(row['address'],16)-start)for row in rows)+'};',
            'static const uint8_t allocation_caller_projected[]={'+','.join('1'if 'block_prepared_'in bodies[address]else '0'for address in order)+'};',
            'static const uint64_t captured_reg[]={'+','.join(value+'ULL'for value in snap['registers'])+'};',
            'static const uint8_t captured_xmm[16][16]={'+','.join(array(bytes.fromhex(value))for value in snap['xmm'])+'};',
            'static const uint8_t captured_stack[]='+array(stack_bytes)+';',
            'static const unsigned captured_flags='+str(snap['flags'])+';'])+'\n')
        prefix=next(text[:BLOCK.search(text).start()]for text in texts if BLOCK.search(text))
        wanted=set().union(*(set(re.findall(r'\b(block_prepared_[0-9a-f]+)\(',bodies[address]))for address in order))
        program=prefix+'\n'+'\n'.join(functions[name]for name in sorted(wanted))
        program+='\nint captured_allocation_caller_execute(JNPreparedCPU *cpu){goto prepared_dispatch;\nprepared_dispatch:\nswitch(cpu->ip){\n'
        program+=''.join(f'case UINT64_C({0x140000000+address}):goto prepared_{address:x};\n'for address in order)
        program+=''.join(f'case UINT64_C({0x140000000+address}):goto prepared_{address:x};\n'for address in sorted(exits))
        program+='default:return jn_prepared_stop(cpu,JN_PREPARED_UNSUPPORTED,cpu->ip);}\n'
        program+=''.join(f'prepared_{address:x}: {{\n'+bodies[address]+'\n'for address in order)
        program+=''.join(f'prepared_{address:x}:return jn_prepared_stop(cpu,JN_PREPARED_UNSUPPORTED,cpu->ip);\n'for address in sorted(exits))+'}\n'
        (out/'CapturedAllocationCallerProgram.c').write_text(program)
        expected=dict(instructions=24,bytes=83,prefixInstructions=8,suffixInstructions=16,
                      prefixIntelCases=4097,declaredSuffixIntelCases=8193,rejections=95,nullAccessAt8Cases=2,
                      untouchedAllocationBytes=56,allocatorResultsDeclared=True,unknownAllocatorExecuted=False,
                      allocatorOutcomeObserved=False,capturedMXCSRObserved=False,gameplay=False)
        for level in('O1','O3'):
            binary=out/level
            run(['xcrun','clang','-std=c11','-'+level,'-g','-mno-red-zone','-Wall','-Wextra','-Werror',
                 '-fsanitize=address,undefined','-fno-sanitize-recover=all','-I',out/'sources/jsnow/Windows','-I',out,
                 out/'CapturedAllocationCallerProgram.c',out/'sources/Tests/PreparedCapturedAllocationCallerChecks.c',
                 out/'sources/Tests/PreparedInitializerNative.S',out/'sources/Tests/PreparedVirtualMethodNative.S','-o',binary],level+'-build')
            result=json.loads(run([binary],level+'-run'));assert result==expected,result
            report['checks'].append(dict(optimization=level,result=result))
        assert all(core.sha(core.ROOT/name)==value for name,value in report['sourceSHA256'].items())
        report['status']='CAPTURED_ALLOCATION_CALLER_INTEL_STATE_MEMORY_REJECTIONS_CHECKED_NOT_GAMEPLAY'
    except BaseException as error:report['failure']=type(error).__name__+': '+str(error);raise
    finally:
        report['artifactSHA256']={str(path.relative_to(out)):core.sha(path)for path in out.rglob('*')if path.is_file()and path.name!='receipt.json'}
        (out/'receipt.json').write_text(json.dumps(report,indent=2)+'\n')
        with lane.open('a')as log:log.write('JSNOW ALLOCATION CALLER DONE '+report['status']+' lane released\n')
    print(json.dumps(dict(status=report['status'],checks=report['checks'])))


if __name__=='__main__':main()
