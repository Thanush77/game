#!/usr/bin/env python3
"""Bind original static geometry to original material parameter bits; no draw."""
import argparse
from dataclasses import asdict, replace
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import struct
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'jsnow/Bakery'))
from rpf_archive import Archive, Resource, verified_source
from rpf_drawable import meshes, SYSTEM
from rpf_material import materials
from check_jsnow_original_meshes import fixture
from prepare_jsnow_gta_base_assets import recover_binding


def sha(data):return hashlib.sha256(data).hexdigest()


def owned_material():
    source,_,_=fixture();raw=bytearray(source.body)
    def put(at,fmt,*values):struct.pack_into('<'+fmt,raw,at,*values)
    put(1500+16,'QHH',SYSTEM+1564,1,1)
    put(1564,'Q',SYSTEM+1600)
    put(1600,'QI',SYSTEM+1800,0x1234)
    put(1616,'BBHHH',3,0,32768,96,144)
    put(1624,'I',0x5678)
    put(1632,'I',0xff01);put(1639,'B',1)
    put(1800,'BBHIQ',0,2,0,0,SYSTEM+2000)
    put(1816,'BBHIQ',1,161,0,0,SYSTEM+1848)
    put(1832,'BBHIQ',2,160,0,0,SYSTEM+1864)
    put(1848,'12f',1,2,3,4,5,6,7,8,9,10,11,12)
    put(1896,'3I',0x1111,0x2222,0x3333)
    put(2040,'Q',SYSTEM+2080)
    raw[2080:2090]=b'owned-tex\0'
    return Resource(source.entry,bytes(raw))


