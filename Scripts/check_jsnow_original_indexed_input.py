#!/usr/bin/env python3
"""CPU qualification of the original indexed input adapter; never a game draw."""
import argparse
import copy
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import struct
import sys

sys.dont_write_bytecode = True
from jsnow_original_indexed_input import adapt_indexed_input, binding_digest, decode_indexed_attributes

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'Reports/local/jsnow-bakery-20261110'
EXPECTED_RECIPE_SHA256 = '3881e0ab89d4fb6bf4e1d13d33ad0e14d4a0fff2e1e7a78e0e3d66c77e637d19'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def encoded(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + '\n').encode()


def read(path):
    return json.loads(path.read_bytes())


def verify_inputs():
    recipe_path = BASE / 'vertex-input-bindings-v3/receipt.json'
    assert sha(recipe_path) == EXPECTED_RECIPE_SHA256
    recipes = read(recipe_path)
    assert recipes['status'] == 'ORIGINAL_MESH_VERTEX_OFFSETS_INDEX_BOUNDS_AND_SHADER_INPUT_RECIPES_BOUND_NOT_RENDERED'
    assert len(recipes['plans']) == 987 and not recipes['rejectedOriginalBindings']
    assert not recipes['missingShaderFamilies'] and not recipes['gameFrameProduced']
    bound = {str(recipe_path.relative_to(ROOT)): sha(recipe_path)}
    for name, expected in recipes['sourceSHA256'].items():
        assert sha(ROOT / name) == expected, name
        bound[name] = expected
    inputs = {}
    for name, expected in recipes['inputReceiptSHA256'].items():
        assert Path(name).name == name
        path = BASE / name / 'receipt.json'
        assert sha(path) == expected, name
        bound[str(path.relative_to(ROOT))] = expected
        proof = read(path); inputs[name] = proof
        for source, digest in proof['sourceSHA256'].items():
            assert sha(ROOT / source) == digest, source
            bound[source] = digest
        for artifact, digest in proof.get('artifactSHA256', {}).items():
            target = (path.parent / artifact).resolve()
            target.relative_to(path.parent.resolve())
            assert not target.is_symlink() and sha(target) == digest, artifact
            bound[str(target.relative_to(ROOT))] = digest
    materials = inputs['original-static-materials-v2']
    meshes = inputs['original-static-meshes-v3']
    assert materials['meshReceiptSHA256'] == recipes['inputReceiptSHA256']['original-static-meshes-v3']
    assert meshes['intakeReceiptSHA256'] == materials['intakeReceiptSHA256']
    assert len(meshes['meshes']) == 161
    return recipes, meshes, materials, bound


