#!/usr/bin/env python3
"""Package the separate independent Windows prototype; main gameplay stays intact."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import plistlib
import re
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[1]

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=ROOT/'Reports/local/independent-windows-20261004/ios')
    parser.add_argument('--host-dir',type=Path,default=ROOT/'Reports/local/independent-windows-20261004')
    parser.add_argument('--host-report',default='host-report.json')
    parser.add_argument('--fixture',default='independent-windows-game.exe')
    parser.add_argument('--profile-app', type=Path,
                        default=ROOT/'Reports/local/jit-free-metal-20261004/ios-queue/RuntimeDeviceProbe.app')
    args = parser.parse_args()
    host = args.host_dir.resolve()
    report = json.loads((host/args.host_report).read_text())
    if report.get('passed') is not True:
        raise RuntimeError('Host whole-game path must pass before packaging it.')
    engine = ROOT/'ThirdParty/build/unicorn-tci-current-ios'
    audit = json.loads((ROOT/'Reports/unicorn-tci-ios-build.json').read_text())
    digest = lambda file: hashlib.sha256(file.read_bytes()).hexdigest()
    if digest(host/args.fixture)!=report.get('testedExecutableSHA256'):
        raise RuntimeError('Host qualification does not match this fixture; rerun its host checker.')
    required_sources={'RuntimeDeviceProbe/PCIndependentWindows.c','RuntimeDeviceProbe/IndependentWindowsAPI.c',
                      'RuntimeDeviceProbe/PCIndependentWindows.h','RuntimeDeviceProbe/IndependentWindowsAPI.h',
                      'PCGameRuntime/Core/IndependentWindows/PEWindowsLauncher.swift','IndependentWindowsApp/IndependentWindowsSession.swift'}
    hashes=report.get('sourceSHA256',{})
    if not required_sources.issubset(hashes) or any(digest(ROOT/s)!=hashes[s] for s in required_sources):
        raise RuntimeError('Host qualification does not match the current interpreter/kernel sources.')
    if digest(engine/'libunicorn.a') != audit['archiveSHA256'] or \
            '#define CONFIG_TCG_INTERPRETER 1' not in (engine/'config-host.h').read_text():
        raise RuntimeError('Reviewed iOS TCI archive/configuration required.')
    profile = args.profile_app/'embedded.mobileprovision'
    signed_profile = plistlib.loads(subprocess.check_output(['security', 'cms', '-D', '-i', str(profile)], stderr=subprocess.DEVNULL))
    entitlements = signed_profile['Entitlements']
    if entitlements.get('application-identifier') != '5D24ZUVL72.local.RuntimeDeviceProbe':
        raise RuntimeError('Expected existing separate probe profile; main app is never replaced.')
    identities = subprocess.check_output(['security', 'find-identity', '-v', '-p', 'codesigning'], text=True)
    certificate_hashes = {hashlib.sha1(item).hexdigest().upper() for item in signed_profile['DeveloperCertificates']}
    identity = next((sha for sha in re.findall(r'\b[0-9A-F]{40}\b', identities) if sha in certificate_hashes), None)
    if not identity: raise RuntimeError('No installed signing identity matches the separate probe profile.')
    out = args.output.resolve(); out.mkdir(parents=True, exist_ok=True)
    app = out/'RuntimeDeviceProbe.app'; app.mkdir(exist_ok=True)
    sdk = subprocess.check_output(['xcrun', '--sdk', 'iphoneos', '--show-sdk-path'], text=True).strip()
    environment = dict(os.environ, SDKROOT=sdk)
    objects = []
    with (out/'build.log').open('w') as log:
        def run(command):
            subprocess.run([str(x) for x in command], cwd=ROOT, env=environment,
                           stdout=log, stderr=subprocess.STDOUT, check=True)
        for name in ('PCIndependentWindows', 'IndependentWindowsAPI'):
            obj = out/(name+'.o')
            run(['xcrun', 'clang', '-target', 'arm64-apple-ios17.0', '-isysroot', sdk,
                 '-std=c11', '-Wall', '-Wextra', '-Werror', '-O2',
                 '-I'+str(ROOT/'RuntimeDeviceProbe'), '-I'+str(engine),
                 '-I'+str(ROOT/'ThirdParty/downloads/unicorn-tci-current/unicorn-engine-sys-tci/include'),
                 '-c', ROOT/'RuntimeDeviceProbe'/(name+'.c'), '-o', obj])
            objects.append(obj)
        core = out/'RuntimeCore.o'
        run(['xcrun', 'swiftc', '-target', 'arm64-apple-ios17.0', '-sdk', sdk,
             '-O', '-whole-module-optimization', '-parse-as-library', '-module-name', 'RuntimeCore',
             '-emit-module', '-emit-module-path', out/'RuntimeCore.swiftmodule',
             '-emit-object', *sorted((ROOT/'PCGameRuntime/Core').rglob('*.swift')), '-o', core])
        run(['xcrun', 'swiftc', '-target', 'arm64-apple-ios17.0', '-sdk', sdk,
             '-O', '-parse-as-library', '-I', out, '-import-objc-header', ROOT/'RuntimeDeviceProbe/PCIndependentWindows.h',
             ROOT/'IndependentWindowsApp/IndependentWindowsSession.swift',
             ROOT/'IndependentWindowsApp/IndependentWindowsApp.swift', *objects, core, engine/'libunicorn.a',
             '-framework', 'UIKit', '-framework', 'CoreGraphics',
             '-Xlinker', '-syslibroot', '-Xlinker', sdk, '-o', app/'RuntimeDeviceProbe'])
        shutil.copy2(host/args.fixture, app/'independent-windows-game.exe')
        shutil.copy2(profile, app/'embedded.mobileprovision')
        (app/'Info.plist').write_bytes(plistlib.dumps({
            'CFBundleIdentifier': 'local.RuntimeDeviceProbe', 'CFBundleExecutable': 'RuntimeDeviceProbe',
            'CFBundleName': 'Independent Windows', 'CFBundleDisplayName': 'Independent Windows',
            'CFBundlePackageType': 'APPL', 'CFBundleVersion': '1', 'CFBundleShortVersionString': '0.1',
            'MinimumOSVersion': '17.0', 'UIDeviceFamily': [1], 'LSRequiresIPhoneOS': True,
            'UIRequiredDeviceCapabilities': ['arm64'], 'UIFileSharingEnabled': True,
            'LSSupportsOpeningDocumentsInPlace': True, 'UILaunchScreen': {},
            'UISupportedInterfaceOrientations': ['UIInterfaceOrientationLandscapeLeft', 'UIInterfaceOrientationLandscapeRight']
        }))
        # This profile permits ordinary development signing only. No VPN or
        # executable-memory entitlement is added to this prototype.
        permitted = ('application-identifier', 'com.apple.developer.team-identifier', 'keychain-access-groups', 'get-task-allow')
        signing = out/'signing.entitlements'
        signing.write_bytes(plistlib.dumps({key: entitlements[key] for key in permitted if key in entitlements}))
        run(['codesign', '--force', '--sign', identity, '--entitlements', signing, app])
        run(['codesign', '--verify', '--deep', '--strict', app])
    (out/'build.json').write_text(json.dumps({
        'status': 'SIGNED_PROTOTYPE_NOT_INSTALLED', 'bundleID': 'local.RuntimeDeviceProbe',
        'executableSHA256': digest(app/'RuntimeDeviceProbe'),
        'fixtureSHA256': digest(app/'independent-windows-game.exe'),
        'TCIArchiveSHA256': digest(engine/'libunicorn.a'), 'mainGameplayAppUpdated': False,
        'requiresDebuggerPreparation': False, 'wineUsed': False, 'fexUsed': False,
        'physicalIPhoneTested': False, 'gtaVTested': False,
        'qualifiedHostReport':str(host/args.host_report),'sourceSHA256':hashes
    }, indent=2)+'\n')
    print('Signed separate independent Windows prototype. Main gameplay app unchanged; GTA untested.')

if __name__ == '__main__': main()
