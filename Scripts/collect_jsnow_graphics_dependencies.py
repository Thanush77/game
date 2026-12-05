#!/usr/bin/env python3
"""Collect provenance-bound static GTA graphics dependencies, never readiness.

Only the two preserved original archives and qualified research recipes are in
scope. No shader/texture tool, network, GPU, resource allocation or draw runs.
Encrypted FXC/DDS payloads are not newly decrypted. Earlier FXC extraction is
reused by its exact receipts, decoded hashes and program byte ranges.
"""
from collections import Counter
from dataclasses import asdict
import hashlib
import json
from pathlib import Path, PurePosixPath
import struct
import sys

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
BAKERY = ROOT / 'Reports/local/jsnow-bakery-20261110'
BASE = ROOT / 'Reports/local/jsnow-gta-intake-20261109'
sys.path.insert(0, str(ROOT / 'jsnow/Bakery'))
from rpf_archive import Archive, verified_source

SYSTEM = 0x50000000
IDENTITY = ('resource', 'materialAddress', 'shaderHash', 'effect', 'technique',
            'passIndex', 'programSHA256', 'stage')


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def encoded(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':')) + '\n').encode()


def digest(data):
    return hashlib.sha256(data).hexdigest()


def sha(path):
    result = hashlib.sha256()
    with path.open('rb') as stream:
        for part in iter(lambda: stream.read(1048576), b''):
            result.update(part)
    return result.hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def name_hash(name):
    value = 0
    for byte in name.lower().encode('ascii'):
        value = (value + byte) & 0xffffffff
        value = (value + (value << 10)) & 0xffffffff
        value ^= value >> 6
    value = (value + (value << 3)) & 0xffffffff
    value ^= value >> 11
    return (value + (value << 15)) & 0xffffffff


class Evidence:
    def __init__(self):
        self.inputs = {}

    def track(self, path, expected=None):
        path = Path(path)
        require(path.is_file() and not path.is_symlink(), 'regular-evidence-required')
        name = str(path.resolve().relative_to(ROOT))
        value = sha(path)
        require(expected is None or value == expected, 'evidence-sha256:' + name)
        require(name not in self.inputs or self.inputs[name] == value, 'evidence-changed:' + name)
        self.inputs[name] = value
        return value

    def receipt(self, name):
        path = BAKERY / name / 'receipt.json'
        self.track(path)
        record = read(path)
        require(record.get('status') != 'INCOMPLETE' and not record.get('failure'), 'completed-evidence:' + name)
        for source, value in record.get('sourceSHA256', {}).items():
            self.track(ROOT / source, value)
        for artifact, value in record.get('artifactSHA256', {}).items():
            self.track(path.parent / artifact, value)
        return record

    def finish(self):
        for path, value in self.inputs.items():
            require(sha(ROOT / path) == value, 'input-changed-during-collection:' + path)


def system_read(body, system_bytes, address, length):
    require(type(address) is int and type(length) is int and length >= 0
            and SYSTEM <= address <= SYSTEM + system_bytes
            and length <= SYSTEM + system_bytes - address, 'system-byte-range')
    return body[address - SYSTEM:address - SYSTEM + length]


def system_string(body, system_bytes, address):
    raw = system_read(body, system_bytes, address, min(256, SYSTEM + system_bytes - address))
    end = raw.find(b'\0')
    require(0 < end < 256, 'original-name-termination')
    name = raw[:end].decode('ascii')
    require(name not in ('.', '..') and not any(c in name for c in '/\\:')
            and all(32 <= ord(c) < 127 for c in name), 'original-name-safety')
    return name, raw[:end + 1]


