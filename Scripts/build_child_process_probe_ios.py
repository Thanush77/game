#!/usr/bin/env python3
"""Build/sign a separate original-Wine child-process probe; never install it."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import plistlib
import re
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT/'Reports/local/blink-wine-process-20261005/ios'

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--host', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    host, out = args.host.resolve(), args.output.resolve()
    if out.exists(): raise RuntimeError('Use a fresh output folder')
    report = json.loads((host/'qualification.json').read_text())
    if not report.get('passed') or not report.get('nativeSandboxChildLoaderTested') or report.get('jitEnabled') is not False:
        raise RuntimeError('Original parent/child and native loader host qualification required')
    for name, digest in report['sourceSha256'].items():
        if sha(ROOT/name) != digest: raise RuntimeError('Host-qualified source changed: '+name)
    previous = json.loads((BASE/'manifest.json').read_text())
    build = ROOT/'ThirdParty/build/blink-interpreter-ios'
    archive, config = build/'libblink-nojit.a', build/'config.h'
    if sha(archive) != previous['armCoreSha256'] or sha(config) != previous['armConfigSha256'] or '\n#define DISABLE_JIT\n' not in config.read_text():
        raise RuntimeError('Expected pinned compile-time no-JIT ARM core')
    profile = BASE/'RuntimeDeviceProbe.app/embedded.mobileprovision'
    signing = plistlib.loads(subprocess.check_output(['security', 'cms', '-D', '-i', str(profile)], stderr=subprocess.DEVNULL))
    if signing['ExpirationDate'].replace(tzinfo=timezone.utc) <= datetime.now(timezone.utc):
        raise RuntimeError('Separate probe profile expired')
    if signing['Entitlements'].get('application-identifier') != '5D24ZUVL72.local.RuntimeDeviceProbe':
        raise RuntimeError('Separate diagnostic profile required')
    certificates = {hashlib.sha1(data).hexdigest().upper() for data in signing['DeveloperCertificates']}
    identities = subprocess.check_output(['security', 'find-identity', '-v', '-p', 'codesigning'], text=True)
    identity = next((item for item in re.findall(r'\b[0-9A-F]{40}\b', identities) if item in certificates), None)
    if not identity: raise RuntimeError('Matching diagnostic signing identity unavailable')
    out.mkdir(parents=True)
    app = out/'RuntimeDeviceProbe.app'; app.mkdir()
    sdk = subprocess.check_output(['xcrun', '--sdk', 'iphoneos', '--show-sdk-path'], text=True).strip()
    core = ROOT/'ThirdParty/downloads/blink-interpreter'
    sources = [ROOT/'RuntimeDeviceProbe'/name for name in (
        'JitFreeModuleBridge.c', 'JitFreeMetalBridge.c', 'JitFreeGuestMemory.c',
        'JitFreeProcessEnvironment.c', 'JitFreeFileSystem.c', 'JitFreePEImage.c',
        'JitFreeWineBridge.c', 'JitFreeWineClockProvider.c', 'ExecutionProbe.c')]
    sources += [ROOT/'Tests'/name for name in ('BlinkUnicornAdapter.c', 'JitFreeNativeClock.c', 'JitFreeChildProcessTests.c')]
    swift = ROOT/'Tests/ChildProcessProbeApp.swift'
    header = out/'child-process-bridge.h'
    header.write_text('#include "ExecutionProbe.h"\nint pc_child_process_probe(int,char **);\n')
    environment = dict(os.environ, CLANG_MODULE_CACHE_PATH=str(out/'module-cache'))
    objects = []
    with (out/'build.log').open('w') as log:
        def run(command):
            subprocess.run(list(map(str, command)), cwd=ROOT, env=environment, stdout=log, stderr=subprocess.STDOUT, check=True)
        for source in sources:
            flags = []
            if source.name == 'BlinkUnicornAdapter.c': flags += ['-iquote', str(build), '-iquote', str(core)]
            if source.name == 'JitFreeModuleBridge.c': flags += ['-DPC_JF_API_BACKING=1']
            if source.name == 'JitFreeChildProcessTests.c': flags += ['-Dmain=pc_child_process_probe', '-DPC_JF_PHYSICAL_IPHONE=1']
            obj = out/(source.stem+'.o')
            run(['xcrun', 'clang', '-target', 'arm64-apple-ios18.0', '-isysroot', sdk, '-std=c11', '-O3',
                 '-Wall', '-Wextra', '-Werror', '-DPC_JIT_FREE_BRIDGE=1',
                 '-I'+str(ROOT/'RuntimeDeviceProbe'), '-I'+str(ROOT/'Tests'),
                 '-I'+str(ROOT/'ThirdParty/downloads/unicorn-tci-current/unicorn-engine-sys-tci/include'),
                 *flags, '-c', source, '-o', obj])
            objects.append(obj)
        run(['xcrun', 'swiftc', '-target', 'arm64-apple-ios18.0', '-sdk', sdk, '-O', '-parse-as-library',
             '-D', 'PC_JIT_FREE_BRIDGE', '-Xcc', '-DPC_JIT_FREE_BRIDGE=1',
             '-Xcc', '-I'+str(ROOT/'RuntimeDeviceProbe'), '-import-objc-header', header,
             swift, *objects, archive, '-framework', 'CoreGraphics', '-o', app/'RuntimeDeviceProbe'])
        shutil.copytree(host/'root', app/'child-root')
        hashes = {str(path.relative_to(app/'child-root')): sha(path) for path in (app/'child-root').rglob('*') if path.is_file()}
        (app/'child-root/child-expected.json').write_text(json.dumps(hashes, indent=2)+'\n')
        nls = app/'nls'; nls.mkdir()
        for name, digest in previous['nlsSha256'].items():
            source = ROOT/'ThirdParty/downloads/madeira/app/Madeira/nls'/name
            if sha(source) != digest: raise RuntimeError('Reviewed language data changed: '+name)
            shutil.copy2(source, nls/name)
        shutil.copy2(profile, app/'embedded.mobileprovision')
        (app/'Info.plist').write_bytes(plistlib.dumps({
            'CFBundleIdentifier': 'local.RuntimeDeviceProbe', 'CFBundleExecutable': 'RuntimeDeviceProbe',
            'CFBundleName': 'Windows Child Test', 'CFBundleDisplayName': 'Windows Child Test',
            'CFBundlePackageType': 'APPL', 'CFBundleVersion': '1', 'CFBundleShortVersionString': '0.1',
            'MinimumOSVersion': '18.0', 'UIDeviceFamily': [1], 'LSRequiresIPhoneOS': True,
            'UIRequiredDeviceCapabilities': ['arm64'], 'UIFileSharingEnabled': True,
            'LSSupportsOpeningDocumentsInPlace': True, 'UILaunchScreen': {},
            'UISupportedInterfaceOrientations': ['UIInterfaceOrientationLandscapeLeft', 'UIInterfaceOrientationLandscapeRight']}))
        entitlements = out/'Entitlements.plist'; entitlements.write_bytes(plistlib.dumps(signing['Entitlements']))
        run(['codesign', '--force', '--sign', identity, '--entitlements', entitlements, app])
        run(['codesign', '--verify', '--strict', app])
    tracked = sources+[swift, Path(__file__), ROOT/'Tests/JitFreeProcessTestSupport.h']
    tracked += sorted((ROOT/'RuntimeDeviceProbe').glob('JitFree*.h'))
    tracked += sorted((ROOT/'RuntimeDeviceProbe').glob('JitFree*.inc'))
    manifest = dict(schemaVersion=1, status='SIGNED_CHILD_PROCESS_PROBE_NOT_INSTALLED',
        recordedAt=datetime.now(timezone.utc).isoformat(), cpuJitEnabled=False,
        gtaVTested=False, standaloneGta60SecondsQualified=False, offlineDisconnectedTested=False,
        hostReportSHA256=sha(host/'qualification.json'), executableSHA256=sha(app/'RuntimeDeviceProbe'),
        armCoreSHA256=sha(archive), inputSHA256=hashes, nlsSHA256=previous['nlsSha256'],
        sourceSHA256={str(path.relative_to(ROOT)): sha(path) for path in tracked})
    (out/'manifest.json').write_text(json.dumps(manifest, indent=2)+'\n')
    print(json.dumps(dict(status=manifest['status'], app=str(app), executableSHA256=manifest['executableSHA256'])))

if __name__ == '__main__': main()
