#!/usr/bin/env python3
"""Qualify bounded SM4 ICB framing and two owned GPU literal-load oracles."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import struct
import subprocess

ROOT=Path(__file__).resolve().parents[1]


def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def words(*values):return struct.pack('<'+'I'*len(values),*values)


def source_shader(name):
    source=(ROOT/'Tests/Fixtures/JitFreeWinePresentProcess.c').read_text()
    block=re.search(r'static const DWORD '+name+r'\[\]\s*=\s*\{(.*?)\n\};',source,re.S)
    assert block
    return words(*(int(v,16) for v in re.findall(r'\b0x[0-9a-fA-F]+\b',block[1])))


def chunks(raw):
    result=[]
    for index in range(struct.unpack_from('<I',raw,28)[0]):
        offset=struct.unpack_from('<I',raw,32+4*index)[0]
        kind,length=struct.unpack_from('<4sI',raw,offset)
        result.append((kind,raw[offset+8:offset+8+length]))
    return result


def pixel(instructions):
    signature=next(data for kind,data in chunks(source_shader('ps_colour_code')) if kind==b'OSGN')
    parts=[(b'ISGN',words(0,8)),(b'OSGN',signature),(b'SHDR',words(0x40,len(instructions)+2,*instructions))]
    head=bytearray(32+len(parts)*4);head[:4]=b'DXBC';struct.pack_into('<III',head,20,1,0,len(parts))
    body=bytearray()
    for index,(kind,data) in enumerate(parts):
        struct.pack_into('<I',head,32+4*index,len(head)+len(body));body+=kind+words(len(data))+data
    result=head+body;struct.pack_into('<I',result,24,len(result));return bytes(result)


def instructions(count=1,index=0):
    values=[0]*(count*4)
    values[index*4:index*4+4]=[0x3e000000,0x3e800000,0x3f000000,0x3f800000] if not index else [0x3f400000,0x3f000000,0x3e800000,0x3f800000]
    return [0x03000065,0x001020f2,0,0x1835,2+4*count,*values,
            0x05000036,0x001020f2,0,0x00109e46,index,0x0100003e]


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('compiler','reference','output'):p.add_argument('--'+name,type=Path,required=True)
    a=p.parse_args();built=json.loads((a.compiler/'receipt.json').read_bytes())
    assert built['immediateConstantCandidate']
    assert built['status']=='SEPARATE_SM40_RESOURCE_CANDIDATE_COMPILERS_BUILT_OLD_OBJECTS_RELINK_VERIFIED_NOT_RENDERED'
    for name,digest in built['sourceSHA256'].items():assert sha(ROOT/name)==digest,name
    for name,digest in built['artifactSHA256'].items():assert sha(a.compiler/name)==digest,name
    busy={'make','cmake','clang','clang++','ld','xcodebuild','swiftc','swift-frontend','owned-startup'}
    assert not any(Path(x.strip()).name in busy for x in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines())
    out=a.output.resolve();out.relative_to(ROOT/'Reports/local');out.mkdir(parents=True,exist_ok=False);out.chmod(0o700)
    names=['Scripts/check_jsnow_immediate_constants.py','jsnow/Bakery/ShaderImmediateResourceBake.cpp',
           'jsnow/Bakery/ShaderImmediateProof.mm','Tests/Fixtures/JitFreeWinePresentProcess.c',
           'ThirdParty/downloads/madeira/research/dxmt/src/airconv/dxbc_converter_cfg.cpp',
           'ThirdParty/downloads/madeira/research/dxmt/include/native/directx/d3d11.h']
    report=dict(status='INCOMPLETE',startedUTC=datetime.now(timezone.utc).isoformat(),
        compilerReceiptSHA256=sha(a.compiler/'receipt.json'),sourceSHA256={n:sha(ROOT/n) for n in names},
        commands=[],checks=[],specification='https://learn.microsoft.com/en-us/windows/win32/direct3dhlsl/dcl-immediateconstantbuffer',
        originalGameShaderExecuted=False,gameFrameProduced=False,phoneUsed=False,fpsQualified=False)
    lane=ROOT/'Reports/local/wine-pipeline.log'
    with lane.open('a') as f:f.write('\nJSNOW IMMEDIATE CONSTANTS sole compiler/Mac GPU lane '+out.name+'\n')
    def run(command,label,expected=0):
        command=list(map(str,command));report['commands'].append(command)
        process=subprocess.run(command,cwd=ROOT,capture_output=True,timeout=120)
        (out/(label+'.stdout')).write_bytes(process.stdout);(out/(label+'.stderr')).write_bytes(process.stderr)
        assert process.returncode==expected,(label,process.returncode,process.stderr.decode(errors='replace'))
        return process
    try:
        header=(a.reference/'D3D12TokenizedProgramFormat.hpp').read_bytes()
        assert hashlib.sha1(b'blob '+str(len(header)).encode()+b'\0'+header).hexdigest()=='b95145430ffca8aed30fe57fc9d27ae70908ee05'
        report['primaryHeader']=dict(repository='microsoft/DirectX-Headers',path='include/directx/D3D12TokenizedProgramFormat.hpp',
            gitBlob='b95145430ffca8aed30fe57fc9d27ae70908ee05',sha256=hashlib.sha256(header).hexdigest(),referenceOnly=True)
        (out/'vertex.dxbc').write_bytes(source_shader('vs_code'))
        for label,data in [('one',pixel(instructions())),('second',pixel(instructions(2,1))),
                           ('maximum',pixel(instructions(4096,4095)))]:
            (out/(label+'.dxbc')).write_bytes(data)
            for target in ('ios','macos'):
                destination=out/(label+'-'+target+'.metallib')
                result=run([a.compiler/('resource-bake-'+target),out/(label+'.dxbc'),destination,'0'],label+'-'+target)
                reflection=json.loads(result.stdout)
                assert reflection['profile']=='sm40-vsps-resource-icb-candidate-v1' and reflection['stage']=='pixel'
                assert reflection['constants']==reflection['arguments']==[]
                assert reflection['constantTable']==reflection['argumentTable']==0xffffffff and reflection['renderTargets']==1
                assert destination.read_bytes()[:4]==b'MTLB'
                report['checks'].append(dict(case=label,target=target,compiled=True,reflection=reflection))
        base=instructions()
        controls=[]
        for length in (0,1,2,5,7,0xffffffff):
            changed=base.copy();changed[4]=length;controls.append(('length-'+str(length),pixel(changed),2))
        for class_ in (0,1,2,4,5,0x1fffff):
            changed=base.copy();changed[3]=53|(class_<<11);controls.append(('other-class-'+str(class_),pixel(changed),3))
        controls.append(('missing-length',pixel(base[:4]),2))
        controls.append(('duplicate-buffer',pixel(base[:9]+base[3:9]+base[9:]),2))
        controls.append(('over-maximum',pixel(instructions(4097,4096)),2))
        for label,data,expected in controls:
            (out/(label+'.dxbc')).write_bytes(data)
            for target in ('ios','macos'):
                destination=out/(label+'-'+target+'.metallib')
                run([a.compiler/('resource-bake-'+target),out/(label+'.dxbc'),destination,'0'],label+'-'+target,expected)
                assert not destination.exists()
                report['checks'].append(dict(case=label,target=target,rejected=True,exit=expected))
        run([a.compiler/'resource-bake-macos',out/'vertex.dxbc',out/'vertex-macos.metallib','0'],'vertex-macos')
        proof=out/'gpu-proof'
        run(['xcrun','clang++','-std=c++17','-O1','-fobjc-arc','-Wall','-Wextra','-Werror',
             ROOT/'jsnow/Bakery/ShaderImmediateProof.mm','-framework','AppKit','-framework','Metal','-o',proof],'gpu-build')
        run([proof,out/'vertex-macos.metallib',out/'one-macos.metallib',out/'second-macos.metallib',out/'gpu.json'],'gpu')
        report['ownedGpuResult']=json.loads((out/'gpu.json').read_bytes())
        assert report['ownedGpuResult']['passed'] and len(report['ownedGpuResult']['cases'])==2
        for name,digest in report['sourceSHA256'].items():assert sha(ROOT/name)==digest,name
        report['status']='BOUNDED_SM4_IMMEDIATE_CONSTANT_TABLES_AND_TWO_OWNED_MAC_GPU_LOADS_QUALIFIED_NOT_GAMEPLAY'
    except BaseException as error:
        report['failure']=type(error).__name__+': '+str(error);raise
    finally:
        report['finishedUTC']=datetime.now(timezone.utc).isoformat()
        report['artifactSHA256']={str(f.relative_to(out)):sha(f) for f in out.rglob('*') if f.is_file() and f.name!='receipt.json'}
        (out/'receipt.json').write_text(json.dumps(report,indent=2)+'\n')
        with lane.open('a') as f:f.write('JSNOW IMMEDIATE CONSTANTS DONE '+report['status']+' lane released\n')
    print(json.dumps(dict(status=report['status'],checks=len(report['checks']),ownedGpuCases=2)))


if __name__=='__main__':main()
