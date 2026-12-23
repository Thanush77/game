#!/usr/bin/env python3
"""CPU-only original material/RDEF/converter constant-table recipes.

This additive preparation does not allocate a GPU address, assemble a constant
buffer, resolve resources, select a technique or execute a shader. Existing
qualified inputs and production modules are opened read-only.
"""
import argparse
import copy
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sys

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'Reports/local/jsnow-bakery-20261110'
NONE = 0xffffffff
PROFILES = {'sm40-vsps-resource-candidate-v1', 'sm40-vsps-resource-icb-candidate-v1'}
PRIMARY = 'ThirdParty/downloads/madeira/research/dxmt/src/airconv/'
REFERENCES = [PRIMARY + name for name in
              ('airconv_public.h', 'dxbc_converter.cpp', 'air_signature.cpp', 'air_signature.hpp')]


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def uint(value, maximum):
    return type(value) is int and 0 <= value <= maximum


def encoded(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':')) + '\n').encode()


def digest(data):
    return hashlib.sha256(data).hexdigest()


def sha(path):
    return digest(path.read_bytes())


def read(path):
    return json.loads(path.read_bytes())


def name_hash(name):
    # Independently apply the sealed FXC reader's ASCII name identity, without
    # loading production modules or their transitive implementation.
    value = 0
    for byte in name.lower().encode('ascii'):
        value = (value + byte) & 0xffffffff
        value = (value + (value << 10)) & 0xffffffff
        value ^= value >> 6
    value = (value + (value << 3)) & 0xffffffff
    value ^= value >> 11
    return (value + (value << 15)) & 0xffffffff


