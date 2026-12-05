#!/usr/bin/env python3
"""Check material-family layouts including legitimate constant-free shader stages."""
import argparse
import copy
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import struct
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'jsnow/Bakery'))
from dxbc_layout import shader_layout


def sha(data): return hashlib.sha256(data).hexdigest()
def words(*values): return struct.pack('<'+'I'*len(values),*values)


def fixture():
    rdef=bytearray(140)
    def text(value):
        at=len(rdef); rdef.extend(value.encode()+b'\0'); return at
    label=text('Owned'); variable=text('Tint'); creator=text('Original independent fixture')
    struct.pack_into('<7I',rdef,0,1,60,1,28,0xfffe0400,0,creator)
    struct.pack_into('<8I',rdef,28,label,0,0,0,0,2,1,0)
    struct.pack_into('<6I',rdef,60,label,1,84,32,0,0)
    struct.pack_into('<6I',rdef,84,variable,16,16,2,108,124)
    struct.pack_into('<6HI',rdef,108,1,3,1,4,0,0,0)
    rdef[124:140]=bytes.fromhex('0000803f000000400000404000008040')
    sig=words(1,8,32,0,0,3,0,15)+b'POSITION\0'
    chunks=[(b'RDEF',bytes(rdef)),(b'ISGN',sig),(b'OSGN',sig),(b'SHDR',words(0x10040,3,0x100003e))]
    header=bytearray(32+4*len(chunks)); header[:4]=b'DXBC'
    struct.pack_into('<III',header,20,1,0,len(chunks))
    body=bytearray()
    for i,(kind,data) in enumerate(chunks):
        struct.pack_into('<I',header,32+4*i,len(header)+len(body)); body+=kind+words(len(data))+data
    result=header+body; struct.pack_into('<I',result,24,len(result)); return bytes(result)


