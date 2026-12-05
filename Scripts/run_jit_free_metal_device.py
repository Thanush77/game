#!/usr/bin/env python3
"""Run or qualify isolated original Wine/DXMT Metal component probes.

Device installation and launch require --device and explicit --install. Only
local.RuntimeDeviceProbe is installed or restarted. No debugger/pool preparation
is performed. --qualify-report reads an existing record without device actions.
This connected-host component test does not qualify offline GTA startup.
--queue selects a bounded empty command-buffer submission, without rendering.
"""

import argparse
import copy
import datetime
import hashlib
import json
import math
import plistlib
import re
import subprocess
import time
import uuid
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / 'Reports/local/jit-free-metal-20261004/ios-probe'
BUNDLE = 'local.RuntimeDeviceProbe'
EXECUTABLE = 'RuntimeDeviceProbe'
REPORT = 'Documents/jit-free-wine-metal-check.json'
PASS_STATUS = 'PASS — original Wine/DXMT Metal device enumeration only'
QUEUE_PASS_STATUS = 'PASS — original Wine/DXMT Metal command submission only'
SHADER_PASS_STATUS = 'PASS — original Wine/DXMT Metal library loading only'
# Independent pins from JitFreeWineMetalCheck.swift, not a supplied manifest.
FIXTURE_HASHES = {
    'ntdll.dll': '2d80f89a1847ec0e12a5af63ba1129ead52e873c236d9f4c76259ec99a341e9b',
    'kernelbase.dll': 'acb4bdc3f3c66c1649499d266aab0999feb90c19bc0b828287815d5bceebc129',
    'kernel32.dll': '9945c365c703447cc283dc35afe9ae16bec80d67862f1368c984282e664519b5',
    'ucrtbase.dll': '045b3fb34e8293e40b9dc7dcd48c39cfebfb52345c0bb98239085fa97598aa52',
    'winemetal.dll': '57ad153bddba19a7afbcafb3ae0771db6266876fa72e9182c35d2873036cf2f1',
    'metal-main.exe': '28ad6f978197034926bde6412534994c369a95cf1634f7a9dfbb8c79625cb7a4',
}
MODULE_ORDER = list(FIXTURE_HASHES)
QUEUE_FIXTURE_HASH = 'e584bfbcd9e769fd9a59384eba05580acaef9b5e5fe43ddd9960b2a8dd72b24e'
QUEUE_FIXTURE_HASHES = {name: value for name, value in FIXTURE_HASHES.items() if name != 'metal-main.exe'}
QUEUE_FIXTURE_HASHES['metal-queue.exe'] = QUEUE_FIXTURE_HASH
ALL_FIXTURE_HASHES = dict(FIXTURE_HASHES, **{'metal-queue.exe': QUEUE_FIXTURE_HASH})
SHADER_FIXTURE_HASHES = {name:value for name,value in FIXTURE_HASHES.items() if name!='metal-main.exe'}
SHADER_FIXTURE_HASHES['metal-shader.exe']='b3b3e0d2deb2cd85c6641a5bf9b688d975aaec2b333933707e71a711c21d7c73'
CASE_BASES = [(0x140000000, 0x190000000), (0x150000000, 0x190000000),
              (0x190000000, 0x200000000)]
CASE_COUNTS = {
    'adapterStatus': 0, 'engineError': 0, 'returnValue': 0,
    'failedModule': 0xffffffff, 'bootstrapValue': 0,
    'mappedModules': 6, 'bootstrapCalls': 1,
    'dllAttachCalls': 5, 'dllDetachCalls': 5,
    'unixLibraryBindings': 3, 'unixLibraryCalls': 7, 'nativeCalls': 10,
    'metalChecks': 31, 'metalQueryChecks': 15,
    'faultInstructionPointer': 0, 'faultAddress': 0,
    'providerFailures': 0, 'cleanupFailures': 0,
    'nativeReferences': 0, 'liveHandles': 0,
}
TOP_FALSE = ('gtaVTested', 'independentGTAStartupTested',
             'debuggerPreparationRequested', 'networkRequested',
             'hostExecutableAllocationRequested')
