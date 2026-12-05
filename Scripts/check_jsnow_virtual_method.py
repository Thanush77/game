#!/usr/bin/env python3
"""Check the reached original method with Intel bounded-call and owned TLS oracles.

Unknown original callbacks never return in the Intel fixture. Continuation
inputs belong to this test and are not asserted to be actual GTA callback results.
"""
import argparse
import json
from pathlib import Path
import re
import subprocess
import check_jsnow_constructor_batch_model as core
from compare_jsnow_stable_indexed_progress import sections
from prepare_jsnow_compact_state import BLOCK

ROOT, BASE, read, sha = core.ROOT, core.BASE, core.read, core.sha
FOLDER = BASE / 'gta-virtual-method-code-v1'
PARENT = BASE / 'gta-object-page-code-v2'
START, LENGTH = 0x12e1978, 162
HANDOFFS = {0x12fecb4}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    out = parser.parse_args().output.resolve()
    out.relative_to(BASE)
    recipe = read(FOLDER / 'receipt.json')
    core.verify_files(FOLDER, recipe)
    assert recipe['status'] == 'MATCHED_ORIGINAL_VIRTUAL_METHOD_PREPARED_NOT_EXECUTED'
    old, new = (read(p / 'prepared/manifest.json') for p in (PARENT, FOLDER))
    capture_dir = BASE / 'gta-object-page-startup-v1'
    capture = read(capture_dir / 'reentry.stdout')
    assert recipe['captureReceiptSHA256'] == sha(capture_dir / 'receipt.json')
    assert old['binaryAssets'] == new['binaryAssets'] and old['sourceSHA256'] == new['sourceSHA256']
    assert read(PARENT / 'execution-windows.json') == read(FOLDER / 'execution-windows.json')
    ledger = read(FOLDER / 'code-provenance.json')
    assert ledger['byteUnionUnchanged'] and ledger['noNewLiveCodeBytesAdmitted']
    roots = read(FOLDER / 'execution-entry-roots.json')
    assert roots == read(PARENT / 'execution-entry-roots.json') + [dict(rva=START, provenanceSHA256=sha(FOLDER / 'code-provenance.json'))]
    table = next(w['window'] for w in capture['terminalImageObservation']['windows'] if w['window']['address'] == ledger['callerVtableAddress'])
    assert table['readable'] and bytes.fromhex(table['hex'])[80:88].hex() == ledger['callerSlotHex']
    assert int.from_bytes(bytes.fromhex(ledger['callerSlotHex']), 'little') == 0x140000000 + START
    terminal = next(w['window'] for w in capture['terminalImageObservation']['windows'] if w['window']['address'] == hex(0x140000000 + START))
    original = bytes.fromhex(ledger['originalMethodHex'])
    assert terminal['readable'] and bytes.fromhex(terminal['hex'])[:LENGTH] == original and len(original) == LENGTH
    semantic = lambda op: {k: v for k, v in op.items() if k != 'codeWindowSHA256'}
    assert all(semantic(op) == semantic(new['operations'][at]) for at, op in old['operations'].items())
    assert recipe['replacedLiveCoverageStops'] == [] and recipe['onlyNewEntryRootsAdded'] == [START]
    groups = read(FOLDER / 'layout.json')['groups']
    prior_groups = read(PARENT / 'layout.json')['groups']
    assert groups[:len(prior_groups)] == prior_groups
    selected = sorted(set(map(int, new['operations'])) - set(map(int, old['operations'])))
    analysis_path = BASE / 'virtual-dispatch-target-investigation-v1.json'
    analysis = read(analysis_path)
    assert selected == sorted(op['rva'] for op in analysis['functionAnalysis']['instructions'])
    assert len(selected) == 46 and all(START <= at < START + LENGTH for at in selected)
    assert [at for members in groups[len(prior_groups):] for at in members] == selected
    for g in range(len(prior_groups)):
        assert sha(PARENT / 'prepared' / f'PreparedGroup-{g}.c') == sha(FOLDER / 'prepared' / f'PreparedGroup-{g}.c')
    owners = {at: g for g, members in enumerate(groups) for at in members}
    source_texts = [(FOLDER / 'prepared' / f'PreparedGroup-{g}.c').read_text() for g in sorted({owners[at] for at in selected})]
    bodies, functions = {}, {}
    for source in source_texts:
        bodies.update(sections(source))
        functions.update(core.functions(source))
    for instruction in analysis['functionAnalysis']['instructions']:
        at = instruction['rva']
        op = new['operations'][str(at)]
        assert op['guardExpectedBytes'] == op['bytes'] == instruction['hex']
        assert original[at-START:at-START+len(bytes.fromhex(op['bytes']))].hex() == op['bytes']
        assert 'jn_prepared_instruction_guard_expected' in bodies[at] and 'jn_prepared_budget' in bodies[at]
        assert {int(t, 16) for t in re.findall(r'goto prepared_([0-9a-f]+);', bodies[at])} <= set(selected) | HANDOFFS
    busy = {'clang', 'clang++', 'ld', 'make', 'cmake', 'xcodebuild', 'swiftc', 'swift-frontend', 'owned-startup'}
    assert not any(Path(n.strip()).name in busy for n in subprocess.check_output(['ps', '-Ao', 'comm='], text=True).splitlines())
    out.mkdir(exist_ok=False)
    lane = ROOT / 'Reports/local/wine-pipeline.log'
    names = ('Scripts/check_jsnow_virtual_method.py', 'Tests/PreparedCapturedVirtualMethodChecks.c', 'Tests/PreparedVirtualMethodNative.S')
    receipt = dict(status='INCOMPLETE', preparationReceiptSHA256=sha(FOLDER / 'receipt.json'),
                   manifestSHA256=sha(FOLDER / 'prepared/manifest.json'), investigationSHA256=sha(analysis_path),
                   originalCaptureSHA256=sha(capture_dir / 'receipt.json'), codeProvenanceSHA256=sha(FOLDER / 'code-provenance.json'),
                   sourceSHA256={n: sha(ROOT/n) for n in names}, commands=[], checks=[],
                   gameFrameProduced=False, phoneUsed=False, originalInstructions=46, originalMethodBytes=162,
                   byteUnionUnchanged=True, originalGamePatched=False, runtimeChanged=False,
                   unknownCalleeResultsInvented=False, continuationInputsOwnedNotGameEvidence=True,
                   auxiliaryFlagUndefinedForLogicalInstructionsNotAsserted=True,
                   intelOriginalMethodBytesUnchanged=True, originalGSReadUsesOwnedModelOnly=True,
                   assemblyObservationDoesNotWriteGuestStack=True)

    def run(command, label):
        command = list(map(str, command))
        receipt['commands'].append(command)
        with (out/(label+'.stdout')).open('w') as so, (out/(label+'.stderr')).open('w') as se:
            subprocess.run(command, cwd=ROOT, stdout=so, stderr=se, check=True, timeout=180)
        return (out/(label+'.stdout')).read_text()

    with lane.open('a') as log:
        log.write('\nJSNOW VIRTUAL METHOD sole qualification lane '+out.name+'\n')
    try:
        (out/'CapturedVirtualMethodInputs.h').write_text('#include <stdint.h>\nstatic uint8_t code_data[]={' + ','.join(map(str, original)) + '};\n')
        wanted = set().union(*(set(re.findall(r'\b(block_prepared_[0-9a-f]+)\(', bodies[at])) for at in selected))
        marker = BLOCK.search(source_texts[-1])
        assert marker is not None
        program = source_texts[-1][:marker.start()] + '\n'.join(functions[n] for n in sorted(wanted)) + '\n'
        program += 'int captured_virtual_method_execute(JNPreparedCPU *cpu){\nprepared_dispatch:\nif(jn_prepared_has_exited(cpu))return 1;switch(cpu->ip){\n'
        program += ''.join(f'case UINT64_C({at+0x140000000}):goto prepared_{at:x};\n' for at in selected)
        program += ''.join(f'case UINT64_C({at+0x140000000}):return 1;\n' for at in sorted(HANDOFFS))
        program += 'default:return jn_prepared_stop(cpu,JN_PREPARED_UNSUPPORTED,cpu->ip); }\n'
        program += '\n'.join(f'prepared_{at:x}: {{\n'+bodies[at] for at in selected) + '\n}\n'
        source = out/'CapturedVirtualMethodProgram.c'
        source.write_text(program)
        order = sorted(owners)
        routing = (BASE/'object-page-qualified-v1/DispatchRouting.c').read_text()
        routing, count = re.subn(r'int prepared_group_\d+\(JNPreparedCPU \*cpu\)\{return group\(cpu,\d+\);\}\n', '', routing)
        assert count == len(prior_groups)
        at = routing.index('static const uint64_t targets[]=')
        routing = routing[:at] + ''.join(f'int prepared_group_{g}(JNPreparedCPU *cpu){{return group(cpu,{g});}}\n' for g in range(len(groups))) + routing[at:]
        routing, count = re.subn(r'static const uint64_t targets\[\]=\{[^}]+\};', 'static const uint64_t targets[]={' + ','.join(str(at+0x140000000)+'ULL' for at in order) + '};', routing)
        assert count == 1
        routing, count = re.subn(r'static const unsigned expected\[\]=\{[^}]+\};', 'static const unsigned expected[]={' + ','.join(str(owners[at]) for at in order) + '};', routing)
        assert count == 1
        routing, count = re.subn(r'groups\\":\d+', lambda m: 'groups\\":'+str(len(groups)), routing)
        assert count == 1
        route = out/'DispatchRouting.c'
        route.write_text(routing)
        for opt in ('O1', 'O3'):
            flags = ['xcrun', 'clang', '-std=c11', '-'+opt, '-g', '-mno-red-zone', '-Wall', '-Wextra', '-Werror',
                     '-fsanitize=address,undefined', '-fno-sanitize-recover=all', '-I', ROOT/'jsnow/Windows', '-I', out]
            binary = out/('functional-'+opt)
            run([*flags, source, ROOT/'Tests/PreparedCapturedVirtualMethodChecks.c', ROOT/'Tests/PreparedVirtualMethodNative.S', '-o', binary], opt+'-build')
            result = json.loads(run([binary], opt+'-run'))
            assert result == dict(originalIntelBoundedCases=1184, ownedGuestTLSCases=64, rejectedCases=18,
                                  originalInstructions=46, originalBytes=162, unknownCalleeResultsInvented=False, gameplay=False)
            binary = out/('routes-'+opt)
            run([*flags, FOLDER/'prepared/PreparedEntry.c', route, '-o', binary], opt+'-routes-build')
            routes = json.loads(run([binary], opt+'-routes-run'))
            assert routes == dict(routeCases=len(order)+15, groups=len(groups), ownedStubsOnly=True)
            receipt['checks'].append(dict(optimization=opt, functional=result, routing=routes))
        sdk = run(['xcrun', '--sdk', 'iphoneos', '--show-sdk-path'], 'sdk').strip()
        for group in range(len(prior_groups), len(groups)):
            run(['xcrun', 'clang', '-std=c11', '-O2', '-Wall', '-Wextra', '-Werror', '-target', 'arm64-apple-ios18.0',
                 '-isysroot', sdk, '-I', ROOT/'jsnow/Windows', '-c', FOLDER/'prepared'/f'PreparedGroup-{group}.c',
                 '-o', out/f'virtual-method-{group}-arm64.o'], f'arm64-{group}')
        receipt.update(status='ORIGINAL_VIRTUAL_METHOD_INTEL_BOUNDED_HANDOFFS_TLS_MODEL_AND_ROUTES_QUALIFIED_NOT_GAMEPLAY', arm64CompilationOnly=True)
    except BaseException as error:
        receipt['failure'] = type(error).__name__ + ': ' + str(error)
        raise
    finally:
        for name in names:
            dest = out/'sources'/name
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes((ROOT/name).read_bytes())
        receipt['artifactSHA256'] = {str(p.relative_to(out)): sha(p) for p in out.rglob('*') if p.is_file() and p.name != 'receipt.json'}
        (out/'receipt.json').write_text(json.dumps(receipt, indent=2)+'\n')
        with lane.open('a') as log:
            log.write('JSNOW VIRTUAL METHOD DONE '+receipt['status']+' lane released\n')
    print(json.dumps(dict(status=receipt['status'], checks=receipt['checks'])))


if __name__ == '__main__':
    main()
