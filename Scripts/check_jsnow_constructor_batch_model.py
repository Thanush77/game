#!/usr/bin/env python3
"""Independent CPU-only constructor merge/profile/prepared-model checks.

Never invokes PreparePE, a decoder, compiler, native program or device. Without
--prepared, qualify the existing isolated profile and owned merge controls now.
With --prepared, also inspect that completed output, its exact captured sources,
prior operations/guards, compiled-unit bodies and original live-table roots.
"""
import argparse
import ast
import copy
import hashlib
import json
from pathlib import Path
import re
import struct

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'Reports/local/jsnow-gta-intake-20261109'
COMPILER = 'jsnow/Compiler/PreparePE.py'
BLOCK = re.compile(r'static __attribute__\(\(noinline\)\) int (block_prepared_[a-z0-9]+)\(JNPreparedCPU \*out\) \{\n.*?\n\}', re.S)
PROFILE = dict(maximumWindows=512, maximumRoots=8192, maximumCapturedBytes=2097152,
               maximumStaticInstructions=65536, defaultLimitsUnchanged=True, runtimeLimitsChanged=False)


def require(value, message):
    if not value:
        raise ValueError(message)


def read(path):
    return json.loads(Path(path).read_bytes())


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def sha(path):
    result = hashlib.sha256()
    with Path(path).open('rb') as source:
        for chunk in iter(lambda: source.read(1048576), b''):
            result.update(chunk)
    return result.hexdigest()


def encoded(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':')) + '\n').encode()


def verify_files(folder, receipt):
    for name, expected in receipt.get('artifactSHA256', {}).items():
        require(sha(folder / name) == expected, 'artifact-sha256:' + name)
    for name, expected in receipt.get('sourceSHA256', {}).items():
        require(sha(ROOT / name) == expected, 'source-sha256:' + name)


def atomic_union(sources):
    """Independent endpoint sweep; every output interval must have actual bytes."""
    require(sources, 'captured-source-required')
    for start, data in sources:
        require(type(start) is int and start >= 0 and type(data) is bytes and data, 'source-span')
    edges = sorted({edge for start, data in sources for edge in (start, start + len(data))})
    result = []
    for lo, hi in zip(edges, edges[1:]):
        containing = [(start, data) for start, data in sources if start <= lo and hi <= start + len(data)]
        if not containing:
            continue
        first_start, first_data = containing[0]
        value = first_data[lo - first_start:hi - first_start]
        require(all(data[lo - start:hi - start] == value for start, data in containing), 'captured-source-conflict')
        if result and result[-1][0] + len(result[-1][1]) == lo:
            result[-1] = (result[-1][0], result[-1][1] + value)
        else:
            result.append((lo, value))
    return result


def span_bytes(spans, start, count):
    value, cursor = bytearray(), start
    for lo, data in spans:
        if lo <= cursor < lo + len(data):
            end = min(start + count, lo + len(data))
            value.extend(data[cursor - lo:end - lo]);cursor = end
            if cursor == start + count:
                return bytes(value)
    raise ValueError('uncaptured-gap-or-range:' + hex(start))


def validate_merge(sources, operations, windows, provenance):
    union = atomic_union(sources)
    require(type(provenance) is str and re.fullmatch('[0-9a-f]{64}', provenance), 'merge-provenance')
    require(0 < len(windows) <= 512, 'merged-window-count')
    spans, last = [], -1
    for window in windows:
        require(set(window) == {'rva', 'hex', 'provenanceSHA256'}, 'merged-window-fields')
        start, raw = window['rva'], bytes.fromhex(window['hex'])
        require(type(start) is int and start >= last and 0 < len(raw) <= 4096, 'merged-disjoint-window-bounds')
        require(window['provenanceSHA256'] == provenance, 'merged-window-ledger-binding')
        require(span_bytes(union, start, len(raw)) == raw, 'merged-invented-or-changed-bytes')
        spans.append((start, raw));last = start + len(raw)
    require(sum(len(raw) for _, raw in spans) == sum(len(raw) for _, raw in union) <= 2097152,
            'merged-source-union-must-be-exact')
    preserved = 0
    for address, operation in operations.items():
        lo, hi = int(address), int(address) + operation['length']
        require(hi > lo, 'old-operation-length')
        intersections = [(start, raw) for start, raw in spans if max(start, lo) < min(start + len(raw), hi)]
        if not intersections:
            continue
        require(any(start <= lo and hi <= start + len(raw) for start, raw in spans), 'old-operation-split:' + address)
        if 'guardExpectedBytes' in operation:
            expected = bytes.fromhex(operation['guardExpectedBytes'])
            require(len(expected) == operation['length'] and span_bytes(spans, lo, len(expected)) == expected,
                    'old-operation-guard-bytes:' + address)
        preserved += 1
    return dict(windows=len(windows), capturedBytes=sum(len(raw) for _, raw in spans),
                indivisiblePriorSpansPreserved=preserved, inventedGapBytes=False, overlapConflicts=False)