def material_source(material, body, system_bytes):
    """Independently compare preserved descriptors/values to original YDD bytes."""
    group = system_read(body, system_bytes, material['group_address'], 64)
    dictionary, pointers, count, capacity = struct.unpack_from('<QQHH', group, 8)
    require(count <= capacity <= 4096 and 0 <= material['slot'] < count, 'original-shader-group-slots')
    require(dictionary == material['embedded_texture_dictionary'], 'embedded-dictionary-pointer')
    pointer = system_read(body, system_bytes, pointers + 8 * material['slot'], 8)
    require(struct.unpack('<Q', pointer)[0] == material['address'], 'original-material-slot-pointer')
    shader = system_read(body, system_bytes, material['address'], 48)
    require(shader.hex() == material['raw_shader'], 'original-material-header')
    parameter_pointer, shader_hash = struct.unpack_from('<QI', shader)
    count = shader[16]
    require(shader_hash == material['shader_hash'] and count == len(material['parameters']), 'original-material-identity')
    descriptors = system_read(body, system_bytes, parameter_pointer, count * 16)
    vector_bytes = sum(p['vector_count'] for p in material['parameters']) * 16
    hashes_at = parameter_pointer + count * 16 + vector_bytes
    hashes = system_read(body, system_bytes, hashes_at, count * 4)
    result, seen = [], set()
    for index, parameter in enumerate(material['parameters']):
        descriptor = descriptors[16 * index:16 * (index + 1)]
        require(descriptor.hex() == parameter['raw_descriptor'], 'original-parameter-descriptor')
        require(descriptor[0] == parameter['vector_count'], 'original-parameter-kind')
        address, = struct.unpack_from('<Q', descriptor, 8)
        require(address == parameter['address'], 'original-parameter-address')
        hashed, = struct.unpack_from('<I', hashes, 4 * index)
        require(hashed == parameter['name_hash'] and hashed not in seen, 'original-parameter-hash')
        seen.add(hashed)
        proof = dict(nameHash=hashed, descriptorSystemOffset=parameter_pointer - SYSTEM + 16 * index,
            descriptorBytes=16, descriptorSHA256=digest(descriptor), hashSystemOffset=hashes_at - SYSTEM + 4 * index)
        if parameter['vector_count']:
            raw = system_read(body, system_bytes, address, 16 * parameter['vector_count'])
            require(raw.hex() == parameter['vector_bits'], 'original-vector-bits')
            proof.update(vectorSystemOffset=address - SYSTEM, vectorBytes=len(raw), vectorSHA256=digest(raw))
        elif address:
            texture = system_read(body, system_bytes, address, 80)
            name_pointer, = struct.unpack_from('<Q', texture, 40)
            name, raw = system_string(body, system_bytes, name_pointer)
            require(not parameter['texture_is_null'] and parameter['texture_name'] == name, 'original-texture-reference')
            proof.update(textureReferenceSystemOffset=address - SYSTEM, textureReferenceBytes=80,
                textureReferenceSHA256=digest(texture), nameSystemOffset=name_pointer - SYSTEM,
                nameBytes=len(raw), nameSHA256=digest(raw), originalName=name)
        else:
            require(parameter['texture_is_null'] is True and parameter['texture_name'] is None
                    and parameter['vector_bits'] == '', 'original-null-reference')
            proof['originalNull'] = True
        result.append(proof)
    return dict(groupSystemOffset=material['group_address'] - SYSTEM, groupBytes=64,
        groupSHA256=digest(group), embeddedTextureDictionary=dictionary,
        shaderSystemOffset=material['address'] - SYSTEM, shaderBytes=48, shaderSHA256=digest(shader), parameters=result)


