#!/usr/bin/env python3
"""Qualify a bounded batch of captured exact CVTDQ2PS address admissions.

The conversion emitter is unchanged. One new site was actually reached; the
other is an already-discovered guarded stop whose execution remains unproven.
This does not qualify the remaining math tails, their inputs or gameplay.
"""
import argparse
from bisect import bisect_right
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace

sys.dont_write_bytecode = True
import check_jsnow_constructor_batch_model as core
from compare_jsnow_stable_indexed_progress import sections
from jsnow_packed_int_float import emit, install
from plan_jsnow_observed_windows import field

IMAGE_BASE = 0x140000000
SITE = 0x14196a0a1
OTHER_SITE = 0x1407d2dbe
OLD_SITES = (0x140da65bf, 0x14196a14d)
NEW_SITES = (SITE, OTHER_SITE)
SITES = OLD_SITES + NEW_SITES
DECODER = core.ROOT / 'Reports/local/jsnow-m6-20261105/gta-startup-v13-page-tail/decode-pe'
COMPILER = core.BASE / 'constructor-complete-profile-design-v1/compiler-tree/jsnow/Compiler'
STATUS = 'EXACT_REACHED_PACKED_INTEGER_FLOAT_SITE_MATCHES_QUALIFIED_EMITTER_NOT_GAMEPLAY'


def address(value):
    assert type(value) in (str, int)
    return int(value, 0) if isinstance(value, str) else value


def semantic(operation):
    return {key: value for key, value in operation.items() if key != 'codeWindowSHA256'}