def profile_model(model):
    design, qualified = model['design'], model['qualified']
    require(design['status'] == 'ISOLATED_CONSTRUCTOR_STATIC_INTAKE_PROFILE_DESIGNED_NOT_QUALIFIED_OR_ACTIVE', 'profile-design-status')
    require(qualified['status'] == 'ISOLATED_CONSTRUCTOR_STATIC_PROFILE_DEFAULT_GRAPH_AND_8192_GUARDED_OWNED_ROOTS_QUALIFIED_NOT_NATIVE_GAMEPLAY', 'profile-qualification-status')
    require(not qualified.get('failure') and qualified['designSHA256'] == model['designSHA256'], 'qualified-design-binding')
    require(digest(model['active'].encode()) == design['activeSourceSHA256'] == qualified['activeSourceSHA256'], 'active-validator-binding')
    require(digest(model['candidate'].encode()) == design['candidateSHA256'] == qualified['candidateSHA256'], 'candidate-validator-binding')
    # Independently restrict the complete source delta to the explicit profile:
    # signature, policy validation/limits and conditional manifest metadata.
    expected = model['active']
    replacements = [
        ('execution_window_byte_limit=65536):', 'execution_window_byte_limit=65536,constructor_intake_profile=False):'),
        ('    if type(execution_window_byte_limit) is not int or not 1<=execution_window_byte_limit<=262144:',
         '    if type(constructor_intake_profile) is not bool:\n        raise ValueError("Explicit boolean constructor intake profile required")\n'
         '    if constructor_intake_profile and not (large_image and partial and entry_startup and not allow_exports and program_namespace is None):\n'
         '        raise ValueError("Constructor intake requires explicit large-image partial entry-startup preparation")\n'
         '    window_limit=512 if constructor_intake_profile else 64\n    root_limit=8192 if constructor_intake_profile else 64\n'
         '    byte_limit=2097152 if constructor_intake_profile else 262144\n'
         '    if type(execution_window_byte_limit) is not int or not 1<=execution_window_byte_limit<=byte_limit:'),
        ('len(execution_windows)>64):', 'len(execution_windows)>window_limit):'),
        ('raise ValueError("At most64 bounded code windows required")', 'raise ValueError("At most%d bounded code windows required" % window_limit)'),
        ('len(execution_entry_roots)>64):', 'len(execution_entry_roots)>root_limit):'),
        ('raise ValueError("At most64 explicit execution entry roots required")', 'raise ValueError("At most%d explicit execution entry roots required" % root_limit)'),
        ('    (output / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\\n")',
         '    if constructor_intake_profile:\n'
         '        manifest["constructorIntakeStaticProfile"]={"maximumWindows":512,"maximumRoots":8192,"maximumCapturedBytes":2097152,"maximumStaticInstructions":65536,"defaultLimitsUnchanged":True,"runtimeLimitsChanged":False}\n'
         '    (output / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\\n")')]
    for old, new in replacements:
        require(expected.count(old) == 1, 'exact-profile-source-location')
        expected = expected.replace(old, new)
    require(model['candidate'] == expected, 'profile-only-source-delta')
    for key in ('activeCompilerChanged', 'runtimeChanged', 'nativeExecutionAllowanceChanged', 'codeAdmitted'):
        require(design[key] is False, key)
    require(design['staticInstructionCeilingUnchanged'] == 65536, 'profile-static-ceiling')
    require(qualified['nativeExecutionPerformed'] is False and qualified['phoneUsed'] is False, 'profile-not-executed')
    require(qualified['allOwned8192MovAndReturnPairsByteGuarded'] is True, 'owned-scale-guards')
    controls = qualified['controls']
    require(len(controls) == 15 and len({v['case'] for v in controls}) == 15, 'owned-profile-controls')
    for value in controls:
        require(value['expectedRejection'] in model['controlErrors'][value['case']], 'owned-rejection-evidence')
    default, same, scale = (model[key] for key in ('default', 'same', 'scale'))
    require({k: v for k, v in default.items() if k != 'sourceSHA256'} ==
            {k: v for k, v in same.items() if k != 'sourceSHA256'}, 'default-manifest-preserved')
    require(same['sourceSHA256'] == dict(default['sourceSHA256'], **{COMPILER: design['candidateSHA256']}), 'default-source-delta-only-validator')
    require(scale['constructorIntakeStaticProfile'] == PROFILE and scale['maximumStaticInstructions'] == 65536,
            'explicit-scale-profile-metadata')
    require(scale['preparedInstructionGuardVersion'] == 2 and scale['runtimeCodeGeneration'] is False
            and scale['interpreterFallbackAvailable'] is False, 'scale-no-fallback')
    require(len(scale['executionEntryRoots']) == 8192 and len(scale['executionCodeWindows']) == 128, 'owned-scale-count')
    options = model['scaleOptions']
    require(options['constructor_intake_profile'] is True and options['maximum_instructions'] == 65536, 'owned-explicit-profile-option')
    windows, roots = options['execution_windows'], options['execution_entry_roots']
    require(scale['executionEntryRoots'] == roots, 'owned-scale-root-identity')
    raw = model['ownedCode']
    require(len(raw) == 131072, 'owned-code-extent')
    for index in range(8192):
        address = 0x6000 + index * 16
        require(raw[index * 16:index * 16 + 6] == b'\xb8' + index.to_bytes(4, 'little') + b'\xc3', 'owned-original-code')
        for at, code in ((address, raw[index * 16:index * 16 + 5]), (address + 5, b'\xc3')):
            operation = scale['operations'][str(at)]
            require(operation['bytes'] == operation['guardExpectedBytes'] == code.hex()
                    and operation.get('control') != 'unsupported', 'owned-scale-operation')
    merge = validate_merge([(0x6000, raw)], {k: v for k, v in scale['operations'].items()
        if 0x6000 <= int(k) < 0x26000}, windows, model['ownedSHA256'])
    return dict(ownedRoots=8192, ownedGuardedMovReturnPairs=8192, unchangedDefaultManifest=True,
        defaultGeneratedSourcesByteIdentical=model['defaultSourcesIdentical'],
        candidateChangeOnlyExplicitStaticValidation=True, nativeExecutionAllowanceChanged=False, **merge)


