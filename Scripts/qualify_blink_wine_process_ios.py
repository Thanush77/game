#!/usr/bin/env python3
"""Check physical Blink/Wine process evidence; never qualify GTA from fixtures."""
import argparse
import hashlib
import json
import math
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path,
                        default=ROOT/'Reports/local/blink-wine-process-20261005/ios')
    args = parser.parse_args()
    out = args.output.resolve()
    names = ('device-result.json', 'manifest.json', 'launch.json', 'launch-witness.json', 'install.json')
    report, manifest, launch, witness, install = [json.loads((out/name).read_text()) for name in names]
    failures = []

    def check(condition, label):
        if not condition:
            failures.append(label)

    def identity(path, expected, label):
        check(path.is_file() and sha(path) == expected, label)

    check(report.get('scope') == 'PHYSICAL IPHONE TEST', 'physical scope')
    check(report.get('hardwareModel') == 'iPhone18,2', 'expected iPhone hardware')
    check(report.get('cpuBackend') == manifest.get('cpuBackend') == 'Blink experimental', 'Blink backend')
    check(report.get('passed') is True, 'reported guest success')
    check(manifest.get('jitEnabled') is False, 'JIT compiled out')
    for key in ('debuggerState', 'debuggerStateAfter'):
        check(type(report.get(key)) is int and report[key] == 0, key)
    for key in ('debuggerPreparationRequested', 'hostExecutableAllocationRequested',
                'networkRequested', 'independentGTAStartupTested'):
        check(report.get(key) is False, key+' must remain false')
    for key in ('gtaVTested', 'standaloneGta60SecondsQualified', 'fullWindowsIntegrationQualified'):
        check(report.get(key) is False and manifest.get(key) is False, key+' must remain false')
    check(manifest.get('blinkRevision') == 'f006a4fc6f9b8de9272504fdff0dbbe5ce5dc580', 'pinned Blink revision')
    arm = ROOT/'ThirdParty/build/blink-interpreter-ios'
    identity(arm/'libblink-nojit.a', manifest.get('armCoreSha256'), 'ARM interpreter archive identity')
    identity(arm/'config.h', manifest.get('armConfigSha256'), 'ARM config identity')
    check('\n#define DISABLE_JIT\n' in (arm/'config.h').read_text(), 'ARM no-JIT config')
    app = out/'RuntimeDeviceProbe.app'
    identity(app/'RuntimeDeviceProbe', manifest.get('executableSha256'), 'signed executable identity')
    identity(out/'BlinkWineProcessProbeApp.swift', manifest.get('generatedSwiftSha256'), 'compiled Swift identity')
    identity(ROOT/'Tests/WineFreshProcessProbeApp.swift', manifest.get('originalSwiftSha256'), 'original Swift identity')
    for name, digest in manifest.get('hostQualifiedSourceSha256', {}).items():
        identity(ROOT/name, digest, 'host-qualified source: '+name)
    for name, digest in manifest.get('buildOnlySourceSha256', {}).items():
        identity(ROOT/name, digest, 'iOS source: '+name)
    check(len(manifest.get('buildOnlySourceSha256', {})) == 2, 'iOS-only sources pinned')
    host = out.parent/'host/integration.json'
    identity(host, manifest.get('hostReportSha256'), 'host integration report identity')
    host_result = json.loads(host.read_text())
    check(host_result.get('passed') is True and host_result.get('backend') == 'blink' and
          host_result.get('adapterBoundaryTestsPassed') is True and
          host_result.get('addressSanitizer') is True and host_result.get('undefinedBehaviorSanitizer') is True,
          'passing sanitized host integration')
    fixture = ROOT/'PCGameRuntime/Fixtures/jit-free-wine-fresh'
    expected = json.loads((fixture/'expected.json').read_text())['sha256']
    check(len(expected) == 8 and report.get('moduleSHA256') == manifest.get('fixtureSha256') == expected,
          'exact original Wine/fixture identities reported by device')
    for name, digest in expected.items():
        identity(app/'jit-free-wine-fresh'/name, digest, 'packaged fixture: '+name)
        identity(fixture/name, digest, 'original fixture: '+name)
    nls = manifest.get('nlsSha256', {})
    check(len(nls) == 7, 'seven original NLS files pinned')
    for name, digest in nls.items():
        identity(app/'nls'/name, digest, 'packaged NLS: '+name)
        identity(ROOT/'ThirdParty/downloads/madeira/app/Madeira/nls'/name, digest, 'original NLS: '+name)
    try:
        recorded = datetime.fromisoformat(report['recordedAt'].replace('Z', '+00:00'))
        requested = datetime.fromisoformat(witness['requestedAt'].replace('Z', '+00:00'))
        check(recorded >= requested, 'fresh report after explicit launch request')
        check(bool(report.get('runID')) and report['runID'] != witness.get('previousRunID'), 'fresh run ID')
        options = launch['result']['launchOptions']
        check(launch['info']['outcome'] == 'success' and options['startStopped'] is False and
              options['terminateExistingInstances'] is True, 'ordinary fresh launch without debugger')
        check(install['info']['outcome'] == 'success', 'successful separate probe install')
        check(install['result']['deviceIdentifier'] == launch['result']['deviceIdentifier'], 'same device installed and launched')
        installed = install['result']['installedApplications']
        check(len(installed) == 1 and installed[0]['bundleID'] == 'local.RuntimeDeviceProbe', 'separate probe bundle installed')
        check('local.RuntimeDeviceProbe' in launch['info']['arguments'], 'separate probe bundle launched')
        paths = [Path(value) for value in install['info']['arguments'] if value.endswith('/RuntimeDeviceProbe.app')]
        check(len(paths) == 1 and (paths[0] if paths[0].is_absolute() else ROOT/paths[0]).resolve() == app,
              'install uses the verified local executable')
    except (KeyError, ValueError, TypeError):
        check(False, 'valid launch/install witness')
    cases = report.get('wineProcesses', [])
    expected_cases = [('fresh-main.exe', 511, 0, 2, 3, 104, 1),
                      ('fresh-exit.exe', 7, 22, 1, 2, 73, 0),
                      ('fresh-nt-exit.exe', 7, 22, 1, 2, 70, 0)]
    check(type(cases) is list and len(cases) == 3, 'exactly three Windows processes')
    for case, (name, checks, returned, created, exited, nt_calls, unix_calls) in zip(cases, expected_cases):
        check(case.get('executable') == name and case.get('scope') == 'Original Wine normal process loader',
              'normal original loader for '+name)
        check(case.get('passed') is True and case.get('gtaVTested') is False, 'successful authored process: '+name)
        for key, value in {'checks': checks, 'returnValue': returned, 'returned': 1,
                           'threadsCreated': created, 'threadsExited': exited, 'imagesMapped': 2,
                           'ntCalls': nt_calls, 'ntUnimplementedCalls': 15, 'unixCalls': unix_calls,
                           'unixUnsupportedCalls': 0, 'outstandingThreads': 0, 'outstandingKernelHandles': 0,
                           'adapterStatus': 0, 'engineError': 0, 'faultAddress': 0,
                           'faultInstructionPointer': 0, 'lastNtStatus': 0}.items():
            check(type(case.get(key)) is int and case[key] == value, name+': '+key)
    ms = report.get('runMilliseconds')
    check(type(ms) in (int, float) and math.isfinite(ms) and 0 < ms < 60000, 'bounded positive fixture time')
    qualification = {
        'status': 'PHYSICAL_BLINK_WINE_PROCESSES_PASS_ONLY' if not failures else 'UNQUALIFIED',
        'passed': not failures, 'scope': 'Three authored Windows processes through original Wine and Blink',
        'runID': report.get('runID'), 'hardwareModel': report.get('hardwareModel'),
        'osVersion': report.get('osVersion'), 'runMilliseconds': ms,
        'debuggerBefore': report.get('debuggerState'), 'debuggerAfter': report.get('debuggerStateAfter'),
        'gtaVTested': False, 'fullWindowsIntegrationQualified': False,
        'standaloneGta60SecondsQualified': False, 'offlineDisconnectedTested': False,
        'failures': failures,
        'limitations': ['USB-connected ordinary launch; no debugger or executable-pool preparation',
                        'Authored process tests, not GTA startup, rendering or gameplay',
                        'Fifteen unsupported NT calls per fixture; full Windows integration remains incomplete',
                        'Fixture duration excludes app launch; no GTA timing or disconnected launch claim'],
        'evidenceSha256': {name: sha(out/name) for name in names},
        'qualifiedAt': datetime.now(timezone.utc).isoformat()
    }
    (out/'qualification.json').write_text(json.dumps(qualification, indent=2)+'\n')
    print(json.dumps({key: qualification[key] for key in ('status', 'passed', 'runMilliseconds', 'failures')}, indent=2))
    if failures:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
