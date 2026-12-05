#!/usr/bin/env python3
"""Compile original grass/sky stages, including resource/constant-free reflection.

Candidate only: RDEF associations do not establish dynamic game values, sampler
states, original draw calls, shader execution equivalence or a GTA frame.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'jsnow/Bakery'))
from shader_baker import library_valid


def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def read(path):return json.loads(Path(path).read_bytes())


def reflection_matches(value,layout):
    assert value['profile']=='sm40-vsps-resource-icb-candidate-v1' and value['stage']==layout['stage']
    assert not value['runtimeBindingQualified'] and not value['visualEquivalenceQualified'] and not value['productionRecipeEnabled']
    # RDEF and DXMT are separate readers of the unchanged original container.
    expected={(0 if r['type']==0 else 1 if r['type']==3 else 2,slot)
        for r in layout['resources'] for slot in range(r['slot'],r['slot']+r['count'])}
    reflected={(r['type'],r['slot']) for r in value['constants']+value['arguments']}
    assert len(reflected)==len(value['constants'])+len(value['arguments']) and reflected==expected
    masks={kind:sum(1<<slot for t,slot in expected if t==kind) for kind in (0,1,2)}
    assert value['constantSlotMask']==masks[0] and value['samplerSlotMask']==masks[1]
    assert value['srvSlotMaskLo']==masks[2]&((1<<64)-1) and value['srvSlotMaskHi']==masks[2]>>64
    assert value['uavSlotMask']==0 and value['unormMask']==0
    assert value['constantTable']==(29 if value['constants'] else 0xffffffff)
    assert value['argumentTable']==(30 if value['arguments'] else 0xffffffff)
    if layout['stage']=='pixel':
        targets=[s for s in layout['outputs'] if s['semantic'].lower()=='sv_target']
        assert targets and value['renderTargets']==sum(1<<s['index'] for s in targets)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('compiler','inputs','layouts','output'):p.add_argument('--'+name,type=Path,required=True)
    p.add_argument('--previous',type=Path,required=True)
    a=p.parse_args()
    busy={'make','cmake','clang','clang++','ld','xcodebuild','swiftc','swift-frontend','owned-startup'}
    assert not any(Path(p.strip()).name in busy for p in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines()),'Sole build/run lane occupied'
    built,original,layouts=read(a.compiler/'receipt.json'),read(a.inputs/'receipt.json'),read(a.layouts)
    assert built['status']=='SEPARATE_SM40_RESOURCE_CANDIDATE_COMPILERS_BUILT_OLD_OBJECTS_RELINK_VERIFIED_NOT_RENDERED'
    assert layouts['status']=='ACTUAL_GTA_DRAW_RDEF_LAYOUTS_AND_USED_EFFECT_CONSTANT_OFFSETS_VERIFIED_NOT_RENDERED'
    assert layouts['inputsReceiptSHA256']==sha(a.inputs/'receipt.json')
    for record in (built,original,layouts):
        for name,digest in record['sourceSHA256'].items():assert sha(ROOT/name)==digest,name
    for folder,record in ((a.compiler,built),(a.inputs,original)):
        for name,digest in record['artifactSHA256'].items():assert sha(folder/name)==digest,name
    previous=read(a.previous/'receipt.json')
    assert previous['status']=='ACTUAL_ORIGINAL_GTA_DRAW_COMPILER_BOUNDARIES_RECORDED_NOT_RENDERED'
    assert previous['inputsReceiptSHA256']==sha(a.inputs/'receipt.json')
    for name,digest in previous['sourceSHA256'].items():assert sha(ROOT/name)==digest,name
    for name,digest in previous['artifactSHA256'].items():assert sha(a.previous/name)==digest,name
    out=a.output.resolve();out.relative_to(ROOT/'Reports/local');out.mkdir(parents=True,exist_ok=False);out.chmod(0o700)
    sources=['Scripts/check_jsnow_immediate_resource_probe.py','jsnow/Bakery/shader_baker.py']
    report=dict(status='INCOMPLETE',startedUTC=datetime.now(timezone.utc).isoformat(),
        sourceSHA256={n:sha(ROOT/n) for n in sources},compilerReceiptSHA256=sha(a.compiler/'receipt.json'),
        inputsReceiptSHA256=sha(a.inputs/'receipt.json'),layoutReceiptSHA256=sha(a.layouts),commands=[],
        programs=[],controls=[],previousCandidatesReceiptSHA256=sha(a.previous/'receipt.json'),byteExactPriorLibraries=[],originalGamePatched=False,shaderGpuExecuted=False,completePipelineQualified=False,
        gameFrameProduced=False,phoneUsed=False,productionRecipeEnabled=False)
    lane=ROOT/'Reports/local/wine-pipeline.log'
    with lane.open('a') as f:f.write('\nJSNOW ORIGINAL DRAW RESOURCE CANDIDATES sole sequential LLVM lane '+out.name+'\n')
    def run(tool,source,destination,label,mask='0'):
        cmd=[str(tool.resolve()),str(source.resolve()),str(destination.resolve()),mask];report['commands'].append(cmd)
        process=subprocess.run(cmd,cwd=ROOT,capture_output=True,timeout=120)
        (out/(label+'.stdout')).write_bytes(process.stdout);(out/(label+'.stderr')).write_bytes(process.stderr)
        return process
    try:
        for target in ('ios','macos'):
            tool=a.compiler/('resource-bake-'+target);assert sha(tool)==built['binarySHA256'][tool.name]
            folder=out/target;folder.mkdir()
            for original_shader in original['programs']:
                source=a.inputs/original_shader['file'];digest=sha(source);assert digest==original_shader['sha256']
                destination=folder/(digest+'.metallib');label=target+'-'+digest
                result=run(tool,source,destination,label)
                record=dict(programSHA256=digest,stage=original_shader['stage'],target=target,compilerExit=result.returncode,
                    originalName=original_shader['name'],runtimeBindingQualified=False,visualEquivalenceQualified=False)
                if result.returncode==0:
                    reflection=json.loads(result.stdout);encoded=destination.read_bytes()
                    assert len(encoded)==reflection['bytes'] and encoded[:4]==b'MTLB' and 88<=len(encoded)<=16*1048576
                    assert reflection['target']==('ios18.0-metal3.1' if target=='ios' else 'macos14.4-metal3.1')
                    if target=='ios':library_valid(encoded)
                    layout=next(row['layout'] for row in layouts['programs'] if row['programSHA256']==digest)
                    reflection_matches(reflection,layout)
                    old_row=next(r for r in previous['programs'] if r['programSHA256']==digest and r['target']==target)
                    if old_row['compilerExit']==0:
                        assert sha(destination)==old_row['outputSHA256']
                        report['byteExactPriorLibraries'].append(target+'-'+digest)
                    record.update(status='ORIGINAL_DRAW_SHADER_COMPILED_RESOURCE_REFLECTION_MATCHES_RDEF_NOT_RENDERED',
                        reflection=reflection,outputSHA256=sha(destination),outputBytes=len(encoded))
                else:
                    assert not destination.exists()
                    record['status']='ORIGINAL_DRAW_SHADER_COMPILER_BOUNDARY_RETAINED'
                assert sha(source)==digest
                report['programs'].append(record)
                print(json.dumps({k:record[k] for k in ('target','originalName','compilerExit','status')}),flush=True)
        source=a.inputs/original['programs'][0]['file'];raw=source.read_bytes()
        shdr=next(struct.unpack_from('<I',raw,32+4*i)[0] for i in range(struct.unpack_from('<I',raw,28)[0])
            if raw[struct.unpack_from('<I',raw,32+4*i)[0]:][:4] in (b'SHDR',b'SHEX'))
        changed=[]
        for name,offset,value,expected in [('wrongContainerVersion',20,2,2),('wrongSize',24,len(raw)+1,2),
            ('unboundedChunks',28,65,2),('overlappingChunks',36,struct.unpack_from('<I',raw,32)[0],2),
            ('differentStage',shdr+8,0x20040,3),('laterModel',shdr+8,0x10050,3),
            ('zeroTokenLength',shdr+16,62,2),('unknownOpcode',shdr+16,0x10007ff,3),
            ('extendedOpcode',shdr+16,0x8100003e,3)]:
            data=bytearray(raw);struct.pack_into('<I',data,offset,value);changed.append((name,bytes(data),expected))
        for name,data,expected in changed:
            input=out/(name+'.dxbc');input.write_bytes(data);dest=out/(name+'.metallib')
            process=run(a.compiler/'resource-bake-ios',input,dest,name)
            assert process.returncode==expected and not dest.exists(),name
            report['controls'].append(name)
        for row in report['programs']:
            if row['compilerExit']!=0:continue
            changed=json.loads(json.dumps(row['reflection']))
            if changed['constants']:changed['constants'][0]['slot']=127
            elif changed['arguments']:changed['arguments'][0]['slot']=127
            else:changed['constantTable']=29  # A constant-free shader must not acquire a table.
            layout=next(p['layout'] for p in layouts['programs'] if p['programSHA256']==row['programSHA256'])
            try:reflection_matches(changed,layout)
            except AssertionError:report['controls'].append(row['target']+'-'+row['programSHA256']+': changed converter register rejected')
            else:raise AssertionError('Changed reflected register admitted')
        assert all(sha(ROOT/n)==digest for n,digest in report['sourceSHA256'].items())
        report['status']=('ACTUAL_ORIGINAL_GTA_DRAW_STAGES_COMPILED_AND_RESOURCE_REGISTERS_CHECKED_NOT_RENDERED'
            if all(p['compilerExit']==0 for p in report['programs']) else 'ACTUAL_ORIGINAL_GTA_DRAW_COMPILER_BOUNDARIES_RECORDED_NOT_RENDERED')
    except BaseException as error:
        report['failure']=type(error).__name__+': '+str(error);raise
    finally:
        report['finishedUTC']=datetime.now(timezone.utc).isoformat()
        report['artifactSHA256']={str(p.relative_to(out)):sha(p) for p in out.rglob('*') if p.is_file() and p.name!='receipt.json'}
        (out/'receipt.json').write_text(json.dumps(report,indent=2)+'\n')
        with lane.open('a') as f:f.write('JSNOW ORIGINAL DRAW RESOURCE CANDIDATES DONE '+report['status']+' lane released\n')
    print(json.dumps(dict(status=report['status'],programs=len(report['programs']),controls=len(report['controls']))))


if __name__=='__main__':main()