def load_profile():
    folder = BASE / 'constructor-static-profile-design-v1'
    qualified_folder = BASE / 'constructor-static-profile-qualified-v1'
    design, qualified = read(folder / 'design.json'), read(qualified_folder / 'receipt.json')
    verify_files(folder, design);verify_files(qualified_folder, qualified)
    for name, expected in design['originalFilesSHA256'].items():
        require(sha(ROOT / name) == expected, 'active-original-source:' + name)
        candidate_expected = design['candidateSHA256'] if name == COMPILER else expected
        require(sha(folder / 'compiler-tree' / name) == candidate_expected, 'isolated-source:' + name)
    default, same, scale = (read(qualified_folder / name / 'manifest.json') for name in
                            ('default-base', 'default-candidate', 'scale-candidate'))
    identical = True
    for path in (qualified_folder / 'default-base').rglob('*'):
        if path.is_file() and path.name != 'manifest.json':
            identical &= path.read_bytes() == (qualified_folder / 'default-candidate' / path.relative_to(qualified_folder / 'default-base')).read_bytes()
    require(identical, 'default-generated-source-byte-identity')
    options = read(qualified_folder / 'scale-candidate.options.json')
    code = b''.join(bytes.fromhex(window['hex']) for window in options['execution_windows'])
    return dict(design=design, qualified=qualified, designSHA256=sha(folder / 'design.json'),
        active=(ROOT / COMPILER).read_text(), candidate=(folder / 'compiler-tree' / COMPILER).read_text(),
        default=default, same=same, scale=scale, scaleOptions=options, ownedCode=code,
        ownedSHA256=sha(qualified_folder / 'OwnedConstructorScale.exe'), defaultSourcesIdentical=identical,
        controlErrors={v['case']: (qualified_folder / (v['case'] + '.stderr')).read_text() for v in qualified['controls']})


def functions(text):
    matches = list(BLOCK.finditer(text))
    result = {match[1]: match[0] for match in matches}
    require(len(result) == len(matches), 'unique-native-function-name')
    return result


