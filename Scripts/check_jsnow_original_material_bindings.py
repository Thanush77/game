#!/usr/bin/env python3
"""Prepare checked original material constant spans; keep dynamic draw inputs explicit."""
import argparse
import copy
from dataclasses import asdict, replace
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import struct
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'jsnow/Bakery'))
from rpf_archive import Archive, verified_source
from rpf_drawable import meshes, SYSTEM
from rpf_material import Material, Parameter, materials
from rpf_material_binding import binding_plan
from rage_fxc_effect import name_hash
from check_jsnow_original_materials import serialise
from prepare_jsnow_gta_base_assets import recover_binding


def sha(data):return hashlib.sha256(data).hexdigest()


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('intake','materials','inputs','layouts','output'):p.add_argument('--'+name,type=Path,required=True)
    a=p.parse_args();files,intake_sha=recover_binding(a.intake)
    material_proof=json.loads((a.materials/'receipt.json').read_bytes())
    inputs=json.loads((a.inputs/'receipt.json').read_bytes());layouts=json.loads((a.layouts/'receipt.json').read_bytes())
    assert material_proof['status']=='ACTUAL_ORIGINAL_STATIC_MESH_MATERIAL_BINDINGS_AND_EXACT_PARAMETER_BITS_VERIFIED_NOT_RENDERED'
    assert inputs['status']=='ACTUAL_GTA_ORIGINAL_DRAW_PROGRAM_INPUTS_BOUND_NOT_COMPILED_OR_RENDERED'
    assert layouts['status']=='ACTUAL_GTA_DRAW_RDEF_LAYOUTS_AND_USED_EFFECT_CONSTANT_OFFSETS_VERIFIED_NOT_RENDERED'
    assert material_proof['intakeReceiptSHA256']==inputs['intakeReceiptSHA256']==intake_sha
    for directory,proof in [(a.materials,material_proof),(a.inputs,inputs),(a.layouts,layouts)]:
        for name,digest in proof['sourceSHA256'].items():assert sha((ROOT/name).read_bytes())==digest,name
        for name,digest in proof.get('artifactSHA256',{}).items():assert sha((directory/name).read_bytes())==digest,name
    out=a.output.resolve();out.relative_to(ROOT/'Reports/local');out.mkdir(parents=True,exist_ok=False);out.chmod(0o700)
    names=['Scripts/check_jsnow_original_material_bindings.py','jsnow/Bakery/rpf_material_binding.py',
           'jsnow/Bakery/rage_fxc_effect.py',
           *material_proof['sourceSHA256'],*layouts['sourceSHA256']]
    report=dict(status='INCOMPLETE',startedUTC=datetime.now(timezone.utc).isoformat(),
        sourceSHA256={n:sha((ROOT/n).read_bytes()) for n in sorted(set(names))},intakeReceiptSHA256=intake_sha,
        materialReceiptSHA256=sha((a.materials/'receipt.json').read_bytes()),
        shaderInputReceiptSHA256=sha((a.inputs/'receipt.json').read_bytes()),
        shaderLayoutReceiptSHA256=sha((a.layouts/'receipt.json').read_bytes()),
        controls=[],originalShaderFamilies=[],plans=[],otherOriginalShadersRequired=[],
        originalAssetsModified=False,gameValuesInvented=False,unboundConstantBuffersZeroFilled=False,
        gpuDrawIssued=False,sceneQualified=False,phoneUsed=False,fps120Qualified=False,phone10PercentQualified=False)
    try:
        parameter=Parameter(name_hash('Tint'),1,SYSTEM+16,b'\0'*16,struct.pack('<4f',1,2,3,99),None,False)
        mat=Material(SYSTEM,0,SYSTEM+32,name_hash('owned'),0,0,0,0,b'\0'*48,(parameter,))
        definition=dict(name='Tint',type=4,count=0,buffer_name='Globals',buffer_hash=name_hash('Globals'),raw_offset=20,variant=0)
        effect=dict(fxc='shaders/owned.fxc',variableGroups=[[definition]])
        field=dict(name='Tint',startOffset=20,bytes=12,flags=2,
                   type=dict(classCode=1,scalarCode=3,rows=1,columns=3,elements=0))
        layout=dict(stage='vertex',buffers=[dict(name='Globals',slot=2,bytes=64,variables=[field,
                    dict(field,name='OriginalRuntimeCamera',startOffset=32)])],resources=[])
        plan=binding_plan(mat,effect,layout)
        assert plan['knownConstantSpans'][0]['bits']==struct.pack('<3f',1,2,3).hex()
        assert plan['knownConstantSpans'][0]['retainedVectorPaddingBits']==struct.pack('<f',99).hex()
        assert plan['requiredRuntimeConstants'][0]['name']=='OriginalRuntimeCamera'
        assert not plan['completeDrawReady'] and not plan['constantBuffersAssembled']
        report['controls'].append('owned scalar/vector span preserves padding and leaves missing runtime value explicit')
        for label in ['differentEffect','wrongOffset','wrongNumericType','wrongParameterWidth','duplicateParameter','hashCollision','outsideBuffer']:
            mm,ee,ll=mat,copy.deepcopy(effect),copy.deepcopy(layout)
            if label=='differentEffect':ee['fxc']='shaders/other.fxc'
            elif label=='wrongOffset':ee['variableGroups'][0][0]['raw_offset']+=1
            elif label=='wrongNumericType':ll['buffers'][0]['variables'][0]['type']['scalarCode']=1
            elif label=='wrongParameterWidth':mm=replace(mat,parameters=(replace(parameter,vector_count=2),))
            elif label=='duplicateParameter':mm=replace(mat,parameters=(parameter,parameter))
            elif label=='hashCollision':ee['variableGroups'][0].append(dict(definition,name='TINT'))
            else:ll['buffers'][0]['bytes']=24
            try:binding_plan(mm,ee,ll)
            except ValueError as error:report['controls'].append(dict(rejected=label,reason=str(error)))
            else:raise AssertionError('Altered material binding admitted '+label)
        hashes={m['shader_hash'] for m in material_proof['materials']}
        common=next(f for f in files if f['path']=='common.rpf')
        with verified_source(a.intake/'Source',common) as rd:
            archive=Archive(rd,common['bytes'],name=common['path']).inspect()
            for shader_hash in sorted(hashes):
                matches=[e for e in archive.entries if e.path.endswith('.fxc') and name_hash(Path(e.path).stem)==shader_hash]
                assert len(matches)==1
                report['originalShaderFamilies'].append(dict(shaderHash=shader_hash,originalPath=matches[0].path,
                    archiveSHA256=common['sha256'],encrypted=matches[0].encrypted))
            for preset_hash in sorted({m['preset_hash'] for m in material_proof['materials']} - {0}):
                matches=[e for e in archive.entries if e.path.endswith('.sps') and name_hash(Path(e.path).name)==preset_hash]
                assert len(matches)==1
                data=archive.binary(matches[0]);words=data.decode('ascii').split()
                assert len(words)==2 and words[0]=='shader'
                family=next(f for f in report['originalShaderFamilies'] if Path(f['originalPath']).stem==words[1])
                family.update(originalPresetPath=matches[0].path,presetSHA256=sha(data),presetHash=preset_hash)
        compiled={name_hash(Path(p['fxc']).stem):p for p in inputs['passes']}
        original=next(f for f in files if f['path']=='x64a.rpf')
        with verified_source(a.intake/'Source',original) as rd:
            archive=Archive(rd,original['bytes'],name=original['path']).inspect()
            for family in report['originalShaderFamilies']:
                if family['shaderHash'] not in compiled:
                    report['otherOriginalShadersRequired'].append(family)
            for path in sorted({b['resource'] for b in material_proof['bindings']}):
                resource=archive.resource(next(e for e in archive.entries if e.path==path))
                by_group={g:materials(resource,g) for g in {mesh.shader_group_address for mesh in meshes(resource)}}
                for group,rows in by_group.items():
                    for material in rows:
                        expected=next(m for m in material_proof['materials'] if m['resource']==path and m['address']==material.address)
                        assert dict(resource=path,**serialise(asdict(material)))==expected
                        if material.shader_hash not in compiled:continue
                        effect=compiled[material.shader_hash]
                        for binding in effect['bindings']:
                            stage=next(x for x in layouts['programs'] if x['programSHA256']==binding['sha256'])
                            plan=binding_plan(material,effect,stage['layout'])
                            report['plans'].append(dict(resource=path,materialAddress=material.address,
                                programSHA256=binding['sha256'],plan=plan))
        assert len(report['plans'])==128 and sum(len(x['plan']['knownConstantSpans']) for x in report['plans'])==128
        assert all(not x['plan']['completeDrawReady'] and not x['plan']['constantBuffersAssembled'] for x in report['plans'])
        assert len(report['otherOriginalShadersRequired'])==2
        report['uniqueRuntimeConstantFields']=sorted({(value['buffer'],value['name'])
            for row in report['plans'] for value in row['plan']['requiredRuntimeConstants']})
        assert recover_binding(a.intake)==(files,intake_sha)
        for name,digest in report['sourceSHA256'].items():assert sha((ROOT/name).read_bytes())==digest,name
        report['status']='ORIGINAL_STATIC_MATERIAL_SHADER_IDENTITIES_AND_KNOWN_CONSTANT_SPANS_BOUND_DYNAMIC_INPUTS_EXPLICIT_NOT_RENDERED'
    except BaseException as error:
        report['failure']=type(error).__name__+': '+str(error);raise
    finally:
        report['finishedUTC']=datetime.now(timezone.utc).isoformat()
        (out/'receipt.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(dict(status=report['status'],shaderFamilies=report['originalShaderFamilies'],
        stagePlans=len(report['plans']),knownConstantSpans=sum(len(x['plan']['knownConstantSpans']) for x in report['plans']),
        runtimeConstantRequirements=sum(len(x['plan']['requiredRuntimeConstants']) for x in report['plans']),controls=len(report['controls']))))


if __name__=='__main__':main()
