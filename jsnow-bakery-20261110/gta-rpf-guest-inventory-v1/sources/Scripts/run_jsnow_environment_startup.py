#!/usr/bin/env python3
"""Replay original GTA entry with a qualified explicit virtual environment."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess
import time

from analyze_jsnow_spin_transition import lookup_prefix

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'Reports/local/jsnow-gta-intake-20261109'


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read(path):
    return json.loads(Path(path).read_bytes())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ['checks', 'output']:
        parser.add_argument('--' + name, type=Path, required=True)
    args = parser.parse_args()
    args.checks = args.checks.resolve()
    checks = read(args.checks)
    prior = BASE / 'gta-local-command-line-startup-v1'
    old = read(prior / 'receipt.json')
    analysis_path = BASE / 'command-line-transition-v1.json'
    analysis = read(analysis_path)
    assert checks['status'] == 'OWNER_SELECTED_UTF16_ENVIRONMENT_AND_COPY_LIFETIME_QUALIFIED_NOT_GAMEPLAY'
    assert not checks.get('failure')
    assert checks['startupReceiptSHA256'] == sha(prior / 'receipt.json')
    assert checks['verifiedPriorAnalysisSHA256'] == sha(analysis_path)
    assert analysis['completedCaptureReceiptSHA256'] == sha(prior / 'receipt.json')
    assert analysis['nextMissingFunction'] == 'GetEnvironmentStringsW'
    assert old['status'] == 'LOCAL_GTA_COMMAND_LINE_BOUNDARY_PASSED_NOT_GAMEPLAY'
    assert read(prior / 'reentry.stdout') == old['result']
    changed = set(checks['intentionalChangedRuntimeSources'])
    assert changed == {'jsnow/Windows/PreparedWin32.c', 'jsnow/Windows/PreparedWin32.h'}
    for directory, report in [(prior, old), (args.checks.parent, checks)]:
        for name, digest in report['artifactSHA256'].items():
            assert sha(directory / name) == digest, name
    for name, digest in checks['sourceSHA256'].items():
        assert sha(ROOT / name) == digest, name
    for name, digest in old['sourceSHA256'].items():
        assert sha(prior / 'sources' / name) == digest, name
        if name not in changed:
            assert sha(ROOT / name) == digest, name
    assert len(checks['checks']) == 2
    assert all(c['sdkCases'] == 5 and c['configurationCases'] == 22 and c['directAndRejectionCases'] == 16 for c in checks['checks'])
    assert checks['coreGuards'] == old['optimizedGuardChecks']
    prepared = BASE / 'gta-compact-state-candidate-v2'
    recipe = read(prepared / 'receipt.json')
    manifest = read(prepared / 'prepared/manifest.json')
    for name, digest in recipe['artifactSHA256'].items():
        assert sha(prepared / name) == digest, name
    assert sha(prepared / 'prepared/manifest.json') == old['manifestSHA256'] == recipe['manifestSHA256']
    assert recipe['projectionQualification']['status'] == 'ALL_GENERATED_SCALAR_FUNCTIONS_MATCH_PRIOR_COPY_LAYOUT'
    original = Path(old['localInputBinding']['files'][0]['localPreparationFile'])
    assert sha(original) == old['gameSHA256'] == manifest['inputSHA256']
    busy = {'clang', 'clang++', 'ld', 'make', 'cmake', 'xcodebuild', 'swiftc', 'swift-frontend', 'owned-startup'}
    assert not any(Path(n.strip()).name in busy for n in subprocess.check_output(['ps', '-Ao', 'comm='], text=True).splitlines())
    out = args.output.resolve()
    out.relative_to(ROOT / 'Reports/local')
    out.mkdir(parents=True, exist_ok=False)
    names = set(checks['sourceSHA256']) | {str(Path(__file__).relative_to(ROOT))}
    report = dict(status='BUILDING_LOCAL_GTA_ENVIRONMENT', stage='freeze', startedUTC=datetime.now(timezone.utc).isoformat(),
                  previousStartupReceiptSHA256=sha(prior / 'receipt.json'), previousVerifiedAnalysisSHA256=sha(analysis_path),
                  environmentQualificationSHA256=sha(args.checks), preparedReceiptSHA256=sha(prepared / 'receipt.json'),
                  gameSHA256=old['gameSHA256'], manifestSHA256=old['manifestSHA256'], localInputBinding=old['localInputBinding'],
                  sourceSHA256={n: sha(ROOT / n) for n in sorted(names)}, commands=[],
                  reusedTranslationObjectsSHA256=old['reusedTranslationObjectsSHA256'], intentionalChangedRuntimeSources=sorted(changed),
                  ownerRawCommandLine='GTA5.exe', ownerSelectedExtraArguments=[], ownerEnvironment=['JSNOW_RUNTIME=JSNOW'],
                  ownerEnvironmentUTF16Hex=('JSNOW_RUNTIME=JSNOW\0\0').encode('utf-16-le').hex(),
                  originalEntryRestarted=True, originalGuestInstructionsSkipped=0, guestCheckpointRestored=False,
                  originalGamePatched=False, liveByteGuardsRequired=True, instructionCeiling=18000000000,
                  nativeWallSeconds=1485, processDeadlineSeconds=1500, targetFollowupInstructions=100000,
                  phoneUsed=False, startupComplete=False, graphicsInitialized=False, gameplayQualified=False,
                  fps120Qualified=False, phone10PercentQualified=False, fiveHourHeatQualified=False)
    lane = ROOT / 'Reports/local/wine-pipeline.log'

    def store():
        (out / 'receipt.json').write_text(json.dumps(report, indent=2) + '\n')

    def run(command, label, timeout=300):
        command = list(map(str, command))
        if label == 'reentry':
            command = ['/usr/bin/caffeinate', '-i', *command]
        report['commands'].append(command)
        report['stage'] = label
        store()
        began = time.monotonic()
        with (out / (label + '.stdout')).open('w') as stdout, (out / (label + '.stderr')).open('w') as stderr:
            subprocess.run(command, cwd=ROOT, stdout=stdout, stderr=stderr, timeout=timeout, check=True)
        report[label + 'ElapsedSeconds'] = time.monotonic() - began
        store()
        return (out / (label + '.stdout')).read_text()

    with lane.open('a') as stream:
        stream.write('\nJSNOW GTA ENVIRONMENT original-entry sole build/run lane ' + out.name + '\n')
    try:
        for name in names:
            destination = out / 'sources' / name
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes((ROOT / name).read_bytes())
        for name, digest in report['reusedTranslationObjectsSHA256'].items():
            assert sha(name) == digest, name
        previous_harness = (prior / 'OwnedStartupProfile.c').read_text()
        assert sha(prior / 'OwnedStartupProfile.c') == old['copiedHarnessSHA256']
        anchor = '    if(!jn_prepared_win32_configure_command_line(windows,argv[1]))return 3;\n'
        units = [ord(c) for c in 'JSNOW_RUNTIME=JSNOW'] + [0, 0]
        declaration = '    const uint16_t environment[]={' + ','.join(map(str, units)) + '};\n'
        declaration += '    if(!jn_prepared_win32_configure_environment(windows,environment,sizeof(environment)/sizeof(environment[0])))return 3;\n'
        assert previous_harness.count(anchor) == 1
        text = previous_harness.replace(anchor, anchor + declaration)
        # Read-only post-stop observation through actual checked guest memory.
        # This supplies no result, executes no guest instruction and exposes no
        # host pointer; the previous execution loop and diagnostics are intact.
        capture = '''    {
        uint64_t address=0;
        for(unsigned i=0;i<observer->count;i++) {
            const JNStartupAPICall *call=observer->calls+i;
            if(call->entry && !strcmp(call->entry->name,"GetEnvironmentStringsW") && call->handled)address=call->rax_after;
        }
        const uint8_t *bytes=address && observer->cpu ? jn_prepared_memory(observer->cpu,address,sizeof(environment),0):NULL;
        printf(",\\"environmentAtStop\\":{\\"address\\":\\"0x%llx\\",\\"bytes\\":%zu,\\"readable\\":%s,\\"hex\\":\\"",(unsigned long long)address,sizeof(environment),bytes ? "true":"false");
        if(bytes)for(size_t i=0;i<sizeof(environment);i++)printf("%02x",bytes[i]);
        printf("\\"}");
    }
'''
        end = '    printf(",\\"observationTargetReached\\":'
        assert text.count(end) == 1
        text = text.replace(end, capture + end)
        assert text.replace(declaration, '').replace(capture, '') == previous_harness
        harness = out / 'OwnedStartupProfile.c'
        harness.write_text(text)
        report['copiedHarnessSHA256'] = sha(harness)
        report['onlyHarnessEnvironmentDeclarationAndPostStopReadAdded'] = True
        flags = ['-std=c11', '-O3', '-flto=thin', '-Wall', '-Wextra', '-Werror', '-I', out / 'sources/jsnow/Windows', '-I', out / 'sources/Tests']
        phase = out / 'phase-checks'
        objects = list(report['reusedTranslationObjectsSHA256'])
        run(['xcrun', 'clang', *flags, out / 'sources/Tests/PreparedStartupPhaseChecks.c', *objects, '-o', phase], 'phase-build')
        invocation = next(c for c in old['commands'] if Path(c[0]).name == 'phase-checks')
        actual = json.loads(run([phase, *invocation[1:]], 'phase-checks'))
        assert actual == old['optimizedFunctionChecks']
        report['optimizedFunctionChecks'] = actual
        guard_receipt = read(BASE / 'file-type-v3/receipt.json')
        guard = BASE / 'file-type-v3/memory-O3'
        assert sha(guard) == guard_receipt['artifactSHA256']['memory-O3']
        actual = json.loads(run([guard], 'core-guards'))
        assert actual == old['optimizedGuardChecks']
        report['optimizedGuardChecks'] = actual
        previous = next(c for c in old['commands'] if '-o' in c and Path(c[c.index('-o') + 1]).name == 'owned-startup')
        command = [str(out / 'sources' / Path(x).relative_to(prior / 'sources')) if x.startswith(str(prior / 'sources') + '/') else
                   str(harness) if x == str(prior / 'OwnedStartupProfile.c') else x for x in previous]
        command[command.index('-o') + 1] = str(out / 'owned-startup')
        run(command, 'host-build')
        report['hostSHA256'] = sha(out / 'owned-startup')
        assert all(sha(ROOT / n) == h for n, h in report['sourceSHA256'].items())
        report['status'] = 'RUNNING_LOCAL_GTA_ENVIRONMENT_ORIGINAL_STARTUP'
        store()
        result = json.loads(run([out / 'owned-startup', 'GTA5.exe', '18000000000', '58895291', '58895291', '1485', '100000'], 'reentry', 1500))
        report['result'] = result
        report['finishedUTC'] = datetime.now(timezone.utc).isoformat()
        assert result['nativeInstructions'] <= 18000000000 and not result['interpreterInstructions'] and not result['apiTraceTruncated']
        prefix = old['result']['sliceSamples'][:-1]
        common = min(len(prefix), len(result['sliceSamples']) - 1)
        assert prefix[:common] == result['sliceSamples'][:common]
        report['recordedPrefixSamplesMatched'] = common
        if result['observationWallLimitReached']:
            report['status'] = 'LOCAL_GTA_ENVIRONMENT_WALL_BOUND_NOT_GAMEPLAY'
        else:
            assert common == len(prefix)
            report['clockAndLookupArithmetic'] = [lookup_prefix(r, manifest['operations']) for r in [old, report]]
            prior_trace = old['result']['apiTrace']
            assert len(prior_trace) == 95 and len(result['apiTrace']) >= 96
            permitted = {26: {'outputAfter'}, 27: {'raxBefore'}, 29: {'outputAfter'}, 31: {'raxAfter'},
                         32: {'raxBefore', 'raxAfter'}, 33: {'raxBefore'}}
            for x, y in zip(prior_trace, result['apiTrace'][:95]):
                number = x['call']
                assert number == y['call']
                fields = {k for k in x.keys() | y.keys() if x.get(k) != y.get(k)}
                if number == 95:
                    assert fields <= {'stackArgumentSlots'}
                    old_slots, new_slots = x['stackArgumentSlots'], y['stackArgumentSlots']
                    assert old_slots[1] == new_slots[1]
                    assert {k: v for k, v in old_slots[0].items() if k != 'value'} == {k: v for k, v in new_slots[0].items() if k != 'value'}
                    for trace, slot in [(prior_trace, old_slots[0]), (result['apiTrace'], new_slots[0])]:
                        qpc = trace[28]['outputAfter']
                        assert qpc['address'] == slot['address'] and qpc['bytes'] == 8
                        assert int(slot['value'], 16) == int.from_bytes(bytes.fromhex(qpc['hex']), 'little')
                else:
                    assert fields <= permitted.get(number, {'raxBefore'} if 35 <= number <= 62 else set())
                    if 'outputAfter' in fields:
                        assert {k: v for k, v in x['outputAfter'].items() if k != 'hex'} == {k: v for k, v in y['outputAfter'].items() if k != 'hex'}
            report['backendPrefixRecordsCompared'] = 95
            calls = [c for c in result['apiTrace'][95:] if c['function'] == 'GetEnvironmentStringsW' and c['ip'] == '0x141809555']
            assert calls and calls[0]['handled'] == 1 and int(calls[0]['raxAfter'], 16) >= 0x72001000
            assert calls[0]['lastErrorBefore'] == calls[0]['lastErrorAfter'] == 0
            observed = result['environmentAtStop']
            assert observed['readable'] and observed['address'] == calls[0]['raxAfter']
            assert observed['hex'] == report['ownerEnvironmentUTF16Hex'] and observed['bytes'] == len(units) * 2
            report['actualReachedGetEnvironmentStringsWHandled'] = True
            report['actualReturnedEnvironmentBytesMatched'] = True
            report['previousCodeBoundaryAdvanced'] = result['nativeInstructions'] > old['result']['nativeInstructions'] and result['resumeAddress'] != old['result']['resumeAddress']
            report['status'] = 'LOCAL_GTA_ENVIRONMENT_BOUNDARY_PASSED_NOT_GAMEPLAY'
        assert sha(original) == report['gameSHA256'] and all(sha(ROOT / n) == h for n, h in report['sourceSHA256'].items())
        report['stage'] = 'complete'
    except BaseException as error:
        report['status'] = 'INCOMPLETE'
        report['failure'] = type(error).__name__ + ': ' + str(error)
        raise
    finally:
        report['finishedUTC'] = datetime.now(timezone.utc).isoformat()
        report['artifactSHA256'] = {str(p.relative_to(out)): sha(p) for p in out.rglob('*') if p.is_file() and p.name != 'receipt.json'}
        store()
        with lane.open('a') as stream:
            stream.write('JSNOW GTA ENVIRONMENT DONE ' + report['status'] + ' lane released\n')
    print(json.dumps({k: report.get(k) for k in ['status', 'actualReachedGetEnvironmentStringsWHandled', 'actualReturnedEnvironmentBytesMatched', 'reentryElapsedSeconds']}))


if __name__ == '__main__':
    main()