def prepared_model(model):
    old, new, recipe, prior, windows = (model[key] for key in ('old', 'new', 'recipe', 'prior', 'windows'))
    require(recipe['status'] == 'ORIGINAL_LIVE_CONSTRUCTOR_BATCH_PARTIALLY_PREPARED_NOT_EXECUTED'
            and not recipe.get('failure'), 'completed-batch-preparation')
    require(recipe['nativeExecutionBoundsChanged'] is False and recipe['runtimeChanged'] is False
            and recipe['activeCompilerChanged'] is False and recipe['decoderAndInstructionEmittersUnchanged'] is True,
            'preparation-scope')
    require(recipe['previousPreparationReceiptSHA256'] == model['priorSHA256'], 'prior-preparation-binding')
    require(recipe['candidateDesignSHA256'] == model['profile']['designSHA256']
            and recipe['candidateQualificationSHA256'] == model['qualificationSHA256'], 'prepared-profile-binding')
    require(recipe['codeProvenanceSHA256'] == model['ledgerSHA256'], 'prepared-ledger-binding')
    proof = validate_merge(model['sources'], old['operations'], windows, model['ledgerSHA256'])
    require(recipe['windows'] == proof['windows'] and recipe['capturedBytes'] == proof['capturedBytes'], 'prepared-merge-count')
    require(new['constructorIntakeStaticProfile'] == PROFILE and new['maximumStaticInstructions'] == 65536
            and recipe['staticInstructionCeilingUnchanged'] == 65536, 'prepared-profile-policy')
    require(new['preparedInstructionGuardVersion'] == 2 and new['runtimeCodeGeneration'] is False
            and new['interpreterFallbackAvailable'] is False, 'prepared-guard-policy')
    require(new['binaryAssets'] == old['binaryAssets'], 'prepared-original-assets')
    changing = {'reachableInstructions', 'operations', 'sourceSHA256', 'generatedSourceSHA256',
        'executionWindowByteLimit', 'executionCodeWindows', 'executionEntryRoots', 'constructorIntakeStaticProfile',
        'directFunctionCalls', 'indirectFunctionCalls', 'returnSites', 'nativeDispatchGroups', 'translationUnits',
        'unsupportedInstructions', 'nativeStateProjection'}
    require(set(new) == set(old) | {'constructorIntakeStaticProfile'}, 'prepared-manifest-fields')
    for key in set(old) - changing:
        require(new[key] == old[key], 'unchanged-manifest:' + key)
    require(new['reachableInstructions'] == len(new['operations']) <= 65536, 'bounded-prepared-operations')
    require(new['sourceSHA256'] == dict(old['sourceSHA256'], **{COMPILER: model['profile']['design']['candidateSHA256']}), 'prepared-source-delta')
    require(new['executionEntryRoots'] == model['roots'] and model['roots'][:len(model['oldRoots'])] == model['oldRoots'], 'prior-roots-exact-prefix')
    require(model['roots'][len(model['oldRoots']):] == recipe['onlyNewEntryRootsAdded'], 'only-selected-roots-added')
    require(recipe['priorEntryRoots'] == model['oldRoots'], 'prior-root-receipt')
    require(len(model['roots']) == len({r['rva'] for r in model['roots']}) <= 8192, 'unique-prepared-roots')
    spans = [(w['rva'], bytes.fromhex(w['hex'])) for w in windows]
    expected_metadata = [dict(rva=lo, bytes=len(raw), sha256=digest(raw), provenanceSHA256=model['ledgerSHA256']) for lo, raw in spans]
    require(new['executionCodeWindows'] == expected_metadata, 'prepared-window-metadata')
    require(new['executionWindowByteLimit'] == proof['capturedBytes'], 'prepared-window-byte-budget')
    selected = model['table'][:recipe['selectedOriginalTableEntries']]
    require(4 <= len(selected) <= 128 and recipe['originalTableTargetCount'] == 8061, 'bounded-original-table-subset')
    expected_roots, seen = list(model['oldRoots']), {r['rva'] for r in model['oldRoots']}
    for index, entry in enumerate(selected):
        require(entry['tableIndex'] == index, 'original-table-slot-order')
        address = int(entry['entry'], 16) - 0x140000000
        require(span_bytes(spans, address, 1), 'selected-root-captured')
        if address not in seen:
            expected_roots.append(dict(rva=address, provenanceSHA256=model['inspectionSHA256']));seen.add(address)
    require(model['roots'] == expected_roots, 'exact-selected-original-table-roots')
    ignored = {'codeWindowSHA256'}
    semantic = lambda op: {k: v for k, v in op.items() if k not in ignored}
    supported, real_isa, placeholders, boundaries, hashes, strengthened = 0, 0, [], [], [], []
    for address, operation in old['operations'].items():
        current = new['operations'][address]
        if semantic(operation) == semantic(current):
            supported += operation.get('control') != 'unsupported'
            real_isa += operation.get('control') == 'unsupported' and not operation.get('codeWindowRequired') and not operation.get('codeWindowBoundary')
            if current != operation:
                hashes.append(address)
            continue
        if operation.get('control') != 'unsupported' and 'guardExpectedBytes' not in operation:
            require({k: v for k, v in current.items() if k not in ('codeWindowSHA256', 'guardExpectedBytes')} ==
                    {k: v for k, v in operation.items() if k != 'codeWindowSHA256'}, 'strengthened-guard-semantics:' + address)
            require(current['guardExpectedBytes'] == operation['bytes'] == model['originalGuardBytes'][address],
                    'strengthened-guard-original-file-bytes:' + address)
            strengthened.append(address);supported += 1
            continue
        require(operation.get('control') == 'unsupported'
                and (operation.get('codeWindowRequired') or operation.get('codeWindowBoundary')), 'old-real-isa-or-supported-operation-changed:' + address)
        require('guardExpectedBytes' in current, 'coverage-replacement-guard')
        if operation.get('codeWindowBoundary'):
            require(current['guardExpectedBytes'].startswith(operation['guardExpectedBytes']), 'old-boundary-prefix-changed')
            boundaries.append(address)
        else:
            placeholders.append(address)
    require(recipe['priorSupportedOperationsSemanticallyIdentical'] == supported, 'old-supported-count')
    for address, operation in new['operations'].items():
        if 'guardExpectedBytes' not in operation:
            continue
        expected = bytes.fromhex(operation['guardExpectedBytes']);at = int(address)
        require(len(expected) == operation['length'] and span_bytes(spans, at, len(expected)) == expected, 'new-guard-captured-bytes')
        require(sum(lo <= at and at + len(expected) <= lo + len(raw) and operation['codeWindowSHA256'] == digest(raw)
                    for lo, raw in spans) == 1, 'new-guard-one-window')
    inherited = {entry['function'] for entry in prior['projectionFunctions']}
    for key in ('projectionFunctions', 'projectionQualification', 'projectionParentPath'):
        require(recipe[key] == prior[key], 'old-projection-recipe:' + key)
    require(len(inherited) == recipe['inheritedProjectedFunctions'] == 2825, 'projected-function-count')
    old_functions, new_functions, units = (model[key] for key in ('oldFunctions', 'newFunctions', 'unitFunctions'))
    require(all(new_functions.get(name) == body == units.get(name) for name, body in old_functions.items()), 'all-old-native-bodies-preserved')
    require(new_functions == units, 'aggregate-and-compiled-unit-functions-match')
    full = sorted(set(new_functions) - inherited)
    require(all('    JNPreparedCPU local=*out,*s=&local;' in new_functions[name] for name in full), 'full-state-body-retained')
    require(new['nativeStateProjection'] == dict(old['nativeStateProjection'], parentReceiptSHA256=model['priorSHA256'],
        inheritedByteIdenticalFunctions=True, newFunctionBodiesUseOriginalFullStateCopy=full), 'prepared-projection-manifest')
    require(recipe['explicitUnsupportedStops'] == new['unsupportedInstructions'], 'explicit-unsupported-stops')
    return dict(**proof, oldSupportedOperationsCompared=supported, oldRealUnsupportedISACompared=real_isa,
        oldOperationsComparisonIgnoresOnly='codeWindowSHA256', coveredPlaceholdersReplaced=placeholders,
        boundaryStopsExpanded=boundaries, oldOperationWindowDigestsChanged=len(hashes),
        priorOriginalFileOperationsWithStrengthenedCapturedGuards=strengthened,
        oldScalarBodiesCompared=len(old_functions), projectedBodiesCompared=2825,
        newPreparedInstructions=new['reachableInstructions'], selectedOriginalTableEntries=len(selected),
        originalExecutionProven=False)


