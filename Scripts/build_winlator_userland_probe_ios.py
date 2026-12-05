#!/usr/bin/env python3
"""Build/sign the host-qualified no-native-JIT Winlator CPU diagnostic only."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import plistlib
import re
import shutil
import subprocess

from probe_winlator_userland import ROOT, CORE_SOURCE, sha


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--host', type=Path, required=True)
    parser.add_argument('--core', type=Path, required=True)
    parser.add_argument('--profile', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    host, core, out = [p.resolve() for p in (args.host, args.core, args.output)]
    qualified = json.loads((host / 'result.json').read_text())
    if not qualified['passed'] or not qualified['sourcesStable']:
        raise RuntimeError('Passing host qualification required')
    hashes = dict(qualified['sourceSHA256'])
    for path in [Path(__file__).resolve(), ROOT / 'Tests/AndroidLinuxProbeApp.swift']:
        hashes[str(path.relative_to(ROOT))] = sha(path)
    for name, expected in hashes.items():
        if sha(ROOT / name) != expected:
            raise RuntimeError('Qualified source changed: ' + name)
    for name, expected in qualified['rootFiles'].items():
        if sha(host / 'root' / name) != expected:
            raise RuntimeError('Qualified root changed: ' + name)
    if '#define CONFIG_TCG_INTERPRETER 1' not in (core / 'config-host.h').read_text():
        raise RuntimeError('TCI interpreter core required')
    config = (core / 'CMakeCache.txt').read_text()
    if 'UNICORN_ARCH:STRING=aarch64' not in config or 'CMAKE_SYSTEM_NAME:UNINITIALIZED=iOS' not in config:
        raise RuntimeError('Isolated iOS AArch64 guest core required')
    profile = plistlib.loads(subprocess.check_output(['security', 'cms', '-D', '-i', str(args.profile)], stderr=subprocess.DEVNULL))
    if profile['Entitlements']['application-identifier'] != '5D24ZUVL72.local.RuntimeDeviceProbe':
        raise RuntimeError('Separate diagnostic profile required')
    if profile['ExpirationDate'] <= datetime.now(timezone.utc).replace(tzinfo=None):
        raise RuntimeError('Profile expired')
    identities = subprocess.check_output(['security', 'find-identity', '-v', '-p', 'codesigning'], text=True)
    import hashlib
    certificates = {hashlib.sha1(c).hexdigest().upper() for c in profile['DeveloperCertificates']}
    identity = next((v for v in re.findall(r'\b[0-9A-F]{40}\b', identities) if v in certificates), None)
    if not identity:
        raise RuntimeError('Matching signing identity unavailable')
    out.mkdir(parents=True, exist_ok=False)
    app = out / 'WinlatorCPU.app'; app.mkdir()
    shutil.copytree(host / 'root', app / 'LinuxRoot', symlinks=True)
    modes = {name: (host / 'root' / name).stat().st_mode & 0o777 for name in qualified['rootFiles']}
    (app / 'guest-modes.json').write_text(json.dumps(modes, sort_keys=True) + '\n')
    (app / 'process-cases.json').write_text(json.dumps(qualified['processCases'], sort_keys=True) + '\n')
    for name in hashes:
        destination = out / 'source-snapshot' / name
        destination.parent.mkdir(parents=True, exist_ok=True); shutil.copyfile(ROOT / name, destination)
    header = out / 'bridge.h'
    header.write_text('#include "' + str(ROOT / 'RuntimeDeviceProbe/AndroidLinuxProcess.h') + '"\n')
    sdk = subprocess.check_output(['xcrun', '--sdk', 'iphoneos', '--show-sdk-path'], text=True).strip()
    commands = []
    with (out / 'build.log').open('w') as log:
        def run(command):
            command = list(map(str, command)); commands.append(command)
            subprocess.run(command, cwd=ROOT, stdout=log, stderr=subprocess.STDOUT, check=True)
        obj = out / 'linux-process.o'
        run(['xcrun', '--sdk', 'iphoneos', 'clang', '-target', 'arm64-apple-ios18.0', '-isysroot', sdk,
             '-std=c11', '-O2', '-Wall', '-Wextra', '-Werror',
             '-I' + str(CORE_SOURCE / 'include'), '-c',
             ROOT / 'RuntimeDeviceProbe/AndroidLinuxProcess.c', '-o', obj])
        run(['xcrun', '--sdk', 'iphoneos', 'swiftc', '-target', 'arm64-apple-ios18.0', '-sdk', sdk,
             '-O', '-parse-as-library', '-module-cache-path', out / 'module-cache',
             '-import-objc-header', header, ROOT / 'Tests/AndroidLinuxProbeApp.swift',
             obj, core / 'libunicorn.a', '-framework', 'CoreGraphics', '-o', app / 'WinlatorCPU'])
        build = datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')
        (app / 'Info.plist').write_bytes(plistlib.dumps({
            'CFBundleIdentifier': 'local.RuntimeDeviceProbe', 'CFBundleExecutable': 'WinlatorCPU',
            'CFBundleName': 'Winlator CPU Experiment', 'CFBundleDisplayName': 'Winlator CPU Experiment',
            'CFBundleVersion': build, 'CFBundleShortVersionString': '1.0',
            'CFBundlePackageType': 'APPL', 'MinimumOSVersion': '18.0',
            'LSRequiresIPhoneOS': True, 'UIDeviceFamily': [1],
            'UIRequiredDeviceCapabilities': ['arm64'], 'UIFileSharingEnabled': True,
            'UILaunchScreen': {}, 'UISupportedInterfaceOrientations': [
                'UIInterfaceOrientationLandscapeLeft', 'UIInterfaceOrientationLandscapeRight']}))
        shutil.copyfile(args.profile, app / 'embedded.mobileprovision')
        allowed = ['application-identifier', 'com.apple.developer.team-identifier',
                   'get-task-allow', 'keychain-access-groups']
        ent = out / 'entitlements.plist'
        ent.write_bytes(plistlib.dumps({k: v for k, v in profile['Entitlements'].items() if k in allowed}))
        run(['codesign', '--force', '--sign', identity, '--entitlements', ent, app])
        run(['codesign', '--verify', '--strict', app])
    for name, expected in hashes.items():
        if sha(ROOT / name) != expected:
            raise RuntimeError('Source changed during compilation: ' + name)
    for name, expected in qualified['rootFiles'].items():
        if sha(app / 'LinuxRoot' / name) != expected:
            raise RuntimeError('Bundled root changed: ' + name)
    manifest = {'buildID': build, 'bundleIdentifier': 'local.RuntimeDeviceProbe', 'app': str(app),
                'sources': hashes, 'rootFiles': qualified['rootFiles'],
                'coreSHA256': sha(core / 'libunicorn.a'), 'coreConfigSHA256': sha(core / 'config-host.h'),
                'hostResultSHA256': sha(host / 'result.json'),
                'executableSHA256': sha(app / 'WinlatorCPU'), 'commands': commands,
                'guestModesSHA256': sha(app / 'guest-modes.json'),
                'processCasesSHA256': sha(app / 'process-cases.json'),
                'HALLOWModified': False, 'nativeJITSetupRequested': False, 'signed': True,
                'physicalIPhoneTested': False, 'androidBooted': False, 'wineExecuted': False,
                'guestGPUAccelerationTested': False, 'gameplayQualified': False, 'fpsQualified': False}
    (out / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
    print(json.dumps({'buildID': build, 'app': str(app), 'HALLOWModified': False}))


if __name__ == '__main__':
    main()