def constant_table_recipe(row, layout, reflection, material):
    """Describe exact existing offsets; never manufacture buffer contents."""
    plan = row['plan']
    require(row['shaderHash'] == plan['shaderHash'] == material['shader_hash'], 'material-shader-identity')
    require(row['stage'] == plan['stage'] == layout['stage'] == reflection['stage']
            and row['stage'] in ('vertex', 'pixel'), 'constant-table-stage-identity')
    require(layout['model'] == [4, 0] and reflection['version'] == 1
            and reflection['profile'] in PROFILES, 'constant-table-qualified-profile')
    require(reflection['runtimeBindingQualified'] is False
            and reflection['visualEquivalenceQualified'] is False
            and reflection['productionRecipeEnabled'] is False
            and plan['constantBuffersAssembled'] is False
            and plan['completeDrawReady'] is False, 'constant-table-input-scope')
    buffers = layout['buffers']
    require(len(buffers) <= 14 and len(reflection['constants']) == len(buffers), 'constant-table-count')
    by_slot, by_name = {}, {}
    for buffer in buffers:
        slot, name, size = buffer['slot'], buffer['name'], buffer['bytes']
        require(uint(slot, 13) and isinstance(name, str) and name
                and uint(size, 65536) and size > 0 and size % 16 == 0,
                'constant-buffer-bounds')
        require(slot not in by_slot and name not in by_name, 'constant-buffer-duplicate')
        by_slot[slot], by_name[name] = buffer, buffer
    expected = {(r['slot'], r['name']) for r in layout['resources'] if r['type'] == 0}
    require(expected == {(b['slot'], b['name']) for b in buffers}
            and sum(r['type'] == 0 for r in layout['resources']) == len(buffers)
            and all(r['count'] == 1 for r in layout['resources'] if r['type'] == 0),
            'constant-buffer-resource-association')
    constants = {}
    offsets = set()
    for value in reflection['constants']:
        slot, offset = value['slot'], value['qwordOffset']
        require(value['type'] == 0 and uint(slot, 13) and value['flags'] == 1025,
                'constant-table-pointer-profile')
        require(slot not in constants and slot in by_slot, 'constant-table-slot-identity')
        require(uint(offset, 13) and offset < len(buffers), 'constant-table-pointer-bounds')
        require(offset not in offsets, 'constant-table-pointer-overlap')
        constants[slot] = value
        offsets.add(offset)
    require(set(constants) == set(by_slot), 'constant-table-missing-slot')
    # The pinned converter walks std::map cbufferMap in slot order and its
    # dedicated ArgumentBufferBuilder::DefineBuffer returns fieldsType.size().
    # Each field is one pointer, with BUFFER|READ_ACCESS flags. This is a closed
    # recipe for that recorded converter, not a general Metal ABI assumption.
    require([constants[s]['qwordOffset'] for s in sorted(constants)] == list(range(len(buffers))),
            'constant-table-pinned-slot-order')
    require(reflection['constantTable'] == (29 if buffers else NONE)
            and reflection['constantSlotMask'] == sum(1 << slot for slot in constants),
            'constant-table-index-mask')
    parameters = {p['name_hash']: p for p in material['parameters']}
    require(len(parameters) == len(material['parameters']), 'constant-material-duplicate-parameter')
    used, spans, seen = {}, {}, set()
    for buffer in buffers:
        intervals = []
        for variable in buffer['variables']:
            if not variable['flags'] & 2:
                continue
            start, size = variable['startOffset'], variable['bytes']
            key = buffer['name'], variable['name']
            require(key not in used and uint(start, 65536) and uint(size, 65536)
                    and size > 0 and start <= buffer['bytes']
                    and size <= buffer['bytes'] - start, 'constant-used-variable-bounds')
            used[key] = variable
            intervals.append((start, start + size))
        ordered = sorted(intervals)
        require(all(left[1] <= right[0] for left, right in zip(ordered, ordered[1:])),
                'constant-used-variable-overlap')
    for kind, values in (('known', plan['knownConstantSpans']),
                         ('runtime', plan['requiredRuntimeConstants'])):
        for value in values:
            key = value['buffer'], value['name']
            require(key in used and key not in seen, 'constant-span-missing-duplicate-or-unused')
            seen.add(key)
            buffer, variable = by_name[value['buffer']], used[key]
            require(value['slot'] == buffer['slot'] and value['offset'] == variable['startOffset']
                    and value['bytes'] == variable['bytes'], 'constant-span-layout-identity')
            if kind == 'known':
                require(value['source'] == 'original-material-vector'
                        and value['nameHash'] == name_hash(value['name'])
                        and value['nameHash'] in parameters, 'constant-span-original-parameter')
                parameter = parameters[value['nameHash']]
                bits, padding = bytes.fromhex(value['bits']), bytes.fromhex(value['retainedVectorPaddingBits'])
                original = bytes.fromhex(parameter['vector_bits'])
                require(parameter['vector_count'] == 1 and len(original) == 16
                        and len(bits) == value['bytes'] and bits + padding == original,
                        'constant-span-original-bits-padding')
            else:
                require(value['reason'] == 'requires-original-runtime-value', 'constant-runtime-requirement')
            spans[key] = dict(value, type=copy.deepcopy(variable['type']))
    require(seen == set(used), 'constant-span-used-field-coverage')
    recipes = []
    for slot, buffer in sorted(by_slot.items()):
        names = [v['name'] for v in buffer['variables'] if v['flags'] & 2]
        known = [spans[buffer['name'], name] for name in names
                 if 'bits' in spans[buffer['name'], name]]
        runtime = [spans[buffer['name'], name] for name in names
                   if 'bits' not in spans[buffer['name'], name]]
        recipes.append(dict(buffer=buffer['name'], d3dSlot=slot, requiredBufferBytes=buffer['bytes'],
            metalTableBufferIndex=reflection['constantTable'],
            pointerQwordOffset=constants[slot]['qwordOffset'],
            pointerByteOffset=constants[slot]['qwordOffset'] * 8,
            pointerBytes=8, pointerFlags=constants[slot]['flags'],
            knownConstantSpans=known, requiredOriginalRuntimeConstants=runtime,
            originalRuntimeBufferRequired=True, contentsAssembled=False, gpuAddressBound=False))
    return dict(stage=row['stage'], metalTableBufferIndex=reflection['constantTable'],
                pointerTableQwords=len(buffers), pointerTableBytes=8 * len(buffers), buffers=recipes,
                requiredResources=copy.deepcopy(plan['resources']),
                constantTableBytesAssembled=False, constantBufferBytesAssembled=False,
                resourceArgumentTableBound=False, originalRuntimeBuffersCaptured=False,
                completeDrawReady=False)


