#!/usr/bin/env python3
"""Qualify the CPU-only original graphics dependency collector; no rendering."""
import argparse
import copy
from datetime import datetime, timezone
import json
from pathlib import Path
import struct
import sys

sys.dont_write_bytecode = True
from collect_jsnow_graphics_dependencies import (ROOT, BASE, SYSTEM, IDENTITY, collect,
    digest, encoded, join_plan, load_evidence, material_source, name_hash,
    resource_dependency, sha, texture_names)


def owned_dictionary():
    body = bytearray(1024)
    struct.pack_into('<QHH', body, 32, SYSTEM + 80, 1, 1)
    struct.pack_into('<QHH', body, 48, SYSTEM + 96, 1, 1)
    struct.pack_into('<I', body, 80, name_hash('OwnedTexture'))
    struct.pack_into('<Q', body, 96, SYSTEM + 128)
    struct.pack_into('<Q', body, 128 + 40, SYSTEM + 320)
    struct.pack_into('<HHHHI', body, 128 + 80, 64, 64, 1, 64, 0x71)
    body[128 + 93] = 1
    body[320:333] = b'OwnedTexture\0'
    return bytes(body)


def owned_material():
    body = bytearray(1024)
    struct.pack_into('<QQHH', body, 64 + 8, 0, SYSTEM + 240, 1, 1)
    struct.pack_into('<Q', body, 240, SYSTEM + 128)
    struct.pack_into('<QI', body, 128, SYSTEM + 256, name_hash('ownedfx'))
    struct.pack_into('<BBHHH', body, 128 + 16, 2, 0, 32768, 48, 96)
    struct.pack_into('<BBHIQ', body, 256, 1, 161, 0, 0, SYSTEM + 288)
    struct.pack_into('<BBHIQ', body, 272, 0, 2, 0, 0, SYSTEM + 512)
    struct.pack_into('<4I', body, 288, 0x3f800000, 0x40000000, 0x40400000, 0x40800000)
    struct.pack_into('<2I', body, 304, name_hash('Tint'), name_hash('OwnedSampler'))
    struct.pack_into('<Q', body, 512 + 40, SYSTEM + 608)
    body[608:621] = b'OwnedTexture\0'
    material = dict(resource='owned/case.ydd', group_address=SYSTEM + 64, slot=0,
        address=SYSTEM + 128, shader_hash=name_hash('ownedfx'), embedded_texture_dictionary=0,
        raw_shader=bytes(body[128:176]).hex(), parameters=[])
    for index, count, address, bits, name, is_null in (
        (0, 1, SYSTEM + 288, bytes(body[288:304]).hex(), None, False),
        (1, 0, SYSTEM + 512, '', 'OwnedTexture', False)):
        material['parameters'].append(dict(name_hash=name_hash('Tint' if index == 0 else 'OwnedSampler'),
            vector_count=count, address=address, raw_descriptor=bytes(body[256 + 16 * index:272 + 16 * index]).hex(),
            vector_bits=bits, texture_name=name, texture_is_null=is_null))
    return material, bytes(body)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    output = parser.parse_args().output.resolve()
    output.relative_to(BASE)
    output.mkdir(mode=0o700, parents=True, exist_ok=False)
    sources = ['Scripts/collect_jsnow_graphics_dependencies.py', 'Scripts/check_jsnow_graphics_dependencies.py',
               'jsnow/Bakery/rpf_archive.py']
    report = dict(status='INCOMPLETE', startedUTC=datetime.now(timezone.utc).isoformat(),
        sourceSHA256={name: sha(ROOT / name) for name in sources}, controls=[],
        cpuOnly=True, networkUsed=False, originalAssetsModified=False, existingSourcesModified=False,
        shaderToolsInvoked=False, textureToolsInvoked=False, nativeBuildInvoked=False,
        sourceShaderExtractionReusedNotRerun=True, newDecryptionPerformed=False,
        gpuExecuted=False, gpuResourcesBound=False, originalLiveValuesInvented=False,
        completeDrawReady=False, canPlay=False, gameDrawIssued=False, gameFrameProduced=False,
        phoneUsed=False, fps120Qualified=False, phone10PercentQualified=False)
    for name in sources:
        target = output / 'sources' / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes((ROOT / name).read_bytes())
    (output / 'controls').mkdir()

    def reject(label, operation, evidence):
        (output / 'controls' / (label + '.json')).write_bytes(encoded(evidence))
        try:
            operation()
        except (ValueError, KeyError, TypeError, IndexError, UnicodeError, struct.error) as error:
            report['controls'].append(dict(rejected=label, reason=type(error).__name__ + ': ' + str(error)))
        else:
            raise AssertionError('Altered dependency evidence accepted: ' + label)

    try:
        dictionary = owned_dictionary()
        names = texture_names(dictionary, len(dictionary), 13)
        assert len(names) == 1 and names[0]['name'] == 'OwnedTexture' and names[0]['pixelFormat'] == 0x71
        assert names[0]['pixelPayloadPrepared'] is False and names[0]['materialLookupScopeProven'] is False
        report['controls'].append(dict(passed='owned unsupported-format dictionary exposes bounded exact names only'))
        empty = bytes(1024)
        assert texture_names(empty, len(empty), 13) == []
        report['controls'].append(dict(passed='empty dictionary preserves null unconsumed table pointers'))
        (output / 'controls/owned-name-dictionary.bin').write_bytes(dictionary)
        material, body = owned_material()
        proof = material_source(material, body, len(body))
        assert proof['shaderSystemOffset'] == 128 and proof['parameters'][1]['nameSystemOffset'] == 608
        report['controls'].append(dict(passed='owned raw group/material/parameter/vector/texture-name byte ranges'))
        (output / 'controls/owned-material-body.bin').write_bytes(body)
        for label, address, format_, value in (
            ('nameHashChanged', 80, '<I', 0), ('namePointerOutOfRange', 168, '<Q', SYSTEM + 1024),
            ('descriptorOutOfRange', 96, '<Q', SYSTEM + 1000), ('dictionaryCountMismatch', 56, '<H', 2),
            ('dictionaryCapacityOverflow', 58, '<H', 4097)):
            bad = bytearray(dictionary);struct.pack_into(format_, bad, address, value)
            raw = bytes(bad)
            reject(label, lambda raw=raw: texture_names(raw, len(raw), 13), dict(raw=raw.hex()))
        bad = bytearray(dictionary);bad[320:333] = b'bad/pathname\0'
        reject('unsafeOriginalTextureName', lambda: texture_names(bytes(bad), len(bad), 13), dict(raw=bad.hex()))
        reject('unsupportedDictionaryVersion', lambda: texture_names(dictionary, len(dictionary), 165), dict(version=165))
        for label, mutate in {
            'materialRawHeaderChanged': lambda x: x.update(raw_shader='00' * 48),
            'materialRawVectorChanged': lambda x: x['parameters'][0].update(vector_bits='00' * 16),
            'materialTextureNameChanged': lambda x: x['parameters'][1].update(texture_name='invented'),
            'materialDescriptorChanged': lambda x: x['parameters'][1].update(raw_descriptor='00' * 16),
            'materialEmbeddedPointerChanged': lambda x: x.update(embedded_texture_dictionary=SYSTEM + 800),
            'materialSlotChanged': lambda x: x.update(slot=1),
        }.items():
            bad = copy.deepcopy(material);mutate(bad)
            reject(label, lambda bad=bad: material_source(bad, body, len(body)), bad)
        resource = dict(name='OwnedSampler', kind='texture', slot=2, count=1,
            nameHash=name_hash('OwnedSampler'), source='original-material-texture-reference',
            originalName='OwnedTexture', originalNull=False, rawEffectStateBits='0100000001000000', resolved=False)
        definition = dict(name='OwnedSampler', type=6, raw_default_values_hex=resource['rawEffectStateBits'])
        index = {'ownedtexture': [dict(resource='owned/a.ytd', **names[0]), dict(resource='owned/b.ytd', **names[0])]}
        candidates = resource_dependency(resource, material, [definition], index, [])
        assert len(candidates['fileCandidates']) == 2 and candidates['resolved'] is False and candidates['selectedFile'] is None
        sampler = resource_dependency(dict(resource, kind='sampler'), material, [definition], index, [])
        assert sampler['fileCandidates'] == [] and sampler['dependencyStatus'] == 'SHARED_ORIGINAL_SAMPLER_STATE_UNINTERPRETED'
        runtime = resource_dependency(dict(name='Runtime', kind='texture', slot=3, count=1,
            source='requires-original-runtime-resource', resolved=False), material, [], index, [])
        assert runtime['dependencyStatus'] == 'ORIGINAL_RUNTIME_TEXTURE_REQUIRED'
        report['controls'].append(dict(passed='owned ambiguous names, shared sampler and live texture never select a file'))
        for label, mutate in {
            'resourceFalselyResolved': lambda x: x.update(resolved=True),
            'resourceInventedName': lambda x: x.update(originalName='made-up'),
            'resourceInventedNull': lambda x: x.update(originalNull=True),
            'resourceWrongParameterHash': lambda x: x.update(nameHash=1),
            'resourceSamplerStateChanged': lambda x: x.update(rawEffectStateBits='00'),
            'resourceRegisterCountZero': lambda x: x.update(count=0),
        }.items():
            bad = copy.deepcopy(resource);mutate(bad)
            reject(label, lambda bad=bad: resource_dependency(bad, material, [definition], index, []), bad)
        model = load_evidence()
        graph, gaps, summary = collect(model)
        report['inputSHA256'] = model['evidence'].inputs
        row = next(v for v in model['rows'] if v['stage'] == 'pixel' and v['effect'].endswith('/grass.fxc')
                   and any(r.get('originalName') == 'CS_temp' for r in v['plan']['resources']))
        key = tuple(row[k] for k in IDENTITY)
        recipe = next(v for v in model['recipes'] if tuple(v[k] for k in IDENTITY) == key)
        actual = [row, recipe, model['materials'][row['resource'], row['materialAddress']],
            model['passes'][row['effect'], row['technique'], row['passIndex']],
            model['layouts'][row['programSHA256']], model['programs'][row['programSHA256']], {}, model['ddsEntries']]
        original = copy.deepcopy(actual)
        assert join_plan(*actual)['completeDrawReady'] is False and actual == original
        for label, mutate in {
            'actualPlanHashChanged': lambda x: x[1].update(originalPlanSHA256='0' * 64),
            'actualProgramIdentityChanged': lambda x: x[1].update(programSHA256='0' * 64),
            'actualMaterialAddressChanged': lambda x: x[2].update(address=x[2]['address'] + 8),
            'actualEffectShaderHashChanged': lambda x: x[2].update(shader_hash=0),
            'actualPassIndexChanged': lambda x: x[3].update(passIndex=x[3]['passIndex'] + 1),
            'actualPassProgramMissing': lambda x: x[3].update(bindings=[]),
            'actualProgramStageChanged': lambda x: x[5].update(stage='vertex'),
            'actualProgramLengthChanged': lambda x: x[5].update(bytes=x[5]['bytes'] + 1),
            'actualLibraryHashChanged': lambda x: x[5]['targets']['macos'].update(librarySHA256='0' * 64),
            'actualReflectionHashChanged': lambda x: x[5]['targets']['ios'].update(compiledReflectionSHA256='0' * 64),
            'actualMissingTarget': lambda x: x[1]['targets'].pop('ios'),
            'actualDrawReadinessInvented': lambda x: x[1]['targets']['macos']['recipe'].update(completeDrawReady=True),
            'actualRDEFSlotChanged': lambda x: next(v for v in x[4]['resources'] if v['type'] == 2).update(slot=99),
            'actualResourceNameChanged': lambda x: next(p for p in x[2]['parameters'] if p['vector_count'] == 0
                and p['texture_name'] == 'CS_temp').update(texture_name='made-up'),
        }.items():
            bad = copy.deepcopy(actual);mutate(bad)
            reject(label, lambda bad=bad: join_plan(*bad), bad)
        known_row = next(v for v in model['rows'] if v['plan']['knownConstantSpans'])
        known_key = tuple(known_row[k] for k in IDENTITY)
        known_recipe = next(v for v in model['recipes'] if tuple(v[k] for k in IDENTITY) == known_key)
        known_actual = copy.deepcopy([known_row, known_recipe,
            model['materials'][known_row['resource'], known_row['materialAddress']],
            model['passes'][known_row['effect'], known_row['technique'], known_row['passIndex']],
            model['layouts'][known_row['programSHA256']], model['programs'][known_row['programSHA256']], {}, model['ddsEntries']])
        selected = next(p for p in known_actual[2]['parameters']
            if p['name_hash'] == known_actual[0]['plan']['knownConstantSpans'][0]['nameHash'])
        altered = bytearray.fromhex(selected['vector_bits']);altered[0] ^= 1
        selected['vector_bits'] = altered.hex()
        reject('actualConsumedMaterialVectorChanged', lambda: join_plan(*known_actual), known_actual)
        assert actual == original
        require_count = len([c for c in report['controls'] if 'rejected' in c])
        assert require_count >= 20
        (output / 'dependencies.json').write_bytes(encoded(graph))
        (output / 'gaps.json').write_bytes(encoded(gaps))
        model['evidence'].finish()
        for source, expected in report['sourceSHA256'].items():
            assert sha(ROOT / source) == expected
        report.update(status='ORIGINAL_GRAPHICS_DEPENDENCIES_COLLECTED_WITH_EXPLICIT_LIVE_AND_TEXTURE_GAPS_NOT_BOUND_OR_RENDERED',
            summary=summary, alteredEvidenceRejected=require_count,
            ownedPositiveControls=sum('passed' in c for c in report['controls']),
            dependencyGraphSHA256=sha(output / 'dependencies.json'), rankedGapsSHA256=sha(output / 'gaps.json'),
            stageUse='Read-only stage-input collection for the current GTA research cohort; no generic upload integration or Play gate change')
    except BaseException as error:
        report['failure'] = type(error).__name__ + ': ' + str(error)
        raise
    finally:
        report['finishedUTC'] = datetime.now(timezone.utc).isoformat()
        report['artifactSHA256'] = {str(path.relative_to(output)): sha(path) for path in output.rglob('*')
                                  if path.is_file() and path.name != 'receipt.json'}
        with (output / 'receipt.json').open('x') as stream:
            stream.write(json.dumps(report, indent=2) + '\n')
    print(json.dumps(dict(status=report['status'], summary=report['summary'],
        alteredEvidenceRejected=report['alteredEvidenceRejected'], ownedPositiveControls=report['ownedPositiveControls'])))


if __name__ == '__main__':
    main()