def texture_names(body, system_bytes, version):
    """Qualified legacy dictionary/name prefix only; never decode pixel formats."""
    require(version == 13 and 64 <= system_bytes <= len(body), 'name-only-ytd13-profile')
    header = system_read(body, system_bytes, SYSTEM, 64)
    hashes, hash_count, hash_capacity = struct.unpack_from('<QHH', header, 32)
    pointers, count, capacity = struct.unpack_from('<QHH', header, 48)
    require(hash_count == count and count <= hash_capacity <= 4096 and count <= capacity <= 4096,
            'name-only-dictionary-counts')
    if not count:
        return []
    hashes_raw = system_read(body, system_bytes, hashes, count * 4)
    pointers_raw = system_read(body, system_bytes, pointers, count * 8)
    result, seen = [], set()
    for index in range(count):
        address, = struct.unpack_from('<Q', pointers_raw, index * 8)
        descriptor = system_read(body, system_bytes, address, 144)
        name_address, = struct.unpack_from('<Q', descriptor, 40)
        name, raw = system_string(body, system_bytes, name_address)
        hashed, = struct.unpack_from('<I', hashes_raw, index * 4)
        require(hashed == name_hash(name) and name.lower() not in seen, 'name-only-identity-or-duplicate')
        seen.add(name.lower())
        result.append(dict(index=index, name=name, nameHash=hashed,
            descriptorSystemOffset=address - SYSTEM, descriptorBytes=144,
            descriptorSHA256=digest(descriptor), nameSystemOffset=name_address - SYSTEM,
            nameBytes=len(raw), nameSHA256=digest(raw), pixelFormat=int.from_bytes(descriptor[88:92], 'little'),
            width=int.from_bytes(descriptor[80:82], 'little'), height=int.from_bytes(descriptor[82:84], 'little'),
            mips=descriptor[93], pixelPayloadPrepared=False, materialLookupScopeProven=False))
    return result


def resource_dependency(resource, material, variables, texture_index, dds_entries):
    require(resource['kind'] in ('texture', 'sampler') and resource['resolved'] is False,
            'unbound-resource-required')
    require(type(resource['slot']) is int and resource['slot'] >= 0
            and type(resource['count']) is int and resource['count'] > 0, 'resource-register-range')
    result = dict(resource, resolved=False, gpuResourceBound=False, selectedFile=None,
                  fileCandidates=[], ddsFileStemCandidates=[])
    if resource['source'] == 'requires-original-runtime-resource':
        require('nameHash' not in resource and 'originalName' not in resource, 'runtime-resource-no-invented-name')
        result['dependencyStatus'] = 'ORIGINAL_RUNTIME_' + resource['kind'].upper() + '_REQUIRED'
        return result
    require(resource['source'] == 'original-material-texture-reference', 'resource-source')
    candidates = [p for p in material['parameters'] if p['name_hash'] == resource['nameHash']]
    require(len(candidates) == 1, 'resource-original-parameter')
    parameter = candidates[0]
    definitions = [v for v in variables if name_hash(v['name']) == parameter['name_hash']]
    require(len(definitions) == 1, 'resource-original-effect-hash-collision')
    definition = definitions[0]
    require(resource['name'] == definition['name'] and resource['nameHash'] == name_hash(resource['name'])
            and definition['type'] == 6 and parameter['vector_count'] == 0, 'resource-original-name-type')
    require(resource['rawEffectStateBits'] == definition['raw_default_values_hex'], 'resource-raw-sampler-state')
    require(resource['originalName'] == parameter['texture_name']
            and resource['originalNull'] == parameter['texture_is_null'], 'resource-original-reference')
    if resource['kind'] == 'sampler':
        result['dependencyStatus'] = 'SHARED_ORIGINAL_SAMPLER_STATE_UNINTERPRETED'
        return result
    if resource['originalNull']:
        require(resource['originalName'] is None and parameter['address'] == 0, 'null-texture-no-file')
        result['dependencyStatus'] = 'ORIGINAL_NULL_TEXTURE_REFERENCE_RETAINED'
        return result
    name = resource['originalName']
    require(isinstance(name, str) and name and parameter['address'] != 0, 'nonnull-texture-original-name')
    result['fileCandidates'] = texture_index.get(name.lower(), [])
    result['ddsFileStemCandidates'] = [entry for entry in dds_entries if PurePosixPath(entry['entry']['path']).stem.lower() == name.lower()]
    result['dependencyStatus'] = ('EXACT_NAME_CANDIDATES_LOOKUP_SCOPE_UNPROVEN' if result['fileCandidates']
        else 'NAMED_TEXTURE_NOT_FOUND_IN_INSPECTED_DICTIONARIES')
    return result