def fixture():
    field = dict(name='Tint', startOffset=20, bytes=12, flags=2,
                 type=dict(classCode=1, scalarCode=3, rows=1, columns=3, elements=0))
    camera = dict(name='OriginalCamera', startOffset=0, bytes=64, flags=2,
                  type=dict(classCode=2, scalarCode=3, rows=4, columns=4, elements=0))
    plan = dict(shaderHash=9, stage='vertex', knownConstantSpans=[dict(buffer='Owned', slot=13,
        name='Tint', offset=20, bytes=12, nameHash=name_hash('Tint'), source='original-material-vector',
        bits='0000803f0000004000004040', retainedVectorPaddingBits='00008040')],
        requiredRuntimeConstants=[dict(buffer='Camera', slot=1, name='OriginalCamera', offset=0,
            bytes=64, reason='requires-original-runtime-value')], resources=[],
        constantBuffersAssembled=False, completeDrawReady=False)
    row = dict(shaderHash=9, stage='vertex', plan=plan)
    layout = dict(stage='vertex', model=[4, 0], buffers=[
        dict(name='Owned', slot=13, bytes=48, variables=[field]),
        dict(name='Camera', slot=1, bytes=64, variables=[camera])], resources=[
        dict(type=0, name='Owned', slot=13, count=1), dict(type=0, name='Camera', slot=1, count=1)])
    reflection = dict(version=1, stage='vertex', profile='sm40-vsps-resource-candidate-v1',
        constants=[dict(type=0, slot=1, flags=1025, qwordOffset=0),
                   dict(type=0, slot=13, flags=1025, qwordOffset=1)], constantTable=29,
        constantSlotMask=(1 << 1) | (1 << 13), runtimeBindingQualified=False,
        visualEquivalenceQualified=False, productionRecipeEnabled=False)
    material = dict(shader_hash=9, parameters=[dict(name_hash=name_hash('Tint'), vector_count=1,
        vector_bits='0000803f000000400000404000008040')])
    return [row, layout, reflection, material]