def serialise(value):
    if isinstance(value,bytes):return value.hex()
    if isinstance(value,dict):return {key:serialise(item) for key,item in value.items()}
    if isinstance(value,(list,tuple)):return [serialise(item) for item in value]
    return value


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('intake','meshes','reference','output'):p.add_argument('--'+name,type=Path,required=True)
    a=p.parse_args();files,intake_sha=recover_binding(a.intake)
    original=json.loads((a.meshes/'receipt.json').read_bytes())
    assert original['status']=='ACTUAL_ORIGINAL_STATIC_GTA_MESH_BUFFERS_AND_VERTEX_LAYOUTS_BOUND_NOT_RENDERED'
    assert original['intakeReceiptSHA256']==intake_sha
    for name,digest in original['sourceSHA256'].items():assert sha((ROOT/name).read_bytes())==digest,name
    for name,digest in original['artifactSHA256'].items():assert sha((a.meshes/name).read_bytes())==digest,name
    out=a.output.resolve();out.relative_to(ROOT/'Reports/local');out.mkdir(parents=True,exist_ok=False);out.chmod(0o700)
    names=['Scripts/check_jsnow_original_materials.py','jsnow/Bakery/rpf_material.py',*original['sourceSHA256']]
    report=dict(status='INCOMPLETE',startedUTC=datetime.now(timezone.utc).isoformat(),
        intakeReceiptSHA256=intake_sha,meshReceiptSHA256=sha((a.meshes/'receipt.json').read_bytes()),
        sourceSHA256={n:sha((ROOT/n).read_bytes()) for n in names},references=[],controls=[],resources=[],materials=[],bindings=[],
        referenceCodeExecuted=False,originalAssetsModified=False,parameterNamesGuessed=False,
        originalShaderParametersBoundToGpu=False,textureAssetsResolved=False,renderStatesInterpreted=False,
        gameFrameProduced=False,sceneQualified=False,phoneUsed=False,fps120Qualified=False,phone10PercentQualified=False)
    try:
        for name,blob in [('Drawable.cs','7014ddecbc6ae3db146862a1347135b5643c6908'),('Texture.cs','36c558ee9d2132ed5473e3b3f3801db75de78121')]:
            data=(a.reference/name).read_bytes()
            assert hashlib.sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest()==blob,name
            report['references'].append(dict(file=name,gitBlob=blob,sha256=sha(data),
                repository='dexyfex/CodeWalker',commit='485d56bec00262ed7fa472261cce7bbc6202b96e'))
        good=owned_material();got,=materials(good,SYSTEM+1500)
        assert got.shader_hash==0x1234 and got.preset_hash==0x5678 and got.render_bucket_mask==0xff01
        assert [x.name_hash for x in got.parameters]==[0x1111,0x2222,0x3333]
        assert got.parameters[0].texture_name=='owned-tex' and not got.parameters[0].texture_is_null
        assert got.parameters[1].vector_bits==struct.pack('<4f',1,2,3,4)
        assert got.parameters[2].vector_bits==struct.pack('<8f',5,6,7,8,9,10,11,12)
        report['controls'].append('independent original hashes, texture name and exact vector/array bits')
        def mutate(at,fmt,*values):
            changed=bytearray(good.body);struct.pack_into('<'+fmt,changed,at,*values)
            return Resource(good.entry,bytes(changed))
        for label,at,fmt,values in [
                ('group count overflow',1524,'H',(4097,)),('shader pointer outside resource',1564,'Q',(SYSTEM+4090,)),
                ('parameter table outside resource',1600,'Q',(SYSTEM+4090,)),('parameter size mismatch',1620,'H',(95,)),
                ('parameter data size mismatch',1622,'H',(143,)),('texture count mismatch',1639,'B',(2,)),
                ('array length mismatch',1832,'B',(255,)),('vector pointer alias mismatch',1824,'Q',(SYSTEM+1852,)),
                ('duplicate parameter hash',1900,'I',(0x1111,)),('nonfinite vector',1848,'f',(float('nan'),)),
                ('texture object crosses segment',1808,'Q',(SYSTEM+4090,)),('texture name pointer missing',2040,'Q',(0,)),
                ('texture name contains path',2080,'I',(0x2f616161,))]:
            try:materials(mutate(at,fmt,*values),SYSTEM+1500)
            except ValueError as error:report['controls'].append(dict(rejected=label,reason=str(error)))
            else:raise AssertionError('Invalid material admitted: '+label)
        null=materials(mutate(1808,'Q',0),SYSTEM+1500)[0].parameters[0]
        assert null.texture_is_null and null.texture_name is None and null.vector_bits==b''
        report['controls'].append('null texture preserved as null without invented default')
        expanded=bytearray(65536+4096);expanded[:4096]=good.body[:4096]
        struct.pack_into('<QHH',expanded,1516,SYSTEM+4096,4096,4096)
        struct.pack_into('<'+'Q'*4096,expanded,4096,*([SYSTEM+1600]*4096))
        # Three parameters per alias never reaches the16,384 limit; five
        # parameters per valid repeated shader does. Both paths are checked.
        aliased=Resource(replace(good.entry,system_flags=0xa0020003),bytes(expanded))
        assert len(materials(aliased,SYSTEM+1500))==4096
        report['controls'].append('bounded4096 material aliases retain original values')
        struct.pack_into('<BBHHH',expanded,1616,5,0,32768,144,208)
        struct.pack_into('<B',expanded,1639,1)
        # Five valid descriptors, four inline vectors, five unique hashes.
        for index in range(5):
            vector=index>0
            struct.pack_into('<BBHIQ',expanded,1800+16*index,int(vector),0,0,0,
                             SYSTEM+(1880+16*(index-1) if vector else 2000))
        struct.pack_into('<16f',expanded,1880,*range(1,17))
        struct.pack_into('<5I',expanded,1944,1,2,3,4,5)
        try:materials(Resource(aliased.entry,bytes(expanded)),SYSTEM+1500)
        except ValueError as error:
            assert str(error)=='material-total-parameter-bound'
            report['controls'].append('aliased material parameter amplification rejects before output bound')
        else:raise AssertionError('Unbounded material parameter amplification admitted')
        archive_file=next(f for f in files if f['path']=='x64a.rpf')
        with verified_source(a.intake/'Source',archive_file) as rd:
            archive=Archive(rd,archive_file['bytes'],name=archive_file['path']).inspect()
            for resource_row in original['resources']:
                resource=archive.resource(next(e for e in archive.entries if e.path==resource_row['path']))
                assert sha(resource.body)==resource_row['resourceBodySHA256']
                geometry=meshes(resource);groups={m.shader_group_address for m in geometry}
                by_group={}
                row=dict(resource=resource_row['path'],resourceBodySHA256=sha(resource.body),groups=len(groups))
                report['resources'].append(row)
                for group in sorted(groups):
                    parsed=materials(resource,group);by_group[group]=parsed
                    for material in parsed:
                        report['materials'].append(dict(resource=resource_row['path'],**serialise(asdict(material))))
                for mesh in geometry:
                    previous=next(m for m in original['meshes'] if m['resource']==resource_row['path'] and m['geometry_address']==mesh.geometry_address)
                    assert sha(mesh.vertices)==previous['vertexSHA256'] and sha(mesh.indices)==previous['indexSHA256']
                    assert mesh.shader_index<len(by_group[mesh.shader_group_address])
                    material=by_group[mesh.shader_group_address][mesh.shader_index]
                    report['bindings'].append(dict(resource=resource_row['path'],drawableHash=mesh.drawable_hash,
                        geometryAddress=mesh.geometry_address,originalShaderIndex=mesh.shader_index,
                        materialAddress=material.address,shaderHash=material.shader_hash,presetHash=material.preset_hash,
                        vertexSHA256=sha(mesh.vertices),indexSHA256=sha(mesh.indices)))
                row.update(materials=sum(len(v) for v in by_group.values()),boundGeometry=len(geometry))
        assert len(report['bindings'])==len(original['meshes'])==161
        assert recover_binding(a.intake)==(files,intake_sha)
        for name,digest in report['sourceSHA256'].items():assert sha((ROOT/name).read_bytes())==digest,name
        report['status']='ACTUAL_ORIGINAL_STATIC_MESH_MATERIAL_BINDINGS_AND_EXACT_PARAMETER_BITS_VERIFIED_NOT_RENDERED'
    except BaseException as error:
        report['failure']=type(error).__name__+': '+str(error);raise
    finally:
        report['finishedUTC']=datetime.now(timezone.utc).isoformat()
        (out/'receipt.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(dict(status=report['status'],geometryBindings=len(report['bindings']),materials=len(report['materials']),
        parameters=sum(len(x['parameters']) for x in report['materials']),controls=len(report['controls']))))


if __name__=='__main__':main()