def join_plan(row, recipe, material, passed, layout, program, texture_index, dds_entries):
    require({k: row[k] for k in IDENTITY} == {k: recipe[k] for k in IDENTITY}, 'recipe-plan-identity')
    require(recipe['originalPlanSHA256'] == digest(encoded(row['plan'])), 'recipe-original-plan-sha256')
    require(row['resource'] == material['resource'] and row['materialAddress'] == material['address']
            and row['shaderHash'] == material['shader_hash'] == name_hash(PurePosixPath(row['effect']).stem),
            'material-effect-file-identity')
    require((passed['fxc'], passed['technique'], passed['passIndex']) ==
            (row['effect'], row['technique'], row['passIndex']), 'original-effect-pass')
    bindings = [b for b in passed['bindings'] if b['stage'] == row['stage'] and b['sha256'] == row['programSHA256']]
    require(len(bindings) == 1 and program['stage'] == layout['stage'] == row['stage'], 'original-pass-program-stage')
    binding = bindings[0]
    require(program['programSHA256'] == binding['sha256'] and program['bytes'] == binding['bytes'], 'original-program-byte-identity')
    require(row['plan']['constantBuffersAssembled'] is False and row['plan']['completeDrawReady'] is False,
            'original-plan-not-ready')
    targets = recipe['targets']
    require(set(targets) == {'macos', 'ios'} and targets['macos']['recipe'] == targets['ios']['recipe'], 'both-original-targets')
    table = targets['macos']['recipe']
    require(table['completeDrawReady'] is False and table['resourceArgumentTableBound'] is False
            and table['originalRuntimeBuffersCaptured'] is False, 'constant-recipe-unbound')
    require(table['requiredResources'] == row['plan']['resources'], 'constant-resource-requirements-preserved')
    require(Counter((v['name'], 'texture' if v['type'] == 2 else 'sampler', v['slot'], v['count'])
                    for v in layout['resources'] if v['type'] in (2, 3)) ==
            Counter((v['name'], v['kind'], v['slot'], v['count']) for v in row['plan']['resources']),
            'rdef-resource-register-identity')
    runtime = []
    known = []
    for buffer in table['buffers']:
        runtime.extend({k: v for k, v in value.items() if k != 'type'} for value in buffer['requiredOriginalRuntimeConstants'])
        known.extend({k: v for k, v in value.items() if k != 'type'} for value in buffer['knownConstantSpans'])
    require(Counter(encoded(v) for v in runtime) == Counter(encoded(v) for v in row['plan']['requiredRuntimeConstants'])
            and Counter(encoded(v) for v in known) == Counter(encoded(v) for v in row['plan']['knownConstantSpans']),
            'constant-spans-and-live-requirements-preserved')
    for value in known:
        parameters = [p for p in material['parameters'] if p['name_hash'] == value['nameHash']]
        require(len(parameters) == 1 and parameters[0]['vector_count'] == 1
                and value['nameHash'] == name_hash(value['name'])
                and value['bits'] + value['retainedVectorPaddingBits'] == parameters[0]['vector_bits'],
                'known-constant-original-material-bits')
    for target in targets:
        require(targets[target]['librarySHA256'] == program['targets'][target]['librarySHA256']
                and targets[target]['compiledReflectionSHA256'] == program['targets'][target]['compiledReflectionSHA256'],
                'compiled-target-library-reflection')
    variables = [v for group in passed['variableGroups'] for v in group]
    return dict(**{k: row[k] for k in IDENTITY}, originalPlanSHA256=recipe['originalPlanSHA256'],
        originalConstantRecipeSHA256=digest(encoded(recipe)), sourceProgramBinding=dict(binding),
        rawRenderStatePairs=passed['rawStatePairs'], renderStateMeaningQualified=False,
        constantRecipeTargets=program['targets'], requiredOriginalRuntimeConstants=runtime,
        resources=[resource_dependency(value, material, variables, texture_index, dds_entries)
                   for value in row['plan']['resources']], completeDrawReady=False,
        actualRuntimeTechniqueSelected=False, gpuResourceBound=False)