METAL_FALSE = ('hostExecutableAllocationRequested', 'direct3DIntegrated',
               'graphicsRenderingTested', 'windowsThreadsIntegrated', 'gtaVTested',
               'independentGTAStartupTested', 'ucrtDelayImportsResolved')


def _datetime(value):
    if not isinstance(value, str):
        raise ValueError('Expected a timestamp string.')
    result = datetime.datetime.fromisoformat(value.replace('Z', '+00:00'))
    if result.tzinfo is None or result.utcoffset() is None:
        raise ValueError('Timestamp must include its timezone.')
    return result


def _positive_finite(value):
    try:
        return type(value) in (int, float) and math.isfinite(value) and value > 0
    except OverflowError:
        return False


def qualification_errors(report, previous_run=None, not_before=None, queue=False, shader=False):
    """Validate bounded enumeration evidence; never infer GTA/offline readiness."""
    errors = []
    if type(report) is not dict:
        return ['report must be an object']

    def expect(condition, label):
        if not condition:
            errors.append(label)

    expect(type(report.get('schemaVersion')) is int and report['schemaVersion'] == 1,
           'schemaVersion must be 1')
    expect(report.get('scope') == 'PHYSICAL IPHONE TEST', 'physical iPhone scope required')
    hardware = report.get('hardwareModel')
    expect(isinstance(hardware, str) and re.fullmatch(r'iPhone\d+,\d+', hardware) is not None,
           'physical iPhone hardware model required')
    expect(isinstance(report.get('osVersion'), str) and bool(report['osVersion'].strip()),
           'osVersion required')
    run_id = report.get('runID')
    try:
        parsed_id = uuid.UUID(run_id) if isinstance(run_id, str) else None
        valid_id = parsed_id is not None and str(parsed_id).upper() == run_id.upper()
    except (ValueError, AttributeError):
        valid_id = False
    expect(valid_id, 'canonical runID required')
    if previous_run is not None:
        expect(isinstance(run_id, str) and run_id.upper() != str(previous_run).upper(),
               'runID must differ from the previous report')
    try:
        recorded_at = _datetime(report.get('recordedAt'))
        if not_before is not None:
            expect(recorded_at >= _datetime(not_before), 'report predates this launch')
    except (ValueError, TypeError, OverflowError):
        errors.append('valid timezone-aware recordedAt/launch timestamp required')
    expect(type(report.get('debuggerState')) is int and report['debuggerState'] == 0,
           'debuggerState must be integer zero')
    expect(report.get('passed') is True, 'top-level passed must be true')
    expect(not (queue and shader),'one selected workload required')
    expect(report.get('status') == (SHADER_PASS_STATUS if shader else QUEUE_PASS_STATUS if queue else PASS_STATUS),
           'exact component PASS status required')
    for key in TOP_FALSE:
        expect(report.get(key) is False, key + ' must be false')

    metal = report.get('wineMetal')
    if type(metal) is not dict:
        return errors + ['wineMetal must be an object']
    for key in ('passed', 'originalWineDXMTWrappersExecuted', 'nativeMetalEnumerationIntegrated'):
        expect(metal.get(key) is True, 'wineMetal.' + key + ' must be true')
    expect(metal.get('nativeProvider') == 'signed original DXMT iOS table',
           'signed original iOS provider required')
    selected_hashes = SHADER_FIXTURE_HASHES if shader else QUEUE_FIXTURE_HASHES if queue else FIXTURE_HASHES
    expect(metal.get('moduleSHA256') == selected_hashes, 'fixed source/module pins required')
    if shader or 'nativeLibraryLoadingTested' in metal:
        expect(metal.get('nativeLibraryLoadingTested') is shader,'native library evidence must match workload')
    if queue or 'nativeCommandSubmissionTested' in metal:
        expect(metal.get('nativeCommandSubmissionTested') is queue,
               'wineMetal.nativeCommandSubmissionTested must match the selected workload')
    for key in METAL_FALSE:
        expect(metal.get(key) is False, 'wineMetal.' + key + ' must be false')
    cases = metal.get('cases')
    if type(cases) is not list or len(cases) != 3:
        return errors + ['exactly three cases required']
    for index, (case, bases) in enumerate(zip(cases, CASE_BASES)):
        prefix = 'case ' + str(index) + ': '
        if type(case) is not dict:
            errors.append(prefix + 'must be an object')
            continue
        for key in ('passed', 'returned'):
            expect(case.get(key) is True, prefix + key + ' must be true')
        counts = dict(CASE_COUNTS, mainLoadBase=bases[0], metalLoadBase=bases[1])
        if shader:
            counts.update(unixLibraryCalls=19,nativeCalls=25,shaderChecks=63,shaderError=0,
                          dispatchDataCalls=1,librariesCreated=1,functionsCreated=2,nativeLibraryErrors=0,
                          libraryDataBytesAfterCleanup=0)
            expect(case.get('libraryLoadingTested') is True,prefix+'real library workload required')
        if queue:
            polls = case.get('queuePolls')
            valid_polls = type(polls) is int and 0 < polls <= 3000
            expect(valid_polls, prefix + 'queuePolls must be in 1...3000')
            polls = polls if valid_polls else 0
            counts.update(unixLibraryCalls=16 + polls, nativeCalls=22 + polls,
                          queueChecks=31, queueStatus=4, queueCreateCalls=1,
                          commandBufferCalls=1, commitCalls=1, statusCalls=polls,
                          queueBudgetFailures=0)
            expect(case.get('queueSubmissionTested') is True,
                   prefix + 'queueSubmissionTested must be true')
        elif 'queueSubmissionTested' in case:
            expect(case.get('queueSubmissionTested') is False,
                   prefix + 'queueSubmissionTested must be false')
            counts.update({key: 0 for key in ('queueChecks', 'queuePolls', 'queueStatus',
                          'queueCreateCalls', 'commandBufferCalls', 'commitCalls',
                          'statusCalls', 'queueBudgetFailures')})
        for key, value in counts.items():
            expect(type(case.get(key)) is int and case[key] == value,
                   prefix + key + ' must be integer ' + str(value))
        expect(case.get('moduleOrder') == list(selected_hashes), prefix + 'original module order required')
        count = case.get('deviceCount')
        expect(type(count) is int and 0 < count <= 128, prefix + 'deviceCount must be in 1...128')
        # Unsupported initialization services are reported honestly by the
        # checker. They are not required to be zero for this bounded workload.
        for key in ('unixUnimplementedCalls', 'ntUnimplementedCalls', 'lastNtSyscall', 'lastNtStatus'):
            expect(type(case.get(key)) is int and case[key] >= 0,
                   prefix + key + ' must be a nonnegative integer')
        milliseconds = case.get('prepareAndRunMilliseconds')
        expect(_positive_finite(milliseconds),
               prefix + 'finite positive preparation/run time required')
    return errors


