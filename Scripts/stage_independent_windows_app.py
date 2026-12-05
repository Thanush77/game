#!/usr/bin/env python3
"""Freeze a signed main app containing the independent interpreter prototype.

No install, account, game-file or debugger actions. The default GTA engine is
retained. Passing these host checks does not qualify standalone GTA startup.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import plistlib
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[1]
BASELINE = ROOT / 'Reports/local/startup-after-offline-20261004/PCGameRuntime.app/PCGameRuntime'
BASELINE_HASH = '9ea9fbfd91873837d2c9d424684b2c5dee76afc84551fa731b529023d9fdd2e7'
REQUIRED = {
    'RuntimeDeviceProbe/PCIndependentWindows.c', 'RuntimeDeviceProbe/IndependentWindowsAPI.c',
    'RuntimeDeviceProbe/PCIndependentWindows.h', 'RuntimeDeviceProbe/IndependentWindowsAPI.h',
    'PCGameRuntime/Core/IndependentWindows/PEWindowsLauncher.swift',
    'IndependentWindowsApp/IndependentWindowsSession.swift',
}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--host-dir', type=Path, default=ROOT / 'Reports/local/independent-threads-20261004')
    parser.add_argument('--output', type=Path, default=ROOT / 'Reports/local/independent-threads-20261004/main-ios')
    parser.add_argument('--build', action='store_true', help='Generate and run the sole optimized native build before staging.')
    args = parser.parse_args()
    host, out = args.host_dir.resolve(), args.output.resolve()
    qualification = json.loads((host / 'threaded-game-report.json').read_text())
    thread_report = json.loads((host / 'thread-report.json').read_text())
    hashes = qualification.get('sourceSHA256', {})
    if qualification.get('passed') is not True or thread_report.get('passed') is not True:
        raise RuntimeError('Both worker/TLS and whole-window workloads must pass before packaging.')
    if not REQUIRED.issubset(hashes) or any(digest(ROOT / name) != hashes[name] for name in REQUIRED):
        raise RuntimeError('Rerun the host checker against the current independent runtime sources.')
    fixture_hash = digest(host / 'threaded-game.exe')
    if fixture_hash != qualification.get('testedExecutableSHA256'):
        raise RuntimeError('The original Windows workload differs from the host-tested executable.')
    if digest(BASELINE) != BASELINE_HASH:
        raise RuntimeError('The preserved working GTA build changed.')
    out.mkdir(parents=True, exist_ok=True)
    app = out / 'PCGameRuntime.app'
    if app.exists():
        raise RuntimeError('Preserve the frozen candidate; choose a new output directory.')
    if args.build:
        if host != ROOT / 'Reports/local/independent-threads-20261004':
            raise RuntimeError('The generator currently qualifies the default original Windows workload directory.')
        subprocess.run(['python3', 'Scripts/generate_project.py', '--wine-runtime', '--jit-free-bridge',
                        '--telegram-client', '--independent-windows'], cwd=ROOT, check=True)
        with (out / 'build.log').open('w') as log:
            subprocess.run(['xcodebuild', '-project', 'PCGameRuntime.xcodeproj', '-scheme', 'PCGameRuntime',
                '-configuration', 'Debug', '-destination', 'generic/platform=iOS', '-derivedDataPath', 'DerivedData',
                '-jobs', '2', 'DEVELOPMENT_TEAM=5D24ZUVL72', 'SWIFT_OPTIMIZATION_LEVEL=-O', 'build'],
                cwd=ROOT, check=True, stdout=log, stderr=subprocess.STDOUT)
    source = ROOT / 'DerivedData/Build/Products/Debug-iphoneos/PCGameRuntime.app'
    subprocess.run(['codesign', '--verify', '--deep', '--strict', str(source)], check=True)
    info = plistlib.loads((source / 'Info.plist').read_bytes())
    if info.get('CFBundleIdentifier') != 'local.PCGameRuntime':
        raise RuntimeError('Only the main app can be staged by this script.')
    if digest(source / 'threaded-game.exe') != fixture_hash:
        raise RuntimeError('The main app does not embed the qualified original Windows workload.')
    symbols = subprocess.check_output(['xcrun', 'nm', '-aU', str(source / 'PCGameRuntime')], text=True,
                                      stderr=subprocess.DEVNULL)
    for symbol in ('_pc_independent_windows_run', '_pc_independent_debugger_attached',
                   '_pc_wine_probe_start', '_pcgr_telegram_create'):
        if symbol not in symbols:
            raise RuntimeError('Missing main-app backend symbol: ' + symbol)
    shutil.copytree(source, app)
    subprocess.run(['codesign', '--verify', '--deep', '--strict', str(app)], check=True)
    integration_sources = ['Scripts/generate_project.py', 'RuntimeDeviceProbe/ExecutionProbe.h',
        'IndependentWindowsApp/IndependentWindowsApp.swift', 'PCGameRuntime/App/PCGameRuntimeApp.swift']
    record = {
        'schemaVersion': 1, 'recordedAt': datetime.now(timezone.utc).isoformat(),
        'status': 'SIGNED_MAIN_APP_NOT_INSTALLED', 'bundleID': info['CFBundleIdentifier'],
        'appPath': str(app.relative_to(ROOT)), 'executableSHA256': digest(app / 'PCGameRuntime'),
        'fixtureSHA256': fixture_hash, 'qualifiedHostReport': str((host / 'threaded-game-report.json').relative_to(ROOT)),
        'workerAndTLSCases': len(thread_report['cases']), 'sourceSHA256': hashes,
        'integrationSourceSHA256': {name: digest(ROOT / name) for name in integration_sources},
        'independentBackendEmbedded': True, 'independentBackendLaunchArgument': '--run-independent-windows',
        'independentPrototypeRequiresDebuggerPreparation': False,
        'defaultGTAEngine': 'existing Wine/FEX/DXMT; still needs preparation for a fresh launch',
        'telegramClientEmbedded': True, 'accountAuthenticated': False,
        'workingGameplayBuildPreserved': digest(BASELINE) == BASELINE_HASH,
        'gameFilesChanged': False, 'installed': False, 'physicalIPhoneTested': False,
        'gtaVTested': False, 'standaloneGTAStartupVerified': False, 'consumerStartupTargetSeconds': 60,
    }
    (out / 'validation.json').write_text(json.dumps(record, indent=2) + '\n')
    with (ROOT / 'Reports/local/wine-pipeline.log').open('a') as log:
        log.write('STEP independent-main-app SIGNED_NOT_INSTALLED ' + record['recordedAt'] +
                  '; one main app; original gameplay preserved; standalone GTA not qualified\n')
    print('Signed main app staged with independent prototype; GTA cold startup is not qualified.')


if __name__ == '__main__':
    main()