def load_evidence():
    evidence = Evidence()
    constants = evidence.receipt('original-constant-tables-v2')
    require(constants['status'] == 'ORIGINAL_MATERIAL_RDEF_MAC_IOS_CONSTANT_POINTER_RECIPES_QUALIFIED_NOT_BOUND_OR_RENDERED', 'qualified-constant-tables')
    for path, value in constants['inputSHA256'].items():
        evidence.track(ROOT / path, value)
    inventory = evidence.receipt('base-assets-v1')
    intake = evidence.receipt('base-archives-live-v1')
    materials = evidence.receipt('original-static-materials-v2')
    meshes = evidence.receipt('original-static-meshes-v3')
    combined = evidence.receipt('all-material-pass-bindings-v1')
    require(inventory['intakeReceiptSHA256'] == materials['intakeReceiptSHA256'] == meshes['intakeReceiptSHA256']
            == sha(BAKERY / 'base-archives-live-v1/receipt.json'), 'same-original-asset-recovery')
    require(inventory['inputFiles'] == intake['files'], 'same-two-original-archives')
    require(materials['meshReceiptSHA256'] == sha(BAKERY / 'original-static-meshes-v3/receipt.json'), 'material-mesh-source-chain')
    for path, value in combined['inputReceiptSHA256'].items():
        evidence.track(ROOT / path, value)
    effect_records = evidence.receipt('fxc-effects-v1')
    effect_prefix = evidence.receipt('fxc-prefix-v1')
    require(effect_records['prefixReceiptSHA256'] == sha(BAKERY / 'fxc-prefix-v1/receipt.json')
            and effect_records['intakeReceiptSHA256'] == effect_prefix['intakeReceiptSHA256'] == inventory['intakeReceiptSHA256'],
            'original-effect-prefix-chain')
    effect_hashes = {v['path']: v['originalSHA256'] for v in effect_records['originals']}
    for value in effect_prefix['originals']:
        require(effect_hashes[value['path']] == value['decodedSHA256'], 'original-fxc-wrapper-identity')
    material_map = {(m['resource'], m['address']): m for m in materials['materials']}
    require(len(material_map) == len(materials['materials']) == 161, 'unique-original-materials')
    material_proofs, envelopes, texture_records, dds_entries, texture_stops = {}, {}, [], [], []
    for file in inventory['inputFiles']:
        path = BAKERY / 'base-archives-live-v1/Source' / file['path']
        evidence.track(path, file['sha256'])
        archived = next(a for a in inventory['archives'] if a['file'] == file['path'])
        with verified_source(path.parent, file) as read_at:
            archive = Archive(read_at, file['bytes'], name=file['path']).inspect()
            require([asdict(e) for e in archive.entries] == archived['entries'], 'original-archive-index')
            for entry in archive.entries:
                if entry.kind == 'directory':
                    continue
                selected_materials = [m for m in materials['materials'] if m['resource'] == entry.path]
                needed = selected_materials or entry.path.endswith(('.ytd', '.dds')) or entry.path in {
                    'shaders/win32_40_final/default.fxc', 'shaders/win32_40_final/grass.fxc', 'shaders/win32_40_final/sky_system.fxc'}
                if not needed:
                    continue
                envelope = dict(archive=file['path'], archiveSHA256=file['sha256'], entry=asdict(entry),
                    storedEntrySHA256=digest(archive.read(entry.offset, entry.stored_bytes)))
                envelopes[file['path'], entry.path] = envelope
                if entry.path.endswith('.dds'):
                    dds_entries.append(dict(envelope, payloadDecoded=False, materialLookupScopeProven=False))
                elif selected_materials or entry.path.endswith('.ytd'):
                    try:
                        resource = archive.resource(entry)
                    except ValueError as error:
                        require(not selected_materials, 'original-material-resource-unreadable')
                        old = next(r for r in archived['unsupportedTextureResources'] if r['path'] == entry.path)
                        require(old['reason'] == str(error), 'original-resource-stop-preserved')
                        texture_stops.append(dict(envelope, stop=str(error), dictionaryNamesRead=False))
                        continue
                    envelope.update(decodedBytes=len(resource.body), decodedSHA256=digest(resource.body),
                        version=resource.version, systemBytes=resource.system_bytes, graphicsBytes=resource.graphics_bytes)
                    if selected_materials:
                        old = next(r for r in meshes['resources'] if r['path'] == entry.path)
                        require(old['resourceBodySHA256'] == envelope['decodedSHA256']
                                and old['archiveSHA256'] == file['sha256'] and resource.version == 165, 'original-mesh-envelope')
                        for material in selected_materials:
                            material_proofs[entry.path, material['address']] = material_source(material, resource.body, resource.system_bytes)
                    else:
                        old = next(r for r in archived['resources'] if r['path'] == entry.path)
                        require(old.get('decodedSHA256') == envelope['decodedSHA256'], 'original-ytd-envelope')
                        names = texture_names(resource.body, resource.system_bytes, resource.version)
                        supported = old['status'] == 'TEXTURE_INPUTS_DECODED_NOT_MATERIALS'
                        if supported:
                            require([(v['name'], v['nameHash']) for v in names] ==
                                    [(v['name'], v['nameHash']) for v in old['textures']], 'original-supported-texture-names')
                        for item in names:
                            texture_records.append(dict(item, archive=file['path'], resource=entry.path,
                                sourceEnvelopeSHA256=digest(encoded(envelope)), pixelFormatQualifiedByPriorReceipt=supported,
                                originalPixelStop=None if supported else old['reason']))
    passes, layouts, programs, effects = {}, {}, {}, {}
    used_effects = {row['effect'] for row in combined['plans']}
    for inputs_name, layout_name, candidates_name in (
        ('original-draw-inputs-v1', 'original-draw-layout-v2', 'original-draw-resource-candidates-v1'),
        ('material-draw-inputs-v2', 'material-draw-layout-v2', 'material-draw-resource-candidates-v2')):
        inputs, layout, candidates = (evidence.receipt(name) for name in (inputs_name, layout_name, candidates_name))
        require(inputs['intakeReceiptSHA256'] == inventory['intakeReceiptSHA256']
                and inputs['effectsReceiptSHA256'] == sha(BAKERY / 'fxc-effects-v1/receipt.json')
                and candidates['inputsReceiptSHA256'] == layout['inputsReceiptSHA256'] == sha(BAKERY / inputs_name / 'receipt.json')
                and candidates['layoutReceiptSHA256'] == sha(BAKERY / layout_name / 'receipt.json'), 'shader-input-chain')
        for value in inputs.get('originalEffects', []):
            require(value['path'] not in effect_hashes or effect_hashes[value['path']] == value['fxcSHA256'], 'original-fxc-family-identity')
            effect_hashes[value['path']] = value['fxcSHA256']
        for value in layout['programs']:
            key = value['programSHA256']
            require(key not in layouts or layouts[key] == value['layout'], 'unique-program-layout')
            layouts[key] = value['layout']
        for passed in inputs['passes']:
            key = passed['fxc'], passed['technique'], passed['passIndex']
            require(key not in passes or passes[key] == passed, 'unique-original-pass')
            passes[key] = passed
            if passed['fxc'] not in used_effects:
                continue
            envelope = envelopes['common.rpf', passed['fxc']]
            require(envelope['entry']['kind'] == 'binary' and passed['fxcSHA256'] == effect_hashes[passed['fxc']], 'fxc-binary-envelope')
            effect = dict(path=passed['fxc'], decodedSHA256=passed['fxcSHA256'], sourceEnvelope=envelope,
                decodedFXCExtractionReused=True, newDecryptionPerformed=False)
            require(passed['fxc'] not in effects or effects[passed['fxc']] == effect, 'same-original-effect')
            effects[passed['fxc']] = effect
            for binding in passed['bindings']:
                require(0 <= binding['offset'] and binding['offset'] + binding['bytes'] <= envelope['entry']['output_bytes'], 'fxc-program-source-range')
        for value in inputs['programs']:
            path = BAKERY / inputs_name / value['file']
            evidence.track(path, value['sha256'])
            data = path.read_bytes()
            require(len(data) == value['bytes'] >= 32 and data[:4] == b'DXBC'
                    and int.from_bytes(data[24:28], 'little') == len(data), 'original-dxbc-byte-envelope')
            key = value['sha256']
            if key not in programs:
                programs[key] = dict(programSHA256=key, stage=value['stage'], bytes=value['bytes'],
                    inputFile=str(path.relative_to(ROOT)), targets={})
            require(programs[key]['stage'] == value['stage'] and programs[key]['bytes'] == value['bytes'], 'same-original-dxbc')
        for value in candidates['programs']:
            key, target = value['programSHA256'], value['target']
            path = BAKERY / candidates_name / target / (key + '.metallib')
            evidence.track(path, value['outputSHA256'])
            require(value['compilerExit'] == 0 and value['stage'] == programs[key]['stage']
                    and target not in programs[key]['targets'], 'compiled-program-identity')
            programs[key]['targets'][target] = dict(libraryFile=str(path.relative_to(ROOT)),
                librarySHA256=value['outputSHA256'], compiledReflectionSHA256=digest(encoded(value['reflection'])),
                resourceArgumentBindingQualified=False)
    recipes_path = BAKERY / 'original-constant-tables-v2/recipes.json'
    evidence.track(recipes_path, constants['artifactSHA256']['recipes.json'])
    recipes = read(recipes_path)
    return dict(evidence=evidence, inventory=inventory, constants=constants, rows=combined['plans'], recipes=recipes,
        materials=material_map, materialProofs=material_proofs, passes=passes, layouts=layouts, programs=programs,
        effects=effects, envelopes=envelopes, textures=texture_records, ddsEntries=dds_entries, textureStops=texture_stops)