def load_prepared(folder, profile):
    """Read completed preparation only; do not inspect an active native lane."""
    folder = folder.resolve();folder.relative_to(BASE)
    recipe = read(folder / 'receipt.json')
    require(recipe['status'] == 'ORIGINAL_LIVE_CONSTRUCTOR_BATCH_PARTIALLY_PREPARED_NOT_EXECUTED', 'only-completed-preparation')
    verify_files(folder, recipe)
    prior_folder = BASE / 'gta-stream-vtable-code-v1'
    prior = read(prior_folder / 'receipt.json')
    for name, expected in prior['artifactSHA256'].items():
        require(sha(prior_folder / name) == expected, 'prior-artifact:' + name)
    old, new = read(prior_folder / 'prepared/manifest.json'), read(folder / 'prepared/manifest.json')
    require(sha(prior_folder / 'prepared/manifest.json') == prior['manifestSHA256'], 'prior-manifest-sha256')
    require(sha(folder / 'prepared/manifest.json') == recipe['manifestSHA256'], 'new-manifest-sha256')
    capture_path = BASE / 'gta-constructor-dependencies-startup-v1/receipt.json'
    capture = read(capture_path)
    require(capture['status'] == 'ORIGINAL_GTA_CONSTRUCTOR_DEPENDENCIES_CAPTURED_SAME_EXECUTION_BOUNDARY_NOT_GAMEPLAY'
            and not capture.get('failure'), 'completed-dependency-capture')
    require(recipe['captureReceiptSHA256'] == sha(capture_path) and capture['preparedReceiptSHA256'] == sha(prior_folder / 'receipt.json'), 'actual-capture-lineage')
    require(capture['result'] == read(capture_path.parent / 'reentry.stdout'), 'raw-capture-result-identical')
    for name, expected in capture['artifactSHA256'].items():
        require(sha(capture_path.parent / name) == expected, 'capture-artifact:' + name)
    original = Path(capture['localInputBinding']['files'][0]['localPreparationFile'])
    require(sha(original) == old['inputSHA256'] == capture['gameSHA256'], 'unchanged-original-executable')
    # Read only the original PE header to independently intersect executable
    # sections. No initialized image, decoder or code preparation is created.
    with original.open('rb') as source:
        source.seek(0x3c);nt = int.from_bytes(source.read(4), 'little')
        source.seek(nt);header = source.read(24)
        require(header[:4] == b'PE\0\0', 'original-pe-signature')
        count, optional_bytes = int.from_bytes(header[6:8], 'little'), int.from_bytes(header[20:22], 'little')
        optional = source.read(optional_bytes)
        require(1 <= count <= 96 and int.from_bytes(optional[:2], 'little') == 0x20b, 'original-pe-header-profile')
        base = int.from_bytes(optional[24:32], 'little')
        section_raw = source.read(count * 40)
    require(base == 0x140000000 and len(section_raw) == count * 40, 'original-pe-section-bounds')
    sections, file_sections = [], []
    for index in range(count):
        raw = section_raw[index * 40:(index + 1) * 40]
        virtual, rva, disk_bytes, disk_at = struct.unpack_from('<IIII', raw, 8)
        flags = int.from_bytes(raw[36:40], 'little')
        file_sections.append((rva, disk_bytes, disk_at))
        if flags & 0x60000000 == 0x60000000:
            sections.append((rva, rva + max(virtual, disk_bytes)))
    original_guard_bytes = {}
    with original.open('rb') as source:
        for address, operation in old['operations'].items():
            current = new['operations'].get(address, {})
            if 'guardExpectedBytes' in operation or 'guardExpectedBytes' not in current:
                continue
            at, length = int(address), operation['length']
            matching = [(lo, size, disk) for lo, size, disk in file_sections if lo <= at and at + length <= lo + size]
            require(len(matching) == 1, 'strengthened-guard-original-file-range')
            lo, _, disk = matching[0];source.seek(disk + at - lo)
            original_guard_bytes[address] = source.read(length).hex()
    sources, ledger_spans = [], []
    for window in read(prior_folder / 'execution-windows.json'):
        raw = bytes.fromhex(window['hex']);sources.append((window['rva'], raw))
        ledger_spans.append(dict(kind='preserved-prepared-window', rva=window['rva'], bytes=len(raw), sha256=digest(raw),
            priorProvenanceSHA256=window['provenanceSHA256'], preparationReceiptSHA256=sha(prior_folder / 'receipt.json')))
    views = list(capture['result']['constructorIntakeAtStop']['windows'])
    for batch in capture['result']['constructorDependencyIntakeAtStop']['batches']:
        views.extend(batch['constructorIntakeAtStop']['windows'])
    for view in views:
        window = view['window']
        if not view['requestAdmitted'] or not window['readable']:
            require(window['hex'] == '', 'denied-read-no-payload')
            continue
        raw = bytes.fromhex(window['hex']);address = int(window['address'], 16) - base
        require(len(raw) == window['bytes'], 'actual-readable-capture-length')
        for section_lo, section_hi in sections:
            lo, hi = max(address, section_lo), min(address + len(raw), section_hi)
            if lo >= hi:
                continue
            part = raw[lo - address:hi - address];sources.append((lo, part))
            ledger_spans.append(dict(kind='current-checked-live-image-read', rva=lo, bytes=len(part), sha256=digest(part),
                captureReceiptSHA256=sha(capture_path), originalReadAddress=window['address'], originalReadBytes=window['bytes']))
    ledger = read(folder / 'code-provenance.json')
    require(ledger == dict(schema='jsnow.live-constructor-code-provenance/1', captureReceiptSHA256=sha(capture_path),
        originalInputSHA256=sha(original), spans=ledger_spans, originalEncryptedCodeSubstituted=False,
        overlappingSourcesMustAgree=True), 'exact-live-and-prior-source-provenance')
    inspection_path = BASE / 'constructor-bulk-intake-investigation-v1.json'
    inspection = read(inspection_path)
    require(inspection['captureReceiptSHA256'] == capture['previousStartupReceiptSHA256'], 'table-inspection-capture-binding')
    findings = inspection['findings']
    live_sources = [(int(view['window']['address'], 16), bytes.fromhex(view['window']['hex']))
        for view in views if view['requestAdmitted'] and view['window']['readable']]
    live_table = span_bytes(atomic_union(live_sources), int(findings['liveTableStart'], 16), findings['tableBytes'])
    require(len(live_table) == 8061 * 8 and digest(live_table) == findings['liveTableSHA256'], 'actual-full-table-captured-bytes')
    entries = [int.from_bytes(live_table[at:at + 8], 'little') for at in range(0, len(live_table), 8)]
    require(len(inspection['prefixInvestigation']['constructorPrefixes']) == 8061
            and all(int(value['entry'], 16) == entry and value['tableIndex'] == index
                for index, (entry, value) in enumerate(zip(entries, inspection['prefixInvestigation']['constructorPrefixes'], strict=True))),
            'all-original-live-table-target-identities')
    table_rva = int(findings['liveTableStart'], 16) - base
    matching = [(lo, size, disk) for lo, size, disk in file_sections if lo <= table_rva and table_rva + len(live_table) <= lo + size]
    require(len(matching) == 1, 'original-table-file-extent')
    with original.open('rb') as source:
        lo, _, disk = matching[0];source.seek(disk + table_rva - lo)
        require(source.read(len(live_table)) == live_table, 'live-table-equals-original-file')
    old_functions = functions((prior_folder / 'prepared/PreparedProgram.c').read_text())
    new_functions = functions((folder / 'prepared/PreparedProgram.c').read_text())
    require(sha(folder / 'prepared/PreparedProgram.c') == new['generatedSourceSHA256'], 'generated-aggregate-hash')
    unit_functions = {}
    for name, expected in new['translationUnits'].items():
        require(sha(folder / 'prepared' / name) == expected, 'compiled-unit-source-hash')
        for function, body in functions((folder / 'prepared' / name).read_text()).items():
            require(function not in unit_functions, 'duplicate-compiled-function')
            unit_functions[function] = body
    return dict(old=old, new=new, recipe=recipe, prior=prior, priorSHA256=sha(prior_folder / 'receipt.json'),
        windows=read(folder / 'execution-windows.json'), roots=read(folder / 'execution-entry-roots.json'),
        oldRoots=read(prior_folder / 'execution-entry-roots.json'), sources=sources, profile=profile,
        ledgerSHA256=sha(folder / 'code-provenance.json'), qualificationSHA256=sha(BASE / 'constructor-static-profile-qualified-v1/receipt.json'),
        inspectionSHA256=sha(inspection_path), table=inspection['prefixInvestigation']['constructorPrefixes'],
        oldFunctions=old_functions, newFunctions=new_functions, unitFunctions=unit_functions,
        originalGuardBytes=original_guard_bytes)