def qualify(report, previous_run=None, not_before=None, queue=False, shader=False):
    return not qualification_errors(report, previous_run, not_before, queue,shader)


def read_json(path):
    def object_pairs(pairs):
        value = {}
        for key, item in pairs:
            if key in value:
                raise ValueError('Duplicate JSON field: ' + key)
            value[key] = item
        return value

    def reject_constant(value):
        raise ValueError('Non-finite JSON value: ' + value)

    raw = path.read_bytes()
    if len(raw) > 4 * 1024 * 1024:
        raise ValueError('Diagnostic JSON exceeds the 4 MiB limit.')
    return json.loads(raw, object_pairs_hook=object_pairs, parse_constant=reject_constant)


def verify_build(build, queue=False, shader=False):
    """Check local signed inputs independently; this is not a device hash read."""
    validation = read_json(build / 'validation.json')
    # Accept exactly the pinned enumeration set, selected queue set or both.
    # Actual selected resources are always independently hashed below, so a
    # build record cannot supply different queue/code pins.
    valid_sets = (FIXTURE_HASHES, QUEUE_FIXTURE_HASHES, ALL_FIXTURE_HASHES,SHADER_FIXTURE_HASHES)
    if type(validation) is not dict or validation.get('metalFixtureHashes') not in valid_sets:
        raise RuntimeError('Build validation does not match the fixed Metal fixture pins.')
    expected = validation.get('appBinarySHA256')
    if not isinstance(expected, str) or re.fullmatch(r'[0-9a-f]{64}', expected) is None:
        raise RuntimeError('Build validation requires a complete appBinarySHA256.')
    app = build / (EXECUTABLE + '.app')
    info = plistlib.loads((app / 'Info.plist').read_bytes())
    if info.get('CFBundleIdentifier') != BUNDLE or info.get('CFBundleExecutable') != EXECUTABLE:
        raise RuntimeError('Only the isolated RuntimeDeviceProbe bundle is allowed.')
    digest = hashlib.sha256((app / EXECUTABLE).read_bytes()).hexdigest()
    if digest != expected:
        raise RuntimeError('Local app binary differs from the build validation.')
    selected_hashes = SHADER_FIXTURE_HASHES if shader else QUEUE_FIXTURE_HASHES if queue else FIXTURE_HASHES
    for name, expected_hash in selected_hashes.items():
        actual = hashlib.sha256((app / ('jit-free-wine-shader' if shader else 'jit-free-wine-metal') / name).read_bytes()).hexdigest()
        if actual != expected_hash:
            raise RuntimeError('Local app contains an unpinned Metal fixture: ' + name)
    subprocess.run(['codesign', '--verify', '--deep', '--strict', str(app)], check=True,
                   capture_output=True, text=True, timeout=30)
    return app, digest