def independent_decode(vertices, indices, plan):
    """Decode all source vertices first, then gather using struct's uint16 array.

    Deliberately does not call the adapter's format table, byte-offset loop,
    index reader or decoder. It uses the preserved source recipe directly.
    """
    source = []
    for vertex in range(plan['vertexCount']):
        attributes = []
        for attr in plan['attributes']:
            at = vertex * plan['vertexStride'] + attr['offset']
            kind = attr['metalFormat']
            if kind == 'float2':
                x, y = struct.unpack('<2f', vertices[at:at + 8]); values = (x, y, 0.0, 1.0)
            elif kind == 'float3':
                x, y, z = struct.unpack('<3f', vertices[at:at + 12]); values = (x, y, z, 1.0)
            else:
                assert kind == 'uchar4Normalized'
                values = tuple(channel / 255 for channel in struct.unpack('4B', vertices[at:at + 4]))
            attributes.append(struct.pack('<4f', *values))
        source.append(b''.join(attributes))
    order = struct.unpack('<' + str(len(indices) // 2) + 'H', indices)
    return b''.join(source[index] for index in order), order


def rejected_cases(binding, vertices, indices):
    results = []

    def reject(label, mutate, reason, trust_changed_recipe=True):
        row, vertex, index = copy.deepcopy(binding), vertices, indices
        row, vertex, index = mutate(row, vertex, index)
        trusted = binding_digest(row) if trust_changed_recipe else binding_digest(binding)
        try:
            adapt_indexed_input(row, vertex, index, expected_binding_sha256=trusted)
        except ValueError as error:
            assert str(error) == reason, (label, str(error), reason)
            results.append(dict(rejected=label, reason=str(error)))
        else:
            raise AssertionError('Malformed indexed input admitted: ' + label)

    def change_plan(name, value):
        def mutate(row, vertex, index):
            row['plan'][name] = value; return row, vertex, index
        return mutate

    def change_attr(name, value):
        def mutate(row, vertex, index):
            row['plan']['attributes'][0][name] = value; return row, vertex, index
        return mutate

    for field, value in [('resource', 'models/other.ydd'), ('geometryAddress', binding['geometryAddress'] + 16),
                         ('shaderHash', binding['shaderHash'] ^ 1), ('effect', 'shaders/other.fxc'),
                         ('technique', 'other'), ('passIndex', binding['passIndex'] + 1),
                         ('vertexProgramSHA256', '0' * 64)]:
        def mutate(row, vertex, index, field=field, value=value):
            row[field] = value; return row, vertex, index
        reject('stale-' + field, mutate, 'binding-identity-digest', False)
    reject('bounded-but-altered-attribute-offset', change_attr('offset', 4), 'binding-identity-digest', False)
    reject('unsupported-stride', change_plan('vertexStride', 32), 'vertex-stride-count-step')
    reject('boolean-stride', change_plan('vertexStride', True), 'vertex-stride-count-step')
    reject('vertex-count-mismatch', change_plan('vertexCount', binding['plan']['vertexCount'] + 1), 'vertex-buffer-length')
    reject('short-vertices', lambda r, v, i: (r, v[:-1], i), 'vertex-buffer-length')
    reject('changed-vertex-byte', lambda r, v, i: (r, bytes([v[0] ^ 1]) + v[1:], i), 'original-buffer-digest')
    reject('mutable-vertices', lambda r, v, i: (r, bytearray(v), i), 'immutable-original-buffers')
    reject('odd-index-bytes', lambda r, v, i: (r, v, i[:-1]), 'index-buffer-length-type')
    reject('wrong-index-format', change_plan('indexType', 'uint32'), 'index-buffer-length-type')
    reject('wrong-index-count', change_plan('indexCount', binding['plan']['indexCount'] - 3), 'index-buffer-length-type')
    reject('changed-index-byte', lambda r, v, i: (r, v, bytes([i[0] ^ 1]) + i[1:]), 'original-buffer-digest')
    reject('false-maximum-index', change_plan('maximumIndex', binding['plan']['maximumIndex'] - 1), 'uint16-index-bounds')

    def bad_index(row, vertex, index):
        index = struct.pack('<H', row['plan']['vertexCount']) + index[2:]
        row['plan']['indexSHA256'] = hashlib.sha256(index).hexdigest()
        row['plan']['maximumIndex'] = row['plan']['vertexCount']
        return row, vertex, index
    reject('out-of-range-index-with-updated-hash', bad_index, 'uint16-index-bounds')
    reject('unsupported-source-format', change_attr('sourceFormat', 'half3'), 'attribute-format')
    reject('wrong-metal-format', change_attr('metalFormat', 'float4'), 'attribute-format-size')
    reject('wrong-attribute-size', change_attr('bytes', 16), 'attribute-format-size')
    reject('attribute-past-stride', change_attr('offset', binding['plan']['vertexStride'] - 4), 'attribute-offset-buffer')
    reject('attribute-unaligned', change_attr('offset', 1), 'attribute-offset-buffer')
    reject('foreign-vertex-buffer', change_attr('bufferIndex', 1), 'attribute-offset-buffer')
    reject('invalid-consumed-mask', change_attr('consumedMask', 16), 'attribute-signature-components')
    reject('invented-component-default', change_attr('missingComponentDefaultsRequired', True), 'attribute-signature-components')
    reject('wrong-source-semantic', change_attr('sourceSemantic', 'NORMAL'), 'attribute-source-semantic')

    def duplicate(row, vertex, index):
        row['plan']['attributes'][1]['register'] = row['plan']['attributes'][0]['register']
        return row, vertex, index
    reject('duplicate-register', duplicate, 'attribute-register-semantic-duplicate')

    def overlap(row, vertex, index):
        row['plan']['attributes'][1]['offset'] = 0; return row, vertex, index
    reject('overlapping-attribute', overlap, 'attribute-overlap')
    reject('false-ready-claim', change_plan('completeDrawReady', True), 'input-plan-scope')

    def missing_inactive(row, vertex, index):
        row['plan']['unusedMissingAttributes'][0]['metalInactiveAttributeConfirmationRequired'] = False
        return row, vertex, index
    reject('absent-tangent-treated-as-qualified', missing_inactive, 'absent-input-requires-inactive-confirmation')

    def supplied_system(row, vertex, index):
        row['plan']['systemInputs'][0]['runtimeDrawStateRequired'] = False
        return row, vertex, index
    reject('instance-id-treated-as-resolved', supplied_system, 'system-input-requirement')
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    out = args.output.resolve()
    allowed = ROOT / 'Reports/local/jsnow-gta-intake-20261109/original-indexed-input-qualified-v1'
    assert out == allowed.resolve(), 'This qualification is scoped to its fresh evidence folder'
    recipes, meshes, materials, bound = verify_inputs()
    sources = ['Scripts/jsnow_original_indexed_input.py', 'Scripts/check_jsnow_original_indexed_input.py']
    source_hashes = {name: sha(ROOT / name) for name in sources}
    out.mkdir(exist_ok=False); out.chmod(0o700)
    report = dict(status='INCOMPLETE', startedUTC=datetime.now(timezone.utc).isoformat(),
        sourceSHA256=source_hashes, inputSHA256=bound, originalMeshRecipeCount=987,
        actualOriginalMeshCount=161, originalBytesPreserved=True, completeDrawReady=False,
        originalRuntimeDrawParametersQualified=False, nativeGraphicsAdapterConnected=False,
        originalShaderExecuted=False, gpuObjectsCreated=False, gpuDrawIssued=False,
        originalIndexedDrawExecuted=False, gameFrameProduced=False, gameplayQualified=False,
        phoneUsed=False, fps120Qualified=False, phone10PercentQualified=False, fiveHourHeatQualified=False,
        scope='CPU indexed asset inputs and independent decode only; full asset index order is not an original runtime draw range')
    try:
        snapshot = out / 'sources'; snapshot.mkdir()
        for name in sources:
            (snapshot / Path(name).name).write_bytes((ROOT / name).read_bytes())
        mesh_dir = BASE / 'original-static-meshes-v3'
        by_geometry = {(m['resource'], m['geometry_address']): m for m in meshes['meshes']}
        assert len(by_geometry) == 161
        outputs, decoded, signatures = [], {}, set()
        used_meshes, strides, components, indexed_vertices, reordered_cases = set(), set(), 0, 0, 0
        first = None
        for row_index, binding in enumerate(recipes['plans']):
            key = binding['resource'], binding['geometryAddress']
            mesh = by_geometry[key]; plan = binding['plan']
            material = next(m for m in materials['bindings'] if (m['resource'], m['geometryAddress']) == key)
            assert material['vertexSHA256'] == mesh['vertexSHA256'] == plan['vertexSHA256']
            assert material['indexSHA256'] == mesh['indexSHA256'] == plan['indexSHA256']
            assert material['shaderHash'] == binding['shaderHash']
            assert material['originalShaderIndex'] == mesh['shader_index']
            assert mesh['vertexFile'] == plan['vertexSHA256'] + '.vertex'
            assert mesh['indexFile'] == plan['indexSHA256'] + '.index'
            vertices = (mesh_dir / mesh['vertexFile']).read_bytes()
            indices = (mesh_dir / mesh['indexFile']).read_bytes()
            packet = adapt_indexed_input(binding, vertices, indices, expected_binding_sha256=binding_digest(binding))
            assert packet.vertices is vertices and packet.indices is indices
            descriptor = packet.descriptor
            assert not descriptor['completeDrawReady'] and descriptor['unresolvedSystemInputs'] == plan['systemInputs']
            assert descriptor['unresolvedAbsentAttributes'] == plan['unusedMissingAttributes']
            assert descriptor['identity'] == {k: binding[k] for k in descriptor['identity']}
            # Mutating the exported descriptor must not mutate the retained one.
            descriptor['vertexBuffer']['stride'] = 999
            assert packet.descriptor['vertexBuffer']['stride'] == plan['vertexStride']
            descriptor = packet.descriptor
            signature = hashlib.sha256(encoded(dict(vertex=plan['vertexSHA256'], index=plan['indexSHA256'],
                stride=plan['vertexStride'], attributes=plan['attributes']))).hexdigest()
            if signature not in decoded:
                actual = decode_indexed_attributes(packet)
                independent, order = independent_decode(vertices, indices, plan)
                assert actual == independent, (row_index, 'independent indexed decode differs')
                assert len(actual) == len(order) * len(plan['attributes']) * 16
                # Retain hashes and short witnesses; source buffers remain in the bound existing evidence.
                decoded[signature] = dict(signature=signature, vertexSHA256=plan['vertexSHA256'],
                    indexSHA256=plan['indexSHA256'], indexedVertexCount=len(order),
                    attributes=len(plan['attributes']), components=len(actual) // 4,
                    decodedSHA256=hashlib.sha256(actual).hexdigest(),
                    independentSHA256=hashlib.sha256(independent).hexdigest(),
                    firstOriginalIndices=list(order[:18]), nonSequential=order != tuple(range(len(order))),
                    firstIndexedAttributeBytes=actual[:64].hex())
                components += len(actual) // 4; indexed_vertices += len(order)
                reordered_cases += int(order != tuple(range(len(order))))
                if first is None:
                    first = binding, vertices, indices, actual
            outputs.append(dict(sourcePlanIndex=row_index, decodeSignature=signature, descriptor=descriptor))
            used_meshes.add(key); strides.add(plan['vertexStride']); signatures.add(signature)
        assert len(used_meshes) == 161 and strides == {28, 36, 40}
        assert reordered_cases > 0 and len(outputs) == 987
        binding, vertices, indices, actual = first
        rejections = rejected_cases(binding, vertices, indices)
        expected, order = independent_decode(vertices, indices, binding['plan'])
        # These controls prove the comparison notices wrong source order and a wrong component bit.
        wrong_order = struct.pack('<' + str(len(order)) + 'H', *reversed(order))
        wrong_expected, _ = independent_decode(vertices, wrong_order, binding['plan'])
        assert actual != wrong_expected, 'Index-order corruption did not change the witness'
        wrong_component = bytearray(expected)
        wrong_component[0] ^= 1
        assert actual != wrong_component
        rejections.extend([dict(rejected='independent-reversed-index-order', reason='decoded-byte-comparison'),
                           dict(rejected='independent-altered-component-bit', reason='decoded-byte-comparison')])
        (out / 'descriptors.json').write_bytes(encoded(outputs))
        (out / 'indexed-decode-comparisons.json').write_bytes(encoded(list(decoded.values())))
        (out / 'rejected-controls.json').write_bytes(encoded(rejections))
        assert all(sha(ROOT / name) == expected for name, expected in bound.items())
        assert all(sha(ROOT / name) == expected for name, expected in source_hashes.items())
        report.update(status='ORIGINAL_INDEXED_INPUT_DESCRIPTORS_AND_CPU_INDEX_ORDER_DECODE_QUALIFIED_NOT_GPU_DRAW',
            adaptedOriginalBindings=len(outputs), uniqueIndexedDecodeCases=len(decoded),
            originalMeshIdentitiesCompared=len(used_meshes), vertexStrides=sorted(strides),
            indexedVerticesCompared=indexed_vertices, componentsCompared=components,
            nonSequentialIndexCases=reordered_cases, rejectedControls=len(rejections),
            originalBindingsWithoutPosition=sum(not any(a['semantic'] == 'POSITION' for a in p['plan']['attributes'])
                for p in recipes['plans']),
            originalBindingsRequiringInstanceState=sum(any(s['semantic'] == 'SV_INSTANCEID' and s['consumed']
                for s in p['plan']['systemInputs']) for p in recipes['plans']),
            assetIndexCountIsNotAnObservedRuntimeDrawCount=True,
            descriptorMutationIsolationChecked=True,
            remainingIntegration=['native Metal buffer/layout consumer', 'actual indexed GPU fetch',
                'original runtime draw ranges/base vertex/instances and inactive-attribute confirmation',
                'original shaders, live constants, resources/render state and scene execution'])
    except BaseException as error:
        report['failure'] = type(error).__name__ + ': ' + str(error)
        raise
    finally:
        report['finishedUTC'] = datetime.now(timezone.utc).isoformat()
        report['artifactSHA256'] = {str(p.relative_to(out)): sha(p) for p in out.rglob('*') if p.is_file() and p.name != 'receipt.json'}
        (out / 'receipt.json').write_bytes(encoded(report))
    print(json.dumps({k: report[k] for k in ('status', 'adaptedOriginalBindings', 'uniqueIndexedDecodeCases',
        'originalMeshIdentitiesCompared', 'componentsCompared', 'rejectedControls')}))


if __name__ == '__main__':
    main()