def load_preparation(folder=BASE / 'gta-constructor-batch-code-v2'):
    """Return verified input/model data for a later strict replay comparator."""
    profile = load_profile()
    profile_proof = profile_model(profile)
    model = load_prepared(Path(folder), profile)
    proof = prepared_model(model)
    recipe = model['recipe']
    true_digest_changes = [address for address, operation in model['old']['operations'].items()
        if operation.get('control') != 'unsupported' and model['new']['operations'][address] != operation
        and {k: v for k, v in operation.items() if k != 'codeWindowSHA256'} ==
            {k: v for k, v in model['new']['operations'][address].items() if k != 'codeWindowSHA256'}]
    strengthened = proof['priorOriginalFileOperationsWithStrengthenedCapturedGuards']
    inherited_label = recipe['priorOperationChangesOnlyCodeWindowDigest']
    require(set(inherited_label) == set(true_digest_changes) | set(strengthened)
            and not set(true_digest_changes) & set(strengthened), 'inherited-metadata-label-exact-membership')
    require(recipe['priorOriginalByteGuardsMadeExplicitFromMatchingOriginalAndLiveBytes'] == strengthened,
            'strengthened-guard-receipt-exact-membership')
    proof.update(actualPriorSupportedDigestOnlyChanges=true_digest_changes,
        inheritedPriorOperationChangesOnlyCodeWindowDigestLabelIncludesStrengthenedGuards=True,
        inheritedLabelTreatedAsSemanticProof=False, inheritedLabelGuardAdditionCount=len(strengthened))
    before_path = BASE / 'gta-constructor-dependencies-startup-v1/receipt.json'
    return dict(model=model, proof=proof, profileProof=profile_proof, recipe=recipe,
        manifest=model['new'], before=read(before_path), beforeSHA256=sha(before_path),
        recipeSHA256=sha(Path(folder) / 'receipt.json'), manifestSHA256=sha(Path(folder) / 'prepared/manifest.json'),
        qualificationSHA256=sha(BASE / 'constructor-static-profile-qualified-v1/receipt.json'))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--prepared', type=Path)
    args = parser.parse_args()
    output = args.output.resolve();output.relative_to(BASE)
    output.mkdir(mode=0o700, parents=True, exist_ok=False)
    (output / 'controls').mkdir()
    names = ('Scripts/check_jsnow_constructor_batch_model.py', 'Scripts/prepare_jsnow_constructor_batch.py',
             'Scripts/design_jsnow_constructor_static_profile.py', 'Scripts/check_jsnow_constructor_static_profile.py')
    report = dict(status='INCOMPLETE', sourceSHA256={name: sha(ROOT / name) for name in names}, controls=[],
        preparePEInvoked=False, decoderInvoked=False, nativeBuildInvoked=False, originalGameExecuted=False,
        originalAssetsModified=False, activeCompilerModified=False, phoneUsed=False, gameFrameProduced=False)
    for name in names:
        target = output / 'sources' / name;target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes((ROOT / name).read_bytes())

    def reject(label, call, altered):
        (output / 'controls' / (label + '.json')).write_bytes(encoded(altered))
        try:
            call()
        except (ValueError, AssertionError, KeyError, TypeError, IndexError) as error:
            report['controls'].append(dict(rejected=label, reason=type(error).__name__ + ': ' + str(error)))
        else:
            raise AssertionError('Altered constructor evidence accepted: ' + label)

    try:
        # Extract only the pure merge function; do not import/run root's driver
        # or any preparation/native entry point.
        text = (ROOT / 'Scripts/prepare_jsnow_constructor_batch.py').read_text()
        tree = ast.parse(text)
        node = next(value for value in tree.body if isinstance(value, ast.FunctionDef) and value.name == 'merge_windows')
        namespace = {}
        exec(compile(ast.Module(body=[node], type_ignores=[]), '<owned-merge-function-only>', 'exec'), namespace)
        merge = namespace['merge_windows'];provenance = 'a' * 64
        raw = bytes(index % 251 for index in range(8192))
        ops = {'4090': dict(length=6, guardExpectedBytes=raw[4090:4096].hex()),
               '4094': dict(length=8, guardExpectedBytes=raw[4094:4102].hex())}
        sources = [(0, raw), (4000, raw[4000:7000]), (10000, b'owned-disjoint-tail')]
        windows = merge(sources, ops, provenance)
        report['ownedMerge'] = validate_merge(sources, ops, windows, provenance)
        require(windows[0]['rva'] == 0 and len(bytes.fromhex(windows[0]['hex'])) == 4090, 'fixed-point-owned-cut')
        report['controls'].append(dict(passed='overlapping prior instruction interpretations survive repeated cutback; exact duplicate overlap and disjoint gap preserved'))
        old_split = [dict(rva=0, hex=raw[:4094].hex(), provenanceSHA256=provenance),
                     dict(rva=4094, hex=raw[4094:8190].hex(), provenanceSHA256=provenance),
                     dict(rva=8190, hex=raw[8190:].hex(), provenanceSHA256=provenance), windows[-1]]
        reject('oldSinglePassSplit', lambda: validate_merge(sources, ops, old_split, provenance), old_split)
        conflict = sources + [(4092, b'bad')]
        reject('mergeConflictingSource', lambda: merge(conflict, ops, provenance), dict(spans=[(s, d.hex()) for s, d in conflict]))
        reject('independentConflictingSource', lambda: atomic_union(conflict), dict(spans=[(s, d.hex()) for s, d in conflict]))
        for label, mutate in {
            'mergedByteChanged': lambda x: x[0].update(hex='ff' + x[0]['hex'][2:]),
            'mergedSourceTailDropped': lambda x: x.pop(),
            'mergedProvenanceChanged': lambda x: x[0].update(provenanceSHA256='b' * 64),
            'mergedWindowOverlap': lambda x: x[1].update(rva=x[1]['rva'] - 1),
            'mergedInventedGap': lambda x: x.append(dict(rva=20000, hex='00', provenanceSHA256=provenance)),
        }.items():
            bad = copy.deepcopy(windows);mutate(bad)
            reject(label, lambda bad=bad: validate_merge(sources, ops, bad, provenance), bad)
        inseparable = {str(index): dict(length=15) for index in range(0, 4100, 10)}
        reject('inseparableOver4096OldSpanCluster', lambda: merge([(0, raw)], inseparable, provenance), inseparable)
        profile = load_profile();report['isolatedStaticProfile'] = profile_model(profile)
        for label, mutate in {
            'profileCandidateEmitterEdited': lambda x: x.update(candidate=x['candidate'] + '\n# unrelated change\n'),
            'profileDefaultManifestChanged': lambda x: x['same'].update(runtimeCodeGeneration=True),
            'profileCeilingChanged': lambda x: x['scale'].update(maximumStaticInstructions=65537),
            'profileFallbackEnabled': lambda x: x['scale'].update(interpreterFallbackAvailable=True),
            'profileOwnedGuardChanged': lambda x: x['scale']['operations']['24576'].update(guardExpectedBytes='b801000000'),
            'profileMissingRejectionEvidence': lambda x: x['controlErrors'].update({'duplicate-root': ''}),
            'profileNativeAllowanceClaimChanged': lambda x: x['design'].update(nativeExecutionAllowanceChanged=True),
        }.items():
            bad = copy.deepcopy(profile);mutate(bad)
            reject(label, lambda bad=bad: profile_model(bad), dict(control=label))
        if args.prepared:
            preparation = load_preparation(args.prepared)
            model = preparation['model']
            report['preparedModel'] = preparation['proof']
            supported = next(a for a, op in model['old']['operations'].items() if op.get('control') != 'unsupported')
            isa = next(a for a, op in model['old']['operations'].items() if op.get('control') == 'unsupported'
                       and not op.get('codeWindowRequired') and not op.get('codeWindowBoundary'))
            inherited = model['prior']['projectionFunctions'][0]['function']
            for label, mutate in {
                'preparedOldSupportedSemanticChanged': lambda x: x['new']['operations'][supported].update(length=99),
                'preparedOldUnsupportedISASilentlyEnabled': lambda x: x['new']['operations'][isa].pop('control'),
                'preparedOldGuardChanged': lambda x: next(op for op in x['new']['operations'].values() if 'guardExpectedBytes' in op).update(guardExpectedBytes='00'),
                'preparedOldRootsDropped': lambda x: x['roots'].pop(0),
                'preparedProjectedBodyChanged': lambda x: x['newFunctions'].__setitem__(inherited, 'changed'),
                'preparedCompiledProjectedBodyChanged': lambda x: x['unitFunctions'].__setitem__(inherited, 'changed'),
                'preparedRuntimeChanged': lambda x: x['recipe'].update(runtimeChanged=True),
                'preparedLedgerHashChanged': lambda x: x.update(ledgerSHA256='0' * 64),
                'preparedDecoderChanged': lambda x: x['new'].update(decoderSHA256='0' * 64),
                'preparedGuardStrengtheningOriginalMismatch': lambda x: x['originalGuardBytes'].update({'4117': '0000'}),
                'preparedWrongTableEntry': lambda x: x['table'][1].update(entry='0x140001000'),
            }.items():
                bad = copy.deepcopy(model);mutate(bad)
                reject(label, lambda bad=bad: prepared_model(bad), dict(control=label))
            report['preparationReceiptSHA256'] = sha(args.prepared / 'receipt.json')
            report['status'] = 'CONSTRUCTOR_CAPTURE_MERGE_STATIC_PROFILE_AND_PREPARED_MODEL_QUALIFIED_NOT_EXECUTED'
        else:
            report['preparedModelChecked'] = False
            report['preparedModelNotCheckedReason'] = 'No completed preparation supplied; --prepared can qualify one in a fresh output later'
            report['status'] = 'CONSTRUCTOR_CAPTURE_MERGE_AND_ISOLATED_STATIC_PROFILE_QUALIFIED_PREPARATION_PENDING_NOT_EXECUTED'
        report['candidateDesignSHA256'] = profile['designSHA256']
        report['candidateQualificationSHA256'] = sha(BASE / 'constructor-static-profile-qualified-v1/receipt.json')
        report['alteredEvidenceRejected'] = sum('rejected' in control for control in report['controls'])
        for name, expected in report['sourceSHA256'].items():
            require(sha(ROOT / name) == expected, 'source-changed-during-check:' + name)
    except BaseException as error:
        report['failure'] = type(error).__name__ + ': ' + str(error)
        raise
    finally:
        report['artifactSHA256'] = {str(path.relative_to(output)): sha(path) for path in output.rglob('*') if path.is_file() and path.name != 'receipt.json'}
        (output / 'receipt.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps({key: report[key] for key in ('status', 'alteredEvidenceRejected', 'ownedMerge', 'isolatedStaticProfile')}))


if __name__ == '__main__':
    main()