def associate(layout, passed, stage):
    buffers=[b for group in passed['bufferGroups'] for b in group]
    variables=[v for group in passed['variableGroups'] for v in group]
    result=[]
    for buffer in layout['buffers']:
        candidates=[b for b in buffers if b['name']==buffer['name']]
        assert candidates and all(b['size']==buffer['bytes'] and b['slots'][stage]==buffer['slot'] for b in candidates)
        for value in buffer['variables']:
            if not value['flags']&2: continue  # retained but unused by this program
            found=[v for v in variables if v['buffer_name']==buffer['name'] and v['name']==value['name']]
            # The primary FXC reader names these two bytes Offset/Variant but
            # leaves their semantics unknown. For these checked original
            # constant variables their little-endian 16-bit value must agree
            # with the independent embedded RDEF byte offset, including >255.
            assert len(found)==1, (buffer['name'],value['name'])
            packed=found[0]['raw_offset'] | (found[0]['variant']<<8)
            assert packed==value['startOffset'], (buffer['name'],value['name'])
            result.append(dict(buffer=buffer['name'],slot=buffer['slot'],name=value['name'],
                offset=value['startOffset'],bytes=value['bytes'],type=value['type'],
                checkedPackedEffectOffset=packed,effectOffsetHighByte=found[0]['variant']))
    return result


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--inputs',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    a=parser.parse_args(); original=json.loads((a.inputs/'receipt.json').read_bytes())
    assert original['status']=='ACTUAL_GTA_ORIGINAL_DRAW_PROGRAM_INPUTS_BOUND_NOT_COMPILED_OR_RENDERED'
    for name,digest in original['sourceSHA256'].items():assert sha((ROOT/name).read_bytes())==digest,name
    for name,digest in original['artifactSHA256'].items():assert sha((a.inputs/name).read_bytes())==digest,name
    out=a.output.resolve();out.relative_to(ROOT/'Reports/local');out.mkdir(parents=True,exist_ok=False)
    sources=['Scripts/check_jsnow_material_draw_layout.py','jsnow/Bakery/dxbc_layout.py','jsnow/Bakery/rage_fxc.py',
        'ThirdParty/downloads/madeira/wine/dlls/d3dcompiler_43/reflection.c',
        'ThirdParty/downloads/madeira/wine/libs/vkd3d/libs/vkd3d-shader/hlsl_codegen.c']
    report=dict(status='INCOMPLETE',startedUTC=datetime.now(timezone.utc).isoformat(),
        sourceSHA256={n:sha((ROOT/n).read_bytes()) for n in sources},inputsReceiptSHA256=sha((a.inputs/'receipt.json').read_bytes()),
        controls=[],programs=[],constantFreePrograms=[],completePipelineQualified=False,shaderExecuted=False,gameFrameProduced=False,phoneUsed=False)
    def reject(data,label):
        try:shader_layout(data,'vertex')
        except ValueError:report['controls'].append(label)
        else:raise AssertionError('Admitted '+label)
    try:
        raw=fixture(); layout=shader_layout(raw,'vertex');b=layout['buffers'][0];v=b['variables'][0]
        assert b['name']=='Owned' and b['slot']==2 and b['bytes']==32
        assert v['name']=='Tint' and v['startOffset']==16 and v['bytes']==16 and v['defaultBits']=='0000803f000000400000404000008040'
        assert layout['inputs'][0]['semantic']=='POSITION' and layout['outputs'][0]['mask']==15
        report['controls'].append('independent buffer register, variable offset, exact default bits and signatures')
        rdef=struct.unpack_from('<I',raw,32)[0]+8
        empty=bytearray(raw)
        for at in (0,4,8,12):struct.pack_into('<I',empty,rdef+at,0)
        empty_layout=shader_layout(bytes(empty),'vertex')
        assert not empty_layout['buffers'] and not empty_layout['resources']
        assert associate(empty_layout,dict(bufferGroups=[],variableGroups=[]),0)==[]
        report['controls'].append('independent empty RDEF resource/constant tables remain empty')
        for name,at,val in [('variableOutsideBuffer',rdef+84+4,33),('unknownType',rdef+108,0xffffffff),
            ('wrongStage',rdef+16,0xffff0400),('missingName',rdef+28,len(raw)),
            ('unboundedRegisterCount',rdef+28+24,0xffffffff),('missingBufferResource',rdef+28+4,2),
            ('invalidDefaultRange',rdef+84+20,len(raw)),('signatureRegister',struct.unpack_from('<I',raw,36)[0]+8+24,32)]:
            changed=bytearray(raw);struct.pack_into('<I',changed,at,val);reject(bytes(changed),name)
        for length in range(len(raw)):
            try:shader_layout(raw[:length],'vertex')
            except ValueError:pass
            else:raise AssertionError('Admitted truncated fixture '+str(length))
        report['allTruncatedFixtureLengthsRejected']=len(raw)
        for row in original['programs']:
            data=(a.inputs/row['file']).read_bytes();assert sha(data)==row['sha256']
            layout=shader_layout(data,row['stage']);passed=next(p for p in original['passes'] if any(b['sha256']==row['sha256'] for b in p['bindings']))
            associated=associate(layout,passed,0 if row['stage']=='vertex' else 1)
            if not associated:
                assert not layout['buffers'] and not any(r['type']==0 for r in layout['resources'])
                report['constantFreePrograms'].append(dict(programSHA256=row['sha256'],name=row['name'],constantCount=0))
            if layout['buffers']:
                altered=copy.deepcopy(layout);altered['buffers'][0]['slot']=127
                try:associate(altered,passed,0 if row['stage']=='vertex' else 1)
                except AssertionError:report['controls'].append(row['sha256']+': changed constant slot rejects')
                else:raise AssertionError('Altered slot admitted')
                altered=copy.deepcopy(layout)
                used=next(v for b in altered['buffers'] for v in b['variables'] if v['flags']&2);used['startOffset']+=1
                try:associate(altered,passed,0 if row['stage']=='vertex' else 1)
                except AssertionError:report['controls'].append(row['sha256']+': changed used variable offset rejects')
                else:raise AssertionError('Altered variable admitted')
            report['programs'].append(dict(programSHA256=row['sha256'],name=row['name'],layout=layout,
                usedConstantAssociations=associated,textureValuesBound=False,samplerStatesBound=False))
        assert all(sha((ROOT/n).read_bytes())==digest for n,digest in report['sourceSHA256'].items())
        report['status']='ACTUAL_GTA_DRAW_RDEF_LAYOUTS_AND_USED_EFFECT_CONSTANT_OFFSETS_VERIFIED_NOT_RENDERED'
    except BaseException as error:
        report['failure']=type(error).__name__+': '+str(error);raise
    finally:
        report['finishedUTC']=datetime.now(timezone.utc).isoformat()
        (out/'receipt.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(dict(status=report['status'],programs=len(report['programs']),controls=len(report['controls']))))


if __name__=='__main__':main()