def qualify(output, actual):
    controls = []
    owned = fixture()
    result = constant_table_recipe(*owned)
    assert result['pointerTableBytes'] == 16
    assert [(b['d3dSlot'], b['pointerQwordOffset'], b['pointerByteOffset'])
            for b in result['buffers']] == [(1, 0, 0), (13, 1, 8)]
    assert result['buffers'][1]['knownConstantSpans'][0]['bits'] == '0000803f0000004000004040'
    assert result['buffers'][1]['knownConstantSpans'][0]['retainedVectorPaddingBits'] == '00008040'
    assert result['buffers'][0]['requiredOriginalRuntimeConstants'][0]['type']['classCode'] == 2
    controls.append(dict(passed='owned shuffled RDEF buffers preserve sparse D3D slots, dense pointers, matrix requirement and vector padding'))
    empty = copy.deepcopy(owned)
    empty[0]['plan'].update(knownConstantSpans=[], requiredRuntimeConstants=[])
    empty[1].update(buffers=[], resources=[])
    empty[2].update(constants=[], constantTable=NONE, constantSlotMask=0)
    empty[3]['parameters'] = []
    assert constant_table_recipe(*empty)['pointerTableBytes'] == 0
    controls.append(dict(passed='owned constant-free stage retains absent-table sentinel without allocation'))
    (output / 'controls').mkdir()

    def change_consumed_parameter(values):
        selected_hash = values[0]['plan']['knownConstantSpans'][0]['nameHash']
        parameter = next(p for p in values[3]['parameters'] if p['name_hash'] == selected_hash)
        original = bytearray.fromhex(parameter['vector_bits'])
        original[0] ^= 1
        parameter['vector_bits'] = original.hex()

    mutations = {
        'wrongTableIndex': lambda x: x[2].update(constantTable=13),
        'missingReflection': lambda x: x[2].update(constants=[]),
        'wrongReflectedSlot': lambda x: x[2]['constants'][0].update(slot=12),
        'duplicateReflectedSlot': lambda x: x[2]['constants'][1].update(slot=x[2]['constants'][0]['slot']),
        'unsupportedPointerFlags': lambda x: x[2]['constants'][0].update(flags=1),
        'negativePointerOffset': lambda x: x[2]['constants'][0].update(qwordOffset=-1),
        'pointerOutsideTable': lambda x: x[2]['constants'][0].update(qwordOffset=14),
        'overlappingPointerOffsets': lambda x: x[2]['constants'][1].update(qwordOffset=x[2]['constants'][0]['qwordOffset']),
        'swappedPointerOffsets': lambda x: [v.update(qwordOffset=(1 if i == 0 else 0)) for i, v in enumerate(x[2]['constants']) if i < 2],
        'wrongMask': lambda x: x[2].update(constantSlotMask=0),
        'wrongShaderStage': lambda x: x[2].update(stage='pixel'),
        'unqualifiedProfile': lambda x: x[2].update(profile='unqualified'),
        'bufferOverBound': lambda x: x[1]['buffers'][0].update(bytes=65552),
        'duplicateBufferSlot': lambda x: x[1]['buffers'][1].update(slot=x[1]['buffers'][0]['slot']),
        'missingBufferResource': lambda x: x[1]['resources'].clear(),
        'wrongSpanOffset': lambda x: x[0]['plan']['knownConstantSpans'][0].update(offset=1),
        'wrongSpanBits': lambda x: x[0]['plan']['knownConstantSpans'][0].update(bits='00' * 12),
        'wrongSpanParameterHash': lambda x: x[0]['plan']['knownConstantSpans'][0].update(nameHash=0),
        'wrongPadding': lambda x: x[0]['plan']['knownConstantSpans'][0].update(retainedVectorPaddingBits='01020304'),
        'missingKnownField': lambda x: x[0]['plan']['knownConstantSpans'].clear(),
        'missingRuntimeField': lambda x: x[0]['plan']['requiredRuntimeConstants'].clear(),
        'duplicateKnownField': lambda x: x[0]['plan']['knownConstantSpans'].append(copy.deepcopy(x[0]['plan']['knownConstantSpans'][0])),
        'changedMaterialShader': lambda x: x[3].update(shader_hash=0),
        'changedOriginalParameter': change_consumed_parameter,
    }
    for prefix, baseline in [('owned', owned), ('original', actual)]:
        for name, change in mutations.items():
            altered = copy.deepcopy(baseline)
            change(altered)
            path = output / 'controls' / (prefix + '-' + name + '.json')
            path.write_bytes(encoded(altered))
            try:
                constant_table_recipe(*altered)
            except (ValueError, KeyError, TypeError) as error:
                controls.append(dict(rejected=prefix + '-' + name, reason=str(error),
                    alteredInput=str(path.relative_to(output)), alteredInputSHA256=sha(path)))
            else:
                raise AssertionError('Altered evidence admitted: ' + prefix + '-' + name)
    # Preserve internally consistent offsets in both inputs so this control
    # reaches overlap rejection rather than an earlier field-identity failure.
    overlap = copy.deepcopy(owned)
    extra = copy.deepcopy(overlap[1]['buffers'][0]['variables'][0])
    extra.update(name='OverlappingOriginalField', startOffset=24)
    overlap[1]['buffers'][0]['variables'].append(extra)
    overlap[0]['plan']['requiredRuntimeConstants'].append(dict(buffer='Owned', slot=13,
        name=extra['name'], offset=24, bytes=12, reason='requires-original-runtime-value'))
    try:
        constant_table_recipe(*overlap)
    except ValueError as error:
        assert str(error) == 'constant-used-variable-overlap'
        path = output / 'controls/owned-overlappingUsedFields.json'
        path.write_bytes(encoded(overlap))
        controls.append(dict(rejected='owned-overlappingUsedFields', reason=str(error),
            alteredInput=str(path.relative_to(output)), alteredInputSHA256=sha(path)))
    else:
        raise AssertionError('Overlapping consumed variables admitted')
    return controls


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    output = args.output.resolve()
    output.relative_to(ROOT / 'Reports/local')
    output.mkdir(parents=True, exist_ok=False)
    output.chmod(0o700)
    (output / 'sources').mkdir()
    (output / 'sources' / Path(__file__).name).write_bytes(Path(__file__).read_bytes())
    tracked = {}
    report = dict(status='INCOMPLETE', startedUTC=datetime.now(timezone.utc).isoformat(),
        inputSHA256=tracked, sourceSHA256={str(Path(__file__).resolve().relative_to(ROOT)): sha(Path(__file__))},
        controls=[], originalAssetsModified=False, productionModulesModified=False,
        originalValuesInvented=False, constantBufferBytesAssembled=False,
        gpuResourcesBound=False, gpuExecuted=False, gameDrawIssued=False, gameFrameProduced=False,
        actualRuntimeTechniqueSelectionQualified=False, phoneUsed=False,
        fps120Qualified=False, phone10PercentQualified=False)

    def track(path, expected=None):
        require(path.is_file() and not path.is_symlink(), 'regular-evidence-file-required:' + str(path))
        value = sha(path)
        require(expected is None or value == expected, 'evidence-hash:' + str(path))
        relative = str(path.resolve().relative_to(ROOT))
        require(relative not in tracked or tracked[relative] == value, 'changed-evidence:' + relative)
        tracked[relative] = value
        return value

    def receipt(folder):
        path = BASE / folder / 'receipt.json'
        track(path)
        value = read(path)
        for name, value_hash in value.get('sourceSHA256', {}).items():
            track(ROOT / name, value_hash)
        for name, value_hash in value.get('artifactSHA256', {}).items():
            track(path.parent / name, value_hash)
        return value

    try:
        materials = receipt('original-static-materials-v2')
        combined = receipt('all-material-pass-bindings-v1')
        require(combined['status'] == 'ORIGINAL_THREE_FAMILY_MATERIAL_PASSES_BOUND_DYNAMIC_INPUTS_EXPLICIT_NOT_RENDERED',
                'qualified-material-plans-required')
        for name, value_hash in combined['inputReceiptSHA256'].items():
            track(ROOT / name, value_hash)
        compiler_receipts = []
        layouts, compiled, passes = {}, {}, {}
        for inputs_name, layout_name, candidate_name, compiler_name in (
            ('original-draw-inputs-v1', 'original-draw-layout-v2', 'original-draw-resource-candidates-v1', 'resource-shader-compiler-v2'),
            ('material-draw-inputs-v2', 'material-draw-layout-v2', 'material-draw-resource-candidates-v2', 'immediate-resource-compiler-v1')):
            inputs, layout, candidates = receipt(inputs_name), receipt(layout_name), receipt(candidate_name)
            compiler_path = BASE / compiler_name / 'receipt.json'
            track(compiler_path, candidates['compilerReceiptSHA256'])
            compiler_receipts.append(read(compiler_path))
            require(layout['inputsReceiptSHA256'] == candidates['inputsReceiptSHA256'] == sha(BASE / inputs_name / 'receipt.json')
                    and candidates['layoutReceiptSHA256'] == sha(BASE / layout_name / 'receipt.json')
                    and inputs['intakeReceiptSHA256'] == materials['intakeReceiptSHA256'], 'qualified-input-chain')
            require(candidates['status'] == 'ACTUAL_ORIGINAL_GTA_DRAW_STAGES_COMPILED_AND_RESOURCE_REGISTERS_CHECKED_NOT_RENDERED',
                    'qualified-compiled-candidates-required')
            for source in inputs['passes']:
                key = source['fxc'], source['technique'], source['passIndex']
                require(key not in passes or passes[key] == source, 'duplicate-original-pass')
                passes[key] = source
            for source in layout['programs']:
                key = source['programSHA256']
                require(key not in layouts or layouts[key] == source['layout'], 'duplicate-original-layout')
                layouts[key] = source['layout']
            for source in candidates['programs']:
                key = source['programSHA256'], source['target']
                require(source['compilerExit'] == 0 and key not in compiled, 'missing-or-duplicate-compiled-stage')
                require(source['target'] in ('ios', 'macos')
                        and source['reflection']['target'] == ('ios18.0-metal3.1' if source['target'] == 'ios' else 'macos14.4-metal3.1')
                        and source['stage'] == layouts[source['programSHA256']]['stage'], 'compiled-target-stage')
                library = BASE / candidate_name / source['target'] / (source['programSHA256'] + '.metallib')
                track(library, source['outputSHA256'])
                require(library.stat().st_size == source['outputBytes'] == source['reflection']['bytes']
                        and 88 <= source['outputBytes'] <= 16 * 1048576, 'compiled-library-length')
                compiled[key] = source
        for name in REFERENCES:
            expected = {c['sourceSHA256'][name] for c in compiler_receipts}
            require(len(expected) == 1, 'primary-reference-version')
            track(ROOT / name, expected.pop())
        material_map = {(m['resource'], m['address']): m for m in materials['materials']}
        require(len(material_map) == len(materials['materials']), 'duplicate-original-material')
        recipes, seen = [], set()
        actual = None
        for row in combined['plans']:
            identity = tuple(row[k] for k in ('resource', 'materialAddress', 'effect', 'technique', 'passIndex', 'programSHA256', 'stage'))
            require(identity not in seen, 'duplicate-material-pass-stage')
            seen.add(identity)
            source = passes[row['effect'], row['technique'], row['passIndex']]
            require(any(b['sha256'] == row['programSHA256'] and b['stage'] == row['stage']
                        for b in source['bindings']), 'original-pass-stage-identity')
            layout, material = layouts[row['programSHA256']], material_map[row['resource'], row['materialAddress']]
            target_recipes = {}
            for target in ('ios', 'macos'):
                source = compiled[row['programSHA256'], target]
                result = constant_table_recipe(row, layout, source['reflection'], material)
                target_recipes[target] = dict(recipe=result, librarySHA256=source['outputSHA256'],
                    compiledReflectionSHA256=digest(encoded(source['reflection'])))
            require(target_recipes['ios']['recipe'] == target_recipes['macos']['recipe'], 'cross-target-constant-layout')
            recipes.append(dict(**{k: v for k, v in row.items() if k != 'plan'},
                originalPlanSHA256=digest(encoded(row['plan'])), targets=target_recipes))
            if actual is None and row['stage'] == 'vertex' and row['effect'].endswith('/default.fxc'):
                actual = [row, layout, compiled[row['programSHA256'], 'macos']['reflection'], material]
        require(len(recipes) == 1974 and actual is not None, 'complete-extracted-material-plan-coverage')
        report['controls'] = qualify(output, actual)
        first = recipes[0]['targets']['macos']['recipe']
        common = next(b for b in first['buffers'] if b['buffer'] == 'common_locals')
        require((common['d3dSlot'], common['pointerQwordOffset'], common['pointerByteOffset']) == (13, 4, 32),
                'original-default-independent-sparse-slot-example')
        fields = sorted({(c['buffer'], c['name']) for p in recipes for b in p['targets']['macos']['recipe']['buffers']
                         for c in b['requiredOriginalRuntimeConstants']})
        known = sum(len(b['knownConstantSpans']) for p in recipes for b in p['targets']['macos']['recipe']['buffers'])
        require(known == combined['knownConstantSpans'] == 9534
                and fields == [tuple(x) for x in combined['uniqueRuntimeConstantFields']] and len(fields) == 40,
                'exact-known-and-missing-material-fields')
        (output / 'recipes.json').write_bytes(encoded(recipes))
        report.update(materialStagePassRecipes=len(recipes), targetRecipes=2 * len(recipes),
            distinctOriginalPrograms=len({p['programSHA256'] for p in recipes}), knownConstantSpans=known,
            uniqueRuntimeConstantFields=fields,
            bufferPointerRecipes=sum(len(p['targets']['macos']['recipe']['buffers']) for p in recipes),
            originalDefaultExample=dict(d3dSlot=13, metalTableBufferIndex=29, pointerQwordOffset=4, pointerByteOffset=32),
            abiScope='Pinned SM4 converter constant-pointer table only; resource argument ABI not qualified')
        for name, value_hash in tracked.items():
            require(sha(ROOT / name) == value_hash, 'evidence-changed-during-qualification:' + name)
        report['status'] = 'ORIGINAL_MATERIAL_RDEF_MAC_IOS_CONSTANT_POINTER_RECIPES_QUALIFIED_NOT_BOUND_OR_RENDERED'
    except BaseException as error:
        report['failure'] = type(error).__name__ + ': ' + str(error)
        raise
    finally:
        report['finishedUTC'] = datetime.now(timezone.utc).isoformat()
        report['artifactSHA256'] = {str(path.relative_to(output)): sha(path) for path in output.rglob('*')
                                    if path.is_file() and path.name != 'receipt.json'}
        (output / 'receipt.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps({k: report[k] for k in ('status', 'materialStagePassRecipes', 'targetRecipes',
        'distinctOriginalPrograms', 'knownConstantSpans', 'bufferPointerRecipes')}, sort_keys=True))


if __name__ == '__main__':
    main()