def generated_body_matches(body, at, lines):
    normalized = [line.strip() for line in body.splitlines() if line.strip()]
    expected = [
        'if(!jn_prepared_budget(cpu,1))return 0;',
        'static const uint8_t expected[]={15,91,192};',
        f'if(!jn_prepared_instruction_guard_expected(cpu,UINT64_C({at}),3,expected))return 0;',
        *[line.strip() for line in lines],
        'if(!jn_prepared_account(cpu,1))return 0;',
        f'cpu->ip=UINT64_C({at + 3});',
    ]
    suffixes = ([
        f'if(cpu->ip==UINT64_C({at + 3}))goto prepared_{at + 3 - IMAGE_BASE:x};',
        'return 0;', '}',
    ], [
        f'if(cpu->ip==UINT64_C({at + 3}))return 2;', 'return 0;', '}',
    ])
    return normalized[:len(expected)] == expected and normalized[len(expected):] in suffixes


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('candidate', 'plan', 'output'):
        parser.add_argument('--' + name, type=Path, required=True)
    args = parser.parse_args()
    folder, plan, out = [getattr(args, name).resolve() for name in ('candidate', 'plan', 'output')]
    for path in (folder, plan, out):
        path.relative_to(core.BASE)
    assert not out.exists()
    recipe, planning = [core.read(path / 'receipt.json') for path in (folder, plan)]
    core.verify_files(folder, recipe)
    core.verify_files(plan, planning)
    for name, expected in planning['evidenceSHA256'].items():
        assert core.sha(core.ROOT / name) == expected
    assert recipe['planningReceiptSHA256'] == core.sha(plan / 'receipt.json')
    ledger = core.read(plan / 'code-provenance.json')
    rows, snap = ledger['instructions'], ledger['snapshot']
    assert ledger['schema'] == 'jsnow.actual-packed-conversion-sites-capture/1'
    assert address(ledger['actualStop']) == address(ledger['conversionAddress']) == SITE
    assert ledger['originalMXCSRObserved'] is False
    assert list(map(address, ledger['admittedPackedIntegerFloatAddresses'])) == list(SITES)
    assert len(rows) == 7 and sum(len(bytes.fromhex(row['bytes'])) for row in rows) == 40
    assert address(rows[0]['address']) == SITE and rows[0]['bytes'] == '0f5bc0'
    assert address(snap['ip']) == SITE and len(snap['xmm']) == 16
    captured = bytes.fromhex(snap['xmm'][0])
    assert captured == bytes.fromhex('f63a0000000000000000000000000000')
    integers = [int.from_bytes(captured[index:index + 4], 'little') for index in range(0, 16, 4)]
    additional = ledger['qualifiedAdditionalSites']
    assert [address(row['address']) for row in additional] == list(NEW_SITES)
    assert [row['provenReached'] for row in additional] == [True, False]
    assert all(row['bytes'] == '0f5bc0' and row['alreadyDiscovered'] is True
               and row['newRootAdded'] is False and row['fullExpectedSpanCaptured'] is True
               for row in additional)

    inherited = core.BASE / 'packed-int-float-qualified-v2'
    proof = core.read(inherited / 'receipt.json')
    core.verify_files(inherited, proof)
    assert proof['status'] == 'EXACT_PACKED_INTEGER_FLOAT_CONVERSION_MATCHES_INTEL_WITH_EXPLICIT_CONTROL_REJECTIONS_NOT_GAMEPLAY'
    assert proof['supportedBytes'] == '0f5bc0' and address(proof['referenceInstructionAddress']) == OLD_SITES[0]
    assert [check['optimization'] for check in proof['checks']] == ['O1', 'O3']
    assert all(check['stateCases'] == 32768 and check['controlRejections'] == 8
               and check['intelHardwareOracle'] for check in proof['checks'])
    assert all(check['realCoreCases'] == 5 and check['staleCodeRejected']
               and check['nonExecutableRejected'] and check['unsupportedControlRejected']
               and check['emptyQuotaRejected'] for check in proof['coreChecks'])
    assert proof['hostMxcsrNeverModifiedByEmitter'] and proof['outsideAdmittedAddressUnchanged']
    assert core.sha(DECODER) == proof['decoderSHA256']

    parent = Path(planning['planningParentPath']).resolve()
    parent.relative_to(core.BASE)
    assert parent == core.BASE / 'gta-observed-packed-site-code-v1'
    parent_recipe = core.read(parent / 'receipt.json')
    core.verify_files(parent, parent_recipe)
    assert recipe['previousPreparationReceiptSHA256'] == core.sha(parent / 'receipt.json')
    parent_manifest = core.read(parent / 'prepared/manifest.json')
    assert core.sha(parent / 'prepared/manifest.json') == parent_recipe['manifestSHA256']
    capture = core.BASE / 'gta-packed-site-startup-v1'
    assert planning['captureReceiptSHA256'] == core.sha(capture / 'receipt.json')
    capture_metadata = {key: field(capture / 'receipt.json', key, True) for key in (
        'status', 'stage', 'sourceSHA256', 'artifactSHA256', 'preparedReceiptSHA256', 'manifestSHA256')}
    assert capture_metadata['stage'] == 'complete' and 'OBSERVED_NOT_GAMEPLAY' in capture_metadata['status']
    core.verify_files(capture, capture_metadata)
    assert capture_metadata['preparedReceiptSHA256'] == core.sha(parent / 'receipt.json')
    assert capture_metadata['manifestSHA256'] == parent_recipe['manifestSHA256']
    assert field(capture / 'reentry.stdout', 'status') == 9
    assert address(field(capture / 'reentry.stdout', 'resumeAddress')) == SITE
    assert ledger['snapshot'] == field(capture / 'reentry.stdout', 'sliceSamples')[-1]
    previous_site_proof = core.BASE / 'observed-packed-site-checked-v1'
    previous_proof = core.read(previous_site_proof / 'receipt.json')
    core.verify_files(previous_site_proof, previous_proof)
    assert previous_proof['status'] == STATUS
    assert previous_proof['preparationReceiptSHA256'] == core.sha(parent / 'receipt.json')
    assert previous_proof['manifestSHA256'] == parent_recipe['manifestSHA256']
    assert planning['qualificationSHA256'] == core.sha(previous_site_proof / 'receipt.json')
    assert list(map(address, previous_proof['admittedAddresses'])) == list(OLD_SITES)
    assert previous_proof['inheritedQualificationSHA256'] == core.sha(inherited / 'receipt.json')
    assert previous_proof['originalMXCSRObserved'] is False

    manifest = core.read(folder / 'prepared/manifest.json')
    assert core.sha(folder / 'prepared/manifest.json') == recipe['manifestSHA256']
    assert manifest['decoderSHA256'] == proof['decoderSHA256']
    assert manifest['sourceSHA256'] == parent_manifest['sourceSHA256']
    assert manifest['executionEntryRoots'] == parent_manifest['executionEntryRoots']
    assert manifest['maximumStaticInstructions'] == parent_manifest['maximumStaticInstructions'] == 131072
    assert manifest['offlineCompilerExtension'] == parent_manifest['offlineCompilerExtension']
    extension = manifest['packedIntegerFloatSiteExtension']
    assert extension['source'] == 'Scripts/jsnow_packed_int_float.py'
    assert extension['sourceSHA256'] == core.sha(core.ROOT / extension['source'])
    assert extension['qualificationSHA256'] == core.sha(inherited / 'receipt.json')
    assert extension['onlyExistingExactForm'] is True
    assert list(map(address, extension['admittedAddresses'])) == list(SITES)
    assert sorted(recipe['admittedExistingUnsupportedStops']) == sorted(at - IMAGE_BASE for at in NEW_SITES)
    assert recipe['instructionEmittersChanged'] is False and recipe['runtimeChanged'] is False
    assert recipe['entryRootsChanged'] is False and recipe['executionBoundsChanged'] is False
    assert recipe['emitterScopesChanged'] is True
    old_operations, operations = parent_manifest['operations'], manifest['operations']
    assert set(old_operations) <= set(operations)
    for rva, old in old_operations.items():
        if old.get('control') != 'unsupported' or old.get('preparationScopeStop'):
            assert semantic(operations[rva]) == semantic(old)
    explicit_stops = [rva for rva, op in old_operations.items() if op.get('preparationScopeStop')]
    assert len(explicit_stops) == 10

    windows = core.read(folder / 'execution-windows.json')
    old_windows = core.read(parent / 'execution-windows.json')
    starts = [window['rva'] for window in windows]
    assert starts == sorted(starts)
    groups = core.read(folder / 'layout.json')['groups']
    lines = None
    bodies, bindings = {}, []
    for at in SITES:
        rva = at - IMAGE_BASE
        operation, previous = operations[str(rva)], old_operations[str(rva)]
        assert operation.get('control') != 'unsupported'
        assert operation['bytes'] == operation['guardExpectedBytes'] == '0f5bc0'
        assert operation['length'] == 3 and operation['successors'] == [rva + 3]
        emitted = emit(operation, at)
        assert emitted is not None and operation['special'] == emitted
        if lines is None:
            lines = emitted
        assert emitted == lines
        if at in OLD_SITES:
            assert semantic(operation) == semantic(previous)
        else:
            assert previous.get('control') == 'unsupported'
            assert previous['bytes'] == previous['guardExpectedBytes'] == '0f5bc0'
            assert not previous.get('preparationScopeStop') and not previous.get('codeWindowRequired')
            assert emit(previous, at) == lines
        index = bisect_right(starts, rva) - 1
        assert index >= 0
        window = windows[index]
        data = bytes.fromhex(window['hex'])
        assert 0 <= rva - window['rva'] <= len(data) - 3
        assert data[rva - window['rva']:rva - window['rva'] + 3] == bytes.fromhex('0f5bc0')
        digest = hashlib.sha256(data).hexdigest()
        assert operation['codeWindowSHA256'] == digest
        old_window = next(w for w in old_windows if w['rva'] <= rva < w['rva'] + len(bytes.fromhex(w['hex'])))
        assert old_window['rva'] == window['rva'] and old_window['hex'] == window['hex'], \
            'exact site must retain its already-captured window bytes and boundaries'
        assert window['provenanceSHA256'] == planning['provenanceSHA256']
        if at in NEW_SITES:
            item = additional[NEW_SITES.index(at)]
            assert address(item['inheritedWindowRVA']) == window['rva']
            assert item['inheritedWindowSHA256'] == digest
        owner = next(i for i, items in enumerate(groups) if rva in items)
        unit = folder / 'prepared' / f'PreparedGroup-{owner}.c'
        assert core.sha(unit) == manifest['translationUnits'][unit.name]
        body = sections(unit.read_text())[rva]
        assert generated_body_matches(body, at, lines)
        bodies[at] = body
        bindings.append(dict(address=hex(at), originalReachedInThisCapture=at == SITE,
                             previouslyAdmitted=at in OLD_SITES,
                             inheritedWindowRVA=window['rva'], inheritedWindowSHA256=digest,
                             generatedUnit=unit.name, generatedUnitSHA256=core.sha(unit)))

    # Exact generated-code controls independently reject omissions/reordering.
    guard_rejections = []
    for at in NEW_SITES:
        body = bodies[at]
        mutations = {
            'budget-omitted': body.replace('if(!jn_prepared_budget(cpu,1))return 0;', ''),
            'guard-omitted': body.replace(f'if(!jn_prepared_instruction_guard_expected(cpu,UINT64_C({at}),3,expected))return 0;', ''),
            'guard-address': body.replace(f'jn_prepared_instruction_guard_expected(cpu,UINT64_C({at}),',
                                          f'jn_prepared_instruction_guard_expected(cpu,UINT64_C({at + 1}),'),
            'expected-byte': body.replace('expected[]={15,91,192}', 'expected[]={15,91,193}'),
            'control-check': body.replace('(cpu->mxcsr&~63U)!=0x1f80U', '(cpu->mxcsr&~63U)!=0x3f80U'),
            'account-omitted': body.replace('if(!jn_prepared_account(cpu,1))return 0;', ''),
            'successor-address': body.replace(f'cpu->ip=UINT64_C({at + 3});', f'cpu->ip=UINT64_C({at + 4});'),
        }
        for label, changed in mutations.items():
            assert changed != body and not generated_body_matches(changed, at, lines)
            guard_rejections.append(dict(address=hex(at), mutation=label))

    lane = core.ROOT / 'Reports/local/wine-pipeline.log'
    assert lane.read_text().splitlines()[-1].endswith('lane released')
    busy = {'owned-startup', 'clang', 'clang++', 'ld', 'make', 'cmake', 'xcodebuild', 'swiftc', 'swift-frontend'}
    assert not any(Path(name.strip()).name in busy
                   for name in subprocess.check_output(['ps', '-Ao', 'comm='], text=True).splitlines())
    names = ('Scripts/check_jsnow_packed_int_float_sites.py', 'Scripts/jsnow_packed_int_float.py',
             'Tests/PreparedPackedIntFloatChecks.c', 'jsnow/Windows/PreparedPE.h',
             'Scripts/check_jsnow_constructor_batch_model.py', 'Scripts/compare_jsnow_stable_indexed_progress.py',
             'Scripts/plan_jsnow_observed_windows.py')
    report = dict(
        status='INCOMPLETE', sourceSHA256={name: core.sha(core.ROOT / name) for name in names},
        preparationReceiptSHA256=core.sha(folder / 'receipt.json'), planningReceiptSHA256=core.sha(plan / 'receipt.json'),
        manifestSHA256=recipe['manifestSHA256'], captureReceiptSHA256=planning['captureReceiptSHA256'],
        inheritedQualificationSHA256=core.sha(inherited / 'receipt.json'),
        inheritedSiteQualificationSHA256=core.sha(previous_site_proof / 'receipt.json'), decoderSHA256=core.sha(DECODER),
        currentAddress=hex(SITE), admittedAddresses=[hex(at) for at in SITES],
        newlyAdmittedAddresses=[hex(at) for at in NEW_SITES], notProvenExecutedAddresses=[hex(OTHER_SITE)],
        supportedBytes='0f5bc0', capturedXMM0=captured.hex(), originalMXCSRObserved=False,
        capturedInputPerStickyFlagCombination=True, testDefaultMaskedMXCSRDeclared=True,
        currentGeneratedGuardAndBodyChecked=True, allFourGeneratedSitesChecked=True,
        siteBindings=bindings, generatedBodyCorruptionsRejected=guard_rejections,
        inheritedCoreGuardChecks=proof['coreChecks'], freshCurrentSiteRuntimeSessionExecuted=False,
        wholeSevenInstructionTailQualified=False, otherSiteSurroundingTailQualified=False,
        originalGameExecuted=False, originalGamePatched=False, runtimeChanged=False, emitterChanged=False,
        phoneUsed=False, gameFrameProduced=False, commands=[], checks=[], scopeChecks={}, rejectedEncodings=[])
    out.mkdir()
    with lane.open('a') as log:
        log.write('\nJSNOW PACKED INTEGER FLOAT SITES sole qualification lane ' + out.name + '\n')
    decoder = None

    def run(command, label):
        cmd = list(map(str, command))
        report['commands'].append(cmd)
        result = subprocess.run(cmd, cwd=core.ROOT, text=True, capture_output=True, timeout=180)
        (out / (label + '.stdout')).write_text(result.stdout)
        (out / (label + '.stderr')).write_text(result.stderr)
        assert not result.returncode, (label, result.returncode, result.stderr[-3000:])
        return result.stdout

    try:
        for name in names:
            path = out / 'sources' / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes((core.ROOT / name).read_bytes())
        sys.path.insert(0, str(COMPILER))
        import PrepareInstructions
        assert Path(PrepareInstructions.__file__).resolve() == COMPILER / 'PrepareInstructions.py'
        for name in ('PrepareInstructions.py', 'PrepareFloatingInstructions.py', 'CompileBlocks.py'):
            digest = core.sha(COMPILER / name)
            assert digest == manifest['sourceSHA256']['jsnow/Compiler/' + name]
            report.setdefault('compilerSourceSHA256', {})[name] = digest
        prior = PrepareInstructions.floating_instruction
        original = SimpleNamespace(floating_instruction=prior)
        install(original, frozenset(OLD_SITES))
        extended = SimpleNamespace(floating_instruction=prior)
        install(extended, frozenset(SITES))
        operation = operations[str(SITE - IMAGE_BASE)]
        for at in OLD_SITES:
            assert original.floating_instruction(operation, at) == extended.floating_instruction(operation, at) == lines
        for at in NEW_SITES:
            assert original.floating_instruction(operation, at) == prior(operation, at) is None
            assert extended.floating_instruction(operation, at) == lines
        outside = sorted({at + offset for at in SITES for offset in (-1, 1, 3, 4)} | {0x140001000})
        assert not set(outside) & set(SITES)
        for at in outside:
            assert extended.floating_instruction(operation, at) == prior(operation, at) is None
        report['scopeChecks'] = dict(admittedSites=4, newSites=2, outsideAddressesRejected=len(outside),
                                    oldAdmissionsUnchanged=True, priorSupportedOperationsUnchanged=True,
                                    explicitStopsPreserved=len(explicit_stops))
        report['decoderCommand'] = [str(DECODER), '--stream']
        decoder = subprocess.Popen(report['decoderCommand'], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)

        def decode(data):
            assert 0 < len(data) <= 15
            decoder.stdin.write(data.hex() + '00' * (15 - len(data)) + '\n')
            decoder.stdin.flush()
            decoded = json.loads(decoder.stdout.readline())
            if not decoded.get('operations'):
                return None
            op = decoded['operations'][0]
            return dict(op, bytes=data.hex()) if op['length'] == len(data) else None

        decoded = decode(bytes.fromhex('0f5bc0'))
        assert decoded and all(emit(decoded, at) == lines for at in SITES)
        for encoded in proof['rejectedEncodings']:
            other = decode(bytes.fromhex(encoded))
            assert other is None or all(emit(other, at) is None for at in SITES)
            if other is not None:
                for at in SITES:
                    assert extended.floating_instruction(other, at) == prior(other, at)
            report['rejectedEncodings'].append(encoded)
        assert len(report['rejectedEncodings']) == 76
        for encoded in ('f30f59c1', 'f30f2ac0', 'f20f2ac0', '0f58c1', '0f2ec1'):
            other = decode(bytes.fromhex(encoded))
            assert other and prior(other, SITE)
            for at in (*SITES, *outside):
                assert extended.floating_instruction(other, at) == prior(other, at)
        report['scopeChecks']['unchangedPriorForms'] = 5
        decoder.stdin.close()
        decoder.wait(timeout=10)
        assert decoder.returncode == 0
        decoder = None
        (out / 'PackedIntFloatForm.inc').write_text(
            'static int packed_int_float(JNPreparedCPU *cpu){\n' + '\n'.join(lines) + '\nreturn 1;}\n')
        root_test = (core.ROOT / 'Tests/PreparedPackedIntFloatChecks.c').read_text()
        expected_result = dict(stateCases=32768, controlRejections=8, allFourLanes=True,
                               allStickyFlagCombinations=64, hostMxcsrUnchanged=True,
                               intelHardwareOracle=True, gameplay=False)
        report['testAdapters'] = []
        for at in NEW_SITES:
            test = root_test
            seed = 'UINT64_C(0x140da65bf)'
            assert test.count(seed) == 2
            test = test.replace(seed, 'UINT64_C(' + hex(at) + ')')
            needle = '        memcpy(cpu.xmm[0],input,16);cpu.flags=(uint32_t)random_word(&seed);'
            assert test.count(needle) == 1
            injection = ('        if(n==511) { const uint32_t captured[4]={'
                         + ','.join(hex(value) + 'U' for value in integers)
                         + '};memcpy(input,captured,16); }\n')
            test = test.replace(needle, injection + needle)
            adapted = out / ('PreparedPackedIntFloatSite-' + hex(at) + 'Checks.c')
            adapted.write_text(test)
            report['testAdapters'].append(dict(address=hex(at), ipSeedsChanged=2,
                randomCase511ReplacedWithKnownOperand=True, operandSource='current stopped XMM0',
                actualOperandAtThisAddressObserved=at == SITE, knownInputCases=64, rootTestSourceEdited=False))
            for level in ('O1', 'O3'):
                label = hex(at) + '-' + level
                binary = out / label
                run(['xcrun', 'clang', '-std=c11', '-' + level, '-g', '-mno-red-zone', '-Wall', '-Wextra', '-Werror',
                     '-fsanitize=address,undefined', '-fno-sanitize-recover=all',
                     '-I', out / 'sources/jsnow/Windows', '-I', out, adapted, '-o', binary], label + '-build')
                result = json.loads(run([binary], label + '-run'))
                assert result == expected_result
                report['checks'].append(dict(optimization=level, address=hex(at), **result,
                    knownInputCases=64, actualOperandAtThisAddressObserved=at == SITE))
        assert all(core.sha(core.ROOT / name) == value for name, value in report['sourceSHA256'].items())
        assert core.sha(inherited / 'receipt.json') == report['inheritedQualificationSHA256']
        assert core.sha(previous_site_proof / 'receipt.json') == report['inheritedSiteQualificationSHA256']
        report['status'] = STATUS
    except BaseException as error:
        report['failure'] = type(error).__name__ + ': ' + str(error)
        raise
    finally:
        if decoder is not None:
            decoder.stdin.close()
            decoder.wait(timeout=10)
        report['artifactSHA256'] = {str(path.relative_to(out)): core.sha(path) for path in out.rglob('*')
                                    if path.is_file() and path.name != 'receipt.json'}
        (out / 'receipt.json').write_text(json.dumps(report, indent=2) + '\n')
        with lane.open('a') as log:
            log.write('JSNOW PACKED INTEGER FLOAT SITES DONE ' + report['status'] + ' lane released\n')
    print(json.dumps(dict(status=report['status'], checks=report['checks'], scopeChecks=report['scopeChecks'])))


if __name__ == '__main__':
    main()