def collect(model):
    recipes = {tuple(value[k] for k in IDENTITY): value for value in model['recipes']}
    require(len(recipes) == len(model['recipes']) == len(model['rows']) == 1974, 'complete-unique-original-plan-set')
    texture_index = {}
    for texture in model['textures']:
        texture_index.setdefault(texture['name'].lower(), []).append(texture)
    plans, seen = [], set()
    for row in model['rows']:
        key = tuple(row[k] for k in IDENTITY)
        require(key not in seen, 'duplicate-source-material-plan')
        seen.add(key)
        material = model['materials'][row['resource'], row['materialAddress']]
        plans.append(join_plan(row, recipes[key], material,
            model['passes'][row['effect'], row['technique'], row['passIndex']],
            model['layouts'][row['programSHA256']], model['programs'][row['programSHA256']],
            texture_index, model['ddsEntries']))
    require(seen == set(recipes), 'every-constant-recipe-consumed')
    used_programs = sorted({p['programSHA256'] for p in plans})
    require(len(used_programs) == 50, 'original-consumed-program-set')
    live = Counter(encoded(v) for plan in plans for v in plan['requiredOriginalRuntimeConstants'])
    fields = {(v['buffer'], v['name']) for plan in plans for v in plan['requiredOriginalRuntimeConstants']}
    require(len(fields) == 40 and sorted(fields) == [tuple(v) for v in model['constants']['uniqueRuntimeConstantFields']], 'live-constant-fields-preserved')
    resources = [v for plan in plans for v in plan['resources']]
    require(len(resources) == 2168 and all(v['resolved'] is False and v['selectedFile'] is None for v in resources), 'no-invented-resource-binding')
    named = Counter(v['originalName'] for v in resources if v['kind'] == 'texture'
                    and v['source'] == 'original-material-texture-reference' and not v['originalNull'])
    gaps = dict(scope='Only the two live-recovered common.rpf/x64a.rpf archives and the current extracted material cohort; not the whole game',
        rankedRequirements=[
            dict(rank=1, requirement='Actual original draw/technique/pass and dictionary lookup scope',
                 neededOriginalEvidence='Original runtime draw selection, associated material/geometry and texture-dictionary/streaming ownership; no guest addresses inferred', candidateStagePassPlans=1974),
            dict(rank=2, requirement='Original live constant-buffer bytes', distinctFields=40,
                 neededOriginalEvidence='Each consumed RDEF slot/buffer byte range below from the original running game; preserve padding and the recorded matrix/type convention'),
            dict(rank=3, requirement='Exact named texture assets and lookup provenance',
                 neededOriginalEvidence='Named original dictionary descriptor, name/hash, format/dimensions/mips and graphics bytes, plus original archive/body hashes and lookup scope'),
            dict(rank=4, requirement='Original sampler/render-state meaning and resource argument ABI',
                 neededOriginalEvidence='Interpret preserved original raw FXC state pairs and sampler words against the original backend; bind actual texture/sampler objects to qualified argument-table offsets')],
        liveConstantByteRanges=[dict(json.loads(key), occurrences=count) for key, count in sorted(live.items())],
        namedTextureRequirements=[dict(originalName=name, textureStageOccurrences=count,
            exactNameDictionaryCandidates=texture_index.get(name.lower(), []),
            ddsFileStemCandidates=[v for v in model['ddsEntries'] if PurePosixPath(v['entry']['path']).stem.lower() == name.lower()],
            lookupScopeProven=False) for name, count in named.most_common()],
        sourceMaterialByteRanges=[dict(resource=resource, materialAddress=address, **proof)
            for (resource, address), proof in sorted(model['materialProofs'].items())],
        unpreparedTextureEnvelopes=model['textureStops'],
        metadataOnlyTextureDescriptors=[v for v in model['textures'] if not v['pixelFormatQualifiedByPriorReceipt']],
        unsupportedPixelEnvelopes=[dict(archive=archive, resource=resource, originalPixelStop=stop,
            namedDescriptors=sum(v['archive'] == archive and v['resource'] == resource for v in model['textures']))
            for archive, resource, stop in sorted({(v['archive'], v['resource'], v['originalPixelStop'])
                for v in model['textures'] if not v['pixelFormatQualifiedByPriorReceipt']})],
        encryptedDDSInputs=model['ddsEntries'],
        nullTextureOccurrences=sum(v['kind'] == 'texture' and v.get('originalNull') is True for v in resources),
        liveTextureOccurrences=sum(v['kind'] == 'texture' and v['source'] == 'requires-original-runtime-resource' for v in resources),
        samplerOccurrences=sum(v['kind'] == 'sampler' for v in resources), completeDrawReady=False)
    graph = dict(schema=1, scope=gaps['scope'], materialStagePassDependencies=plans,
        sourceArchiveEnvelopes=[dict(envelopeSHA256=digest(encoded(value)), envelope=value)
            for _, value in sorted(model['envelopes'].items())],
        materials=[dict(resource=resource, materialAddress=address,
            sourceEnvelope=model['envelopes']['x64a.rpf', resource], **model['materialProofs'][resource, address])
            for resource, address in sorted(model['materials'])],
        effects=[model['effects'][name] for name in sorted(model['effects'])],
        shaderPrograms=[model['programs'][key] for key in used_programs], textureDictionaryNames=model['textures'],
        completeDrawReady=False, canPlay=False, actualRuntimeTechniqueSelected=False,
        resourcesResolved=False, gpuResourcesBound=False, gameDrawIssued=False, gameFrameProduced=False)
    summary = dict(materialStagePassDependencies=len(plans), originalMaterials=len(model['materials']),
        originalSourceMaterialEnvelopes=3, originalEffects=len(model['effects']), originalConsumedPrograms=len(used_programs),
        targetLibraries=2 * len(used_programs), knownConstantSpans=model['constants']['knownConstantSpans'],
        liveConstantOccurrences=sum(live.values()), uniqueLiveConstantFields=len(fields), resourceOccurrences=len(resources),
        resourceStatusCounts=dict(Counter(v['dependencyStatus'] for v in resources)),
        pixelSupportedTextureNames=sum(v['pixelFormatQualifiedByPriorReceipt'] for v in model['textures']),
        metadataOnlyTextureNames=sum(not v['pixelFormatQualifiedByPriorReceipt'] for v in model['textures']),
        pixelFormatUnsupportedEnvelopes=len({(v['archive'], v['resource']) for v in model['textures']
                                            if not v['pixelFormatQualifiedByPriorReceipt']}),
        encryptedDDSInputs=len(model['ddsEntries']), unreadableTextureEnvelopes=len(model['textureStops']),
        embeddedTextureDictionaries=sum(p['embeddedTextureDictionary'] != 0 for p in model['materialProofs'].values()),
        fileResolvedTextureBindings=0)
    return graph, gaps, summary