def write_json(path, value):
    temporary = path.with_suffix(path.suffix + '.tmp')
    temporary.write_text(json.dumps(value, indent=2, allow_nan=False) + '\n')
    temporary.replace(path)


def self_test():
    """Independent synthetic fixtures exercise report validation, not hardware."""
    run_id = '11111111-2222-4333-8444-555555555555'
    report = dict(schemaVersion=1, runID=run_id, recordedAt='2026-10-04T12:00:00Z',
                  scope='PHYSICAL IPHONE TEST', hardwareModel='iPhone18,2', osVersion='test',
                  debuggerState=0, passed=True, status=PASS_STATUS)
    report.update({key: False for key in TOP_FALSE})
    metal = dict(passed=True, originalWineDXMTWrappersExecuted=True,
                 nativeMetalEnumerationIntegrated=True, nativeProvider='signed original DXMT iOS table',
                 moduleSHA256=dict(FIXTURE_HASHES), cases=[])
    metal.update({key: False for key in METAL_FALSE})
    report['wineMetal'] = metal
    for main, native in CASE_BASES:
        case = dict(CASE_COUNTS, passed=True, returned=True, mainLoadBase=main, metalLoadBase=native,
                    moduleOrder=list(MODULE_ORDER), deviceCount=1, unixUnimplementedCalls=71,
                    ntUnimplementedCalls=17, lastNtSyscall=13, lastNtStatus=0xc0000002,
                    prepareAndRunMilliseconds=50.0)
        metal['cases'].append(case)
    tests = 0

    def check(condition, name):
        nonlocal tests
        tests += 1
        if not condition:
            raise AssertionError(name)

    check(qualify(report), 'valid original component report')
    check(qualify(report, not_before='2026-10-04T11:59:59+00:00'), 'fresh timestamp')
    check(not qualify(report, previous_run=run_id.lower()), 'stale UUID')
    check(not qualify(report, not_before='2026-10-04T12:00:01Z'), 'stale timestamp')
    check(not qualify(report, not_before='2026-10-04T11:59:59'), 'naive timestamp')
    for field, value in [('scope', 'HOST TEST'), ('debuggerState', False), ('debuggerState', 1),
                         ('passed', 1), ('status', 'PASS'), ('runID', ''), ('runID', 'not-a-uuid'),
                         ('recordedAt', 'bad'), ('recordedAt', '2026-10-04T12:00:00'),
                         ('hardwareModel', 'Mac14,1'), ('schemaVersion', True)]:
        changed = copy.deepcopy(report)
        changed[field] = value
        check(not qualify(changed), 'invalid top-level ' + field)
    for field in TOP_FALSE:
        changed = copy.deepcopy(report)
        changed[field] = True
        check(not qualify(changed), 'incorrect scope claim ' + field)
    for field in METAL_FALSE:
        changed = copy.deepcopy(report)
        changed['wineMetal'][field] = True
        check(not qualify(changed), 'incorrect Metal scope claim ' + field)
    for field in ('originalWineDXMTWrappersExecuted', 'nativeMetalEnumerationIntegrated', 'passed'):
        changed = copy.deepcopy(report)
        changed['wineMetal'][field] = False
        check(not qualify(changed), 'missing Metal proof ' + field)
    for value in ([], metal['cases'][:2], metal['cases'] + [metal['cases'][0]], [None] * 3):
        changed = copy.deepcopy(report)
        changed['wineMetal']['cases'] = value
        check(not qualify(changed), 'wrong case population')
    for field, expected in CASE_COUNTS.items():
        changed = copy.deepcopy(report)
        changed['wineMetal']['cases'][2][field] = expected + 1
        check(not qualify(changed), 'incorrect third-case count ' + field)
    for field, value in [('deviceCount', 0), ('deviceCount', 129), ('deviceCount', True),
                         ('returned', 1), ('nativeReferences', False), ('mainLoadBase', CASE_BASES[0][0]),
                         ('metalLoadBase', CASE_BASES[0][1]), ('moduleOrder', []),
                         ('prepareAndRunMilliseconds', float('nan')),
                         ('prepareAndRunMilliseconds', float('inf')),
                         ('prepareAndRunMilliseconds', 10 ** 1000),
                         ('prepareAndRunMilliseconds', 0), ('ntUnimplementedCalls', -1)]:
        changed = copy.deepcopy(report)
        changed['wineMetal']['cases'][2][field] = value
        check(not qualify(changed), 'invalid third-case field ' + field)
    changed = copy.deepcopy(report)
    changed['wineMetal']['nativeProvider'] = 'caller-supplied'
    check(not qualify(changed), 'host provider is not physical proof')
    changed = copy.deepcopy(report)
    changed['wineMetal']['moduleSHA256']['winemetal.dll'] = '0' * 64
    check(not qualify(changed), 'untrusted reported source pin')
    check(not qualify(None), 'non-object report')
    queue_report = copy.deepcopy(report)
    queue_report['status'] = QUEUE_PASS_STATUS
    queue_report['wineMetal']['moduleSHA256'] = dict(QUEUE_FIXTURE_HASHES)
    queue_report['wineMetal']['nativeCommandSubmissionTested'] = True
    for index, case in enumerate(queue_report['wineMetal']['cases']):
        polls = index + 1
        case.update(queueSubmissionTested=True, queuePolls=polls, queueChecks=31,
                    queueStatus=4, queueCreateCalls=1, commandBufferCalls=1,
                    commitCalls=1, statusCalls=polls, queueBudgetFailures=0,
                    unixLibraryCalls=16 + polls, nativeCalls=22 + polls,
                    moduleOrder=list(QUEUE_FIXTURE_HASHES))
    check(qualify(queue_report, queue=True), 'three real completed status/count vectors')
    check(not qualify(queue_report), 'queue evidence does not qualify enumeration mode')
    check(not qualify(report, queue=True), 'enumeration is not command submission')
    for field, value in [('queuePolls', 0), ('queuePolls', 3001), ('queuePolls', True),
                         ('queueStatus', 0), ('queueStatus', 3), ('queueStatus', 5),
                         ('queueStatus', 4.0), ('queueChecks', 15), ('queueCreateCalls', 0),
                         ('commandBufferCalls', 2), ('commitCalls', 0), ('statusCalls', 0),
                         ('queueBudgetFailures', 1), ('nativeCalls', 10),
                         ('unixLibraryCalls', 7), ('queueSubmissionTested', False)]:
        changed = copy.deepcopy(queue_report)
        changed['wineMetal']['cases'][2][field] = value
        check(not qualify(changed, queue=True), 'invalid queue case field ' + field)
    changed = copy.deepcopy(queue_report)
    changed['wineMetal']['moduleSHA256']['metal-queue.exe'] = FIXTURE_HASHES['metal-main.exe']
    check(not qualify(changed, queue=True), 'queue source pin cannot come from enumeration')
    changed = copy.deepcopy(queue_report)
    changed['wineMetal']['nativeCommandSubmissionTested'] = False
    check(not qualify(changed, queue=True), 'missing successful native submission claim')
    print(json.dumps({'passed': True, 'qualificationTests': tests, 'syntheticReportsOnly': True,
                      'gtaStandaloneOfflineReady': False}, indent=2))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--device', help='Physical device identifier; device actions also require --install.')
    parser.add_argument('--install', action='store_true', help='Install and launch only the isolated signed probe.')
    parser.add_argument('--build', type=Path, default=BUILD)
    parser.add_argument('--output', type=Path)
    parser.add_argument('--qualify-report', type=Path, help='Qualify an existing record without device actions.')
    parser.add_argument('--queue', action='store_true', help='Select bounded native command submission, without draw/render APIs.')
    parser.add_argument('--shader', action='store_true', help='Select native Metal library loading through original Windows wrappers; no draw or game.')
    parser.add_argument('--previous-run', help='Optional prior UUID to reject when reading an existing record.')
    parser.add_argument('--not-before', help='Optional timezone-aware minimum report timestamp.')
    parser.add_argument('--self-test', action='store_true', help='Run synthetic qualification tests only.')
    args = parser.parse_args(argv)
    if args.queue and args.shader:parser.error('Select one component workload.')
    if args.self_test:
        if args.device or args.install or args.qualify_report:
            parser.error('--self-test cannot be combined with device/report operations.')
        self_test()
        return 0
    if args.qualify_report:
        if args.device or args.install:
            parser.error('--qualify-report must not install or launch a device app.')
    elif not args.device or not args.install:
        parser.error('A device run requires both --device and explicit --install.')
    if not args.qualify_report and (args.previous_run or args.not_before):
        parser.error('Device runs capture their own previous UUID and launch timestamp.')
    if args.not_before is not None:
        try:
            _datetime(args.not_before)
        except (ValueError, TypeError, OverflowError) as error:
            parser.error(str(error))

    app, app_hash = verify_build(args.build, args.queue, args.shader)
    output = args.output or args.build / 'device'
    output.mkdir(parents=True, exist_ok=True)
    previous_run, not_before = args.previous_run, args.not_before

    if args.qualify_report:
        destination = args.qualify_report
        report = read_json(destination)
    else:
        def device(name, command, required=True):
            operation_json = output / (name + '.json')
            operation_json.unlink(missing_ok=True)
            result = subprocess.run(['xcrun', 'devicectl', '--timeout', '20', '--json-output',
                                     str(operation_json), 'device', *command], capture_output=True,
                                    text=True, timeout=30)
            (output / (name + '.log')).write_text(result.stdout + result.stderr)
            if required and result.returncode:
                raise RuntimeError('Device operation failed: ' + name)
            return result.returncode == 0

        def copy_report(name, destination):
            destination.unlink(missing_ok=True)
            return device(name, ['copy', 'from', '--device', args.device,
                          '--domain-type', 'appDataContainer', '--domain-identifier', BUNDLE,
                          '--source', REPORT, '--destination', str(destination)], required=False)

        # Installation preserves this probe's data. Copy the old report first
        # so a previous PASS can never satisfy the subsequent launch.
        previous_path = output / 'previous-metal-report.json'
        if copy_report('previous-report', previous_path) and previous_path.exists():
            try:
                previous = read_json(previous_path)
                previous_run = previous.get('runID') if isinstance(previous, dict) else None
            except (ValueError, UnicodeError):
                previous_run = None
        device('install', ['install', 'app', '--device', args.device, str(app)])
        # The app records whole seconds. Floor the host timestamp to permit a
        # report written in the same second, and separately reject its old UUID.
        not_before = datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0).isoformat()
        device('launch', ['process', 'launch', '--device', args.device, '--terminate-existing',
                          BUNDLE, '--', '--native-interpreter-metal-shader-check' if args.shader else '--native-interpreter-metal-queue-check' if args.queue else
                          '--native-interpreter-metal-check'])
        destination = output / ('connected-metal-shader-report.json' if args.shader else 'connected-metal-queue-report.json' if args.queue else 'connected-metal-report.json')
        report = None
        for attempt in range(10):
            if copy_report('metal-report-' + str(attempt), destination) and destination.exists():
                try:
                    candidate = read_json(destination)
                    candidate_id = candidate.get('runID') if isinstance(candidate, dict) else None
                    new_id = candidate_id is not None and (previous_run is None or
                             str(candidate_id).upper() != str(previous_run).upper())
                    if new_id and candidate.get('status') != 'RUNNING' and \
                            _datetime(candidate.get('recordedAt')) >= _datetime(not_before):
                        report = candidate
                        break
                except (ValueError, TypeError, UnicodeError, OverflowError):
                    pass
            time.sleep(1)
        if report is None:
            raise RuntimeError('No fresh completed Metal report; no pass inferred.')

    errors = qualification_errors(report, previous_run, not_before, args.queue,args.shader)
    assessment = {
        'scope': 'Original AMD64 Wine/DXMT wrappers to signed native Metal ' +
                 ('library loading only' if args.shader else 'empty command submission only' if args.queue else 'enumeration only'),
        'passed': not errors, 'qualificationErrors': errors,
        'evidenceMode': 'existing report qualification' if args.qualify_report else 'connected host invocation',
        'connectedHostInvocation': not bool(args.qualify_report),
        'manualOfflineRunCollected': False, 'conditionsAutomaticallyAttested': False,
        'gtaStandaloneOfflineReady': False, 'gtaVTested': False,
        'independentGTAStartupTested': False, 'direct3DIntegrated': False,
        'graphicsRenderingTested': False, 'windowsThreadsIntegrated': False,
        'nativeCommandSubmissionTested': args.queue and not errors,
        'nativeLibraryLoadingTested':args.shader and not errors,
        'bundleIdentifier': BUNDLE, 'reportPath': str(destination),
        'runID': report.get('runID') if isinstance(report, dict) else None,
        'localAppBinarySHA256': app_hash,
        'metalFixtureHashes': dict(SHADER_FIXTURE_HASHES if args.shader else QUEUE_FIXTURE_HASHES if args.queue else FIXTURE_HASHES),
        'deviceInstalledByThisInvocation': args.install,
        'freshnessCheckedAgainstLaunch': not bool(args.qualify_report),
    }
    write_json(output / 'assessment.json', assessment)
    print(json.dumps(assessment, indent=2, allow_nan=False))
    return 0 if not errors else 1


if __name__ == '__main__':
    raise SystemExit(main())
