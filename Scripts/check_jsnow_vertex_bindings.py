#!/usr/bin/env python3
"""Prepare checked original interleaved mesh input recipes for original shaders."""
import argparse
import copy
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import struct
import sys

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'Reports/local/jsnow-bakery-20261110'
sys.path.insert(0, str(ROOT / 'jsnow/Bakery'))
from rpf_vertex_binding import vertex_fetch_plan
from rage_fxc_effect import name_hash
from rpf_archive import UnsupportedRPF

def sha(data): return hashlib.sha256(data).hexdigest()
def read(p): return json.loads(p.read_bytes())


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output', type=Path, required=True)
    a = p.parse_args()
    material_dir = BASE / 'original-static-materials-v2'
    material_header = read(material_dir / 'receipt.json')
    # Resolve the exact historical receipt named by the material proof,
    # rather than guessing which version directory it used.
    matches = [q.parent for q in BASE.glob('original-static-meshes-v*/receipt.json')
               if sha(q.read_bytes()) == material_header['meshReceiptSHA256']]
    assert len(matches) == 1
    mesh_dir = matches[0]
    input_dir, layout_dir = BASE / 'material-draw-inputs-v2', BASE / 'material-draw-layout-v2'
    default_input, default_layout = BASE / 'original-draw-inputs-v1', BASE / 'original-draw-layout-v2'
    meshes, materials, inputs, layouts = [read(d / 'receipt.json') for d in (mesh_dir, material_dir, input_dir, layout_dir)]
    assert meshes['status'] == 'ACTUAL_ORIGINAL_STATIC_GTA_MESH_BUFFERS_AND_VERTEX_LAYOUTS_BOUND_NOT_RENDERED'
    assert materials['status'] == 'ACTUAL_ORIGINAL_STATIC_MESH_MATERIAL_BINDINGS_AND_EXACT_PARAMETER_BITS_VERIFIED_NOT_RENDERED'
    assert inputs['status'] == 'ACTUAL_GTA_ORIGINAL_DRAW_PROGRAM_INPUTS_BOUND_NOT_COMPILED_OR_RENDERED'
    assert layouts['status'] == 'ACTUAL_GTA_DRAW_RDEF_LAYOUTS_AND_USED_EFFECT_CONSTANT_OFFSETS_VERIFIED_NOT_RENDERED'
    assert materials['meshReceiptSHA256'] == sha((mesh_dir / 'receipt.json').read_bytes())
    assert meshes['intakeReceiptSHA256'] == materials['intakeReceiptSHA256'] == inputs['intakeReceiptSHA256']
    assert layouts['inputsReceiptSHA256'] == sha((input_dir / 'receipt.json').read_bytes())
    default_inputs, default_layouts = read(default_input / 'receipt.json'), read(default_layout / 'receipt.json')
    assert default_inputs['status'] == inputs['status'] and default_layouts['status'] == layouts['status']
    assert default_inputs['intakeReceiptSHA256'] == inputs['intakeReceiptSHA256']
    assert default_layouts['inputsReceiptSHA256'] == sha((default_input / 'receipt.json').read_bytes())
    proof_inputs = ((mesh_dir, meshes), (material_dir, materials), (input_dir, inputs),
                    (layout_dir, layouts), (default_input, default_inputs), (default_layout, default_layouts))
    for directory, proof in proof_inputs:
        for n, d in proof['sourceSHA256'].items(): assert sha((ROOT / n).read_bytes()) == d, n
        for n, d in proof.get('artifactSHA256', {}).items(): assert sha((directory / n).read_bytes()) == d, n
    ref_dir = BASE / 'vertex-binding-reference-20261111'
    ref = read(ref_dir / 'reference.json')
    raw = (ref_dir / 'VertexTypes.cs').read_bytes()
    assert sha(raw) == ref['sha256']
    assert hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest() == ref['gitBlobSHA1']
    assert ref['commit'] == '485d56bec00262ed7fa472261cce7bbc6202b96e'
    text = raw.decode('utf-8-sig')
    assert 'case VertexComponentType.Colour: return Format.R8G8B8A8_UNorm;' in text
    assert 'case VertexComponentType.Float3: return Format.R32G32B32_Float;' in text
    out = a.output.resolve()
    out.relative_to(ROOT / 'Reports/local')
    out.mkdir(parents=True, exist_ok=False)
    out.chmod(0o700)
    names = ['Scripts/check_jsnow_vertex_bindings.py', 'jsnow/Bakery/rpf_vertex_binding.py',
             'jsnow/Bakery/rpf_drawable.py', 'jsnow/Bakery/rpf_archive.py', 'jsnow/Bakery/rage_fxc_effect.py']
    report = dict(status='INCOMPLETE', startedUTC=datetime.now(timezone.utc).isoformat(),
        sourceSHA256={n: sha((ROOT / n).read_bytes()) for n in names},
        inputReceiptSHA256={d.name: sha((d / 'receipt.json').read_bytes()) for d, _ in proof_inputs},
        reference=ref, controls=[], plans=[], missingShaderFamilies=[], rejectedOriginalBindings=[],
        originalAssetsModified=False, gameValuesInvented=False, metalConversionQualified=False,
        gpuDrawIssued=False, gameFrameProduced=False, gameplayQualified=False, phoneUsed=False, fps120Qualified=False)
    try:
        vertices = b''.join(struct.pack('<6f4B2f', float(n), 2, 3, 0, 0, 1, 255, 128, 0, 64, .25, .75) for n in range(3))
        indices = struct.pack('<3H', 2, 0, 1)
        owned = dict(vertex_count=3, stride=36, declaration_flags=89, declaration_types=0x7755555555996996,
            attributes=[['POSITION', 'float3', 0, 12], ['NORMAL', 'float3', 12, 12],
                        ['COLOR0', 'colour', 24, 4], ['TEXCOORD0', 'float2', 28, 8]],
            indexCount=3, vertexSHA256=sha(vertices), indexSHA256=sha(indices))
        def row(sem, reg, mask, index=0): return dict(semantic=sem, index=index, register=reg, mask=mask,
                                                    readWriteMask=mask, componentType=3, systemValue=0)
        layout = dict(stage='vertex', inputs=[row('POSITION', 3, 7), row('NORMAL', 1, 7),
                                             row('COLOR', 5, 15), row('TEXCOORD', 7, 3)])
        plan = vertex_fetch_plan(owned, layout, vertices, indices)
        assert [(v['register'], v['offset'], v['metalFormat']) for v in plan['attributes']] == [
            (3, 0, 'float3'), (1, 12, 'float3'), (5, 24, 'uchar4Normalized'), (7, 28, 'float2')]
        assert plan['maximumIndex'] == 2 and plan['vertexStride'] == 36 and not plan['completeDrawReady']
        assert struct.unpack_from('<3f', vertices, 2 * plan['vertexStride']) == (2, 2, 3)
        assert tuple(vertices[2 * 36 + 24:2 * 36 + 28]) == (255, 128, 0, 64)
        report['controls'].append('owned interleaved offsets, shuffled shader registers, indexed source bytes and compact colour')
        optional = copy.deepcopy(layout)
        optional['inputs'].append(dict(row('TANGENT', 8, 15), readWriteMask=0))
        missing_unused = vertex_fetch_plan(owned, optional, vertices, indices)
        assert len(missing_unused['attributes']) == 4 and len(missing_unused['unusedMissingAttributes']) == 1
        assert missing_unused['unusedMissingAttributes'][0]['metalInactiveAttributeConfirmationRequired']
        assert not missing_unused['completeDrawReady'] and not missing_unused['metalConversionQualified']
        report['controls'].append('unread absent tangent remains absent and requires inactive Metal attribute confirmation')
        optional['inputs'][-1]['readWriteMask'] = 1
        try: vertex_fetch_plan(owned, optional, vertices, indices)
        except UnsupportedRPF: report['controls'].append('consumed absent tangent rejects without a default source')
        else: raise AssertionError('Consumed missing tangent admitted')
        for label in ('wrongStride', 'wrongOffset', 'badIndex', 'shortVertices', 'oddIndexBytes',
                      'duplicateRegister', 'duplicateSemantic', 'unknownFormat', 'missingSemantic',
                      'wrongNumericType', 'outsideRegister', 'wrongDigest'):
            m, l, v, i = copy.deepcopy(owned), copy.deepcopy(layout), vertices, indices
            if label == 'wrongStride': m['stride'] += 1
            elif label == 'wrongOffset': m['attributes'][2][2] += 1
            elif label == 'badIndex': i = struct.pack('<3H', 3, 0, 1); m['indexSHA256'] = sha(i)
            elif label == 'shortVertices': v = v[:-1]
            elif label == 'oddIndexBytes': i = i[:-1]
            elif label == 'duplicateRegister': l['inputs'][1]['register'] = 3
            elif label == 'duplicateSemantic': l['inputs'][1]['semantic'] = 'POSITION'
            elif label == 'unknownFormat': m['declaration_types'] = (m['declaration_types'] & ~15) | 15
            elif label == 'missingSemantic': l['inputs'][2]['index'] = 1
            elif label == 'wrongNumericType': l['inputs'][2]['componentType'] = 1
            elif label == 'outsideRegister': l['inputs'][0]['register'] = 31
            else: m['vertexSHA256'] = '0' * 64
            try: vertex_fetch_plan(m, l, v, i)
            except ValueError as error: report['controls'].append(dict(rejected=label, reason=str(error)))
            else: raise AssertionError('Invalid vertex recipe admitted: ' + label)
        layout_by_hash = {}
        for x in layouts['programs'] + default_layouts['programs']:
            if x['programSHA256'] in layout_by_hash: assert layout_by_hash[x['programSHA256']] == x['layout']
            layout_by_hash[x['programSHA256']] = x['layout']
        passes = {}
        for stage in inputs['passes'] + default_inputs['passes']:
            passes.setdefault(name_hash(Path(stage['fxc']).stem), []).append(stage)
        for mesh in meshes['meshes']:
            binding = next(x for x in materials['bindings'] if x['resource'] == mesh['resource']
                           and x['geometryAddress'] == mesh['geometry_address'])
            assert binding['vertexSHA256'] == mesh['vertexSHA256'] and binding['indexSHA256'] == mesh['indexSHA256']
            assert binding['originalShaderIndex'] == mesh['shader_index']
            assert mesh['vertexFile'] == mesh['vertexSHA256'] + '.vertex'
            assert mesh['indexFile'] == mesh['indexSHA256'] + '.index'
            v, i = (mesh_dir / mesh['vertexFile']).read_bytes(), (mesh_dir / mesh['indexFile']).read_bytes()
            if binding['shaderHash'] not in passes:
                report['missingShaderFamilies'].append(dict(resource=mesh['resource'],
                    geometryAddress=mesh['geometry_address'], shaderHash=binding['shaderHash']))
                continue
            for stage in passes[binding['shaderHash']]:
                vertex = next(x for x in stage['bindings'] if x['stage'] == 'vertex')
                identity = dict(resource=mesh['resource'], geometryAddress=mesh['geometry_address'],
                                shaderHash=binding['shaderHash'], effect=stage['fxc'], technique=stage['technique'],
                                passIndex=stage['passIndex'], vertexProgramSHA256=vertex['sha256'])
                try: prepared = vertex_fetch_plan(mesh, layout_by_hash[vertex['sha256']], v, i)
                except UnsupportedRPF as error:
                    report['rejectedOriginalBindings'].append(dict(**identity, reason=str(error)))
                else: report['plans'].append(dict(**identity, plan=prepared))
        assert report['plans'] and all(not x['plan']['completeDrawReady'] for x in report['plans'])
        assert all(sha((ROOT / n).read_bytes()) == d for n, d in report['sourceSHA256'].items())
        report['status'] = 'ORIGINAL_MESH_VERTEX_OFFSETS_INDEX_BOUNDS_AND_SHADER_INPUT_RECIPES_BOUND_NOT_RENDERED'
    except BaseException as error:
        report['failure'] = type(error).__name__ + ': ' + str(error)
        raise
    finally:
        report['finishedUTC'] = datetime.now(timezone.utc).isoformat()
        (out / 'receipt.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(dict(status=report['status'], plans=len(report['plans']),
                         missingShaderMeshes=len(report['missingShaderFamilies']),
                         rejectedOriginalBindings=len(report['rejectedOriginalBindings']), controls=len(report['controls']))))


if __name__ == '__main__': main()
