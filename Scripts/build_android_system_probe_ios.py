#!/usr/bin/env python3
"""Embed pinned UTM SE ARM64 QEMU in a separate AOSP-kernel diagnostic.

This does not install Android's framework, Winlator APK, or a game. It boots a
real Android kernel and exercises its Binder driver using an authored PID 1.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path, PurePosixPath
import plistlib
import re
import shutil
import subprocess
import zipfile

ROOT = Path(__file__).resolve().parents[1]
IPA_SHA256 = 'd547ceb6e5a4b5adc10b996a1952a16933a7f133da66a6d9113219a45d2c5fd8'
KERNEL_GIT_BLOB = '04422484758404b4419b2c036e0b61de281aa93c'


def sha(path):
    h = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''): h.update(chunk)
    return h.hexdigest()


def archive_entry(name, mode, data=b'', major=0, minor=0, ino=1):
    name = name.encode() + b'\0'
    fields = [ino, mode, 0, 0, 1, 0, len(data), 0, 0, major, minor, len(name), 0]
    header = b'070701' + b''.join(f'{v:08x}'.encode() for v in fields)
    result = header + name
    result += bytes((-len(result)) % 4)
    result += data + bytes((-len(data)) % 4)
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--ipa', type=Path, required=True)
    p.add_argument('--kernel-gz', type=Path, required=True)
    p.add_argument('--profile', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    p.add_argument('--android-disks', type=Path, help='Prepared disk manifest; disks are transferred separately')
    p.add_argument('--busybox', type=Path)
    p.add_argument('--modules', type=Path)
    p.add_argument('--timeout-seconds',type=int,default=180)
    p.add_argument('--translation-cache-mib',type=int,choices=[16,32,64,128],default=64)
    p.add_argument('--unpatched-tcti-comparisons', action='store_true', help='Diagnostic baseline only')
    p.add_argument('--art-mode', choices=['default', 'interpreter', 'aot'], default='default',
                   help='Use Android image defaults, or force the slow Java interpreter for diagnosis')
    a = p.parse_args()
    if not 30<=a.timeout_seconds<=900:raise RuntimeError('Diagnostic timeout must be bounded to30..900 seconds')
    if sha(a.ipa) != IPA_SHA256: raise RuntimeError('Pinned official UTM SE v5.0.8 IPA required')
    import gzip
    compressed = a.kernel_gz.read_bytes()
    blob = hashlib.sha1(b'blob ' + str(len(compressed)).encode() + b'\0' + compressed).hexdigest()
    if blob != KERNEL_GIT_BLOB: raise RuntimeError('Pinned AOSP ARM64 6.6 kernel required')
    kernel = gzip.decompress(compressed)
    if kernel[0x38:0x3c] != b'ARMd': raise RuntimeError('Expected ARM64 Linux boot image')
    disk_manifest = None
    if a.android_disks:
        if not a.busybox or not a.modules: raise RuntimeError('Android mode needs BusyBox and matching kernel modules')
        disk_manifest=json.loads(a.android_disks.read_text())
        for name,key in [('system.img','systemImageSHA256'),('data.img','dataImageSHA256')]:
            if sha(a.android_disks.parent/name)!=disk_manifest[key]: raise RuntimeError('Prepared disk changed: '+name)
        if sha(a.busybox)!='a6bb1e6e349cbdfa690a78cd0017413c5446bdae02ee003ceb682d4ae1a004ff':
            raise RuntimeError('Pinned Alpine ARM64 static BusyBox required')
    profile = plistlib.loads(subprocess.check_output(['security', 'cms', '-D', '-i', str(a.profile)], stderr=subprocess.DEVNULL))
    if profile['Entitlements']['application-identifier'] != '5D24ZUVL72.local.RuntimeDeviceProbe':
        raise RuntimeError('Isolated RuntimeDeviceProbe profile required')
    if profile['ExpirationDate'] <= datetime.now(timezone.utc).replace(tzinfo=None): raise RuntimeError('Profile expired')
    ids = subprocess.check_output(['security', 'find-identity', '-v', '-p', 'codesigning'], text=True)
    allowed = {hashlib.sha1(c).hexdigest().upper() for c in profile['DeveloperCertificates']}
    identity = next((s for s in re.findall(r'\b[0-9A-F]{40}\b', ids) if s in allowed), None)
    if not identity: raise RuntimeError('Matching signing identity unavailable')
    out = a.output.resolve(); out.mkdir(parents=True, exist_ok=False)
    app = out / 'AndroidSystem.app'; app.mkdir()
    source_paths = [Path(__file__).resolve(), ROOT / 'RuntimeDeviceProbe/AndroidSystemEmulator.c',
                    ROOT / 'RuntimeDeviceProbe/AndroidSystemEmulator.h', ROOT / 'Tests/AndroidSystemProbeApp.swift',
                    ROOT / 'Tests/Fixtures/AndroidKernelInit.c',
                    ROOT / 'Scripts/patch_android_tcti_comparisons.py',
                    ROOT / 'ThirdParty/patches/qemu-tcti-vector-comparisons.patch']
    if disk_manifest: source_paths.extend([ROOT/'Tests/Fixtures/AndroidSystemInit.sh',ROOT/'Tests/Fixtures/AndroidDiagnostics.rc',
                                         ROOT/'Tests/Fixtures/AndroidSystemCPU.c',ROOT/'Tests/Fixtures/AndroidSystemCPUVectors.inc',
                                         ROOT/'Tests/Fixtures/AndroidWinlatorReport.sh',
                                         ROOT/'Tests/Fixtures/AndroidBootProgress.sh'])
    sources = {str(f.relative_to(ROOT)): sha(f) for f in source_paths}
    for f in source_paths:
        target = out / 'source-snapshot' / f.relative_to(ROOT)
        target.parent.mkdir(parents=True, exist_ok=True); shutil.copyfile(f, target)
    commands = []
    with (out / 'build.log').open('w') as log:
        def run(command, capture=False):
            command = list(map(str, command)); commands.append(command)
            if capture: return subprocess.check_output(command, cwd=ROOT, text=True)
            subprocess.run(command, cwd=ROOT, stdout=log, stderr=subprocess.STDOUT, check=True)
        frameworks = app / 'Frameworks'; frameworks.mkdir()
        pending = ['qemu-aarch64-softmmu.framework']; original = {}; stripped = {}; compatibility_patches = []
        with zipfile.ZipFile(a.ipa) as z:
            # Preserve the vendor's component notices in the private diagnostic.
            (app / 'UTM-Component-Licenses.plist').write_bytes(z.read('Payload/UTM SE.app/Settings.bundle/License.plist'))
            prefix = 'Payload/UTM SE.app/Frameworks/'
            while pending:
                name = pending.pop()
                if name in original: continue
                if not re.fullmatch(r'[A-Za-z0-9_.-]+\.framework', name): raise RuntimeError('Unsafe framework name')
                for member in z.infolist():
                    if not member.filename.startswith(prefix + name + '/'): continue
                    relative = PurePosixPath(member.filename[len(prefix):])
                    if '..' in relative.parts or relative.is_absolute(): raise RuntimeError('Unsafe archive member')
                    if '_CodeSignature' in relative.parts: continue
                    target = frameworks.joinpath(*relative.parts)
                    if member.is_dir(): target.mkdir(parents=True, exist_ok=True)
                    else:
                        target.parent.mkdir(parents=True, exist_ok=True)
                        with z.open(member) as src, target.open('wb') as dst: shutil.copyfileobj(src, dst)
                binary = frameworks / name / name.removesuffix('.framework')
                if run(['lipo', '-archs', binary], True).strip() != 'arm64': raise RuntimeError('ARM64 framework required')
                original[name] = sha(binary)
                if name == 'qemu-aarch64-softmmu.framework' and not a.unpatched_tcti_comparisons:
                    from patch_android_tcti_comparisons import patch
                    compatibility_patches.append(patch(binary))
                for line in run(['otool', '-L', binary], True).splitlines()[1:]:
                    dependency = line.strip().split(' ', 1)[0]
                    if dependency.startswith('@rpath/'):
                        child = dependency.split('/')[1]
                        if child != name and child not in original: pending.append(child)
                # Preserve exported lifecycle APIs; discard >100 MB of local
                # debug symbols from the diagnostic, not from the vendor IPA.
                run(['xcrun', 'strip', '-x', binary])
                stripped[name] = sha(binary)
        compiler = ROOT / 'ThirdParty/downloads/llvm-mingw-20260421-ucrt-macos-universal/bin/clang-22'
        linker = compiler.parent / 'lld'
        obj = out / 'guest-init.o'; init = out / 'guest-init.elf'
        run([compiler, '--target=aarch64-linux-gnu', '-O2', '-std=c11', '-Wall', '-Wextra', '-Werror',
             '-fno-stack-protector', '-fno-builtin', '-ffreestanding', '-c',
             ROOT / 'Tests/Fixtures/AndroidKernelInit.c', '-o', obj])
        run([linker, '-flavor', 'gnu', '-m', 'aarch64elf', '-static', '-e', '_start', obj, '-o', init])
        cpu_fixture = None
        if disk_manifest:
            cpu_fixture=out/'guest-cpu.elf'
            run([compiler,'--target=aarch64-linux-gnu','-O2','-std=c11','-Wall','-Wextra','-Werror',
                 '-fno-stack-protector','-fno-builtin','-ffreestanding','-c',ROOT/'Tests/Fixtures/AndroidSystemCPU.c','-o',out/'guest-cpu.o'])
            run([linker,'-flavor','gnu','-m','aarch64elf','-static','-e','_start',out/'guest-cpu.o','-o',cpu_fixture])
        cpio = b''
        for i, name in enumerate(['dev', 'dev/binderfs', 'proc', 'sys']):
            cpio += archive_entry(name, 0o40755, ino=i+1)
        cpio += archive_entry('dev/console', 0o20600, major=5, minor=1, ino=5)
        cpio += archive_entry('dev/null', 0o20666, major=1, minor=3, ino=6)
        cpio += archive_entry('init', 0o100755, init.read_bytes(), ino=7)
        cpio += archive_entry('TRAILER!!!', 0, ino=8)
        if disk_manifest:
            cpio=b''
            for i,name in enumerate(['bin','dev','proc','sys','modules','android']):
                cpio+=archive_entry(name,0o40755,ino=i+1)
            cpio+=archive_entry('dev/console',0o20600,major=5,minor=1,ino=7)
            cpio+=archive_entry('dev/null',0o20666,major=1,minor=3,ino=8)
            cpio+=archive_entry('init',0o100755,(ROOT/'Tests/Fixtures/AndroidSystemInit.sh').read_bytes(),ino=9)
            cpio+=archive_entry('bin/busybox',0o100755,a.busybox.read_bytes(),ino=10)
            diagnostics=(ROOT/'Tests/Fixtures/AndroidDiagnostics.rc').read_bytes()
            if a.art_mode == 'default':
                for line in [b'    setprop dalvik.vm.usejit false\n', b'    setprop dalvik.vm.usejitprofiles false\n',
                             b'    setprop dalvik.vm.extra-opts -Xint\n']:
                    if diagnostics.count(line)!=1: raise RuntimeError('ART diagnostic property definition changed')
                    diagnostics=diagnostics.replace(line,b'')
            elif a.art_mode == 'aot':
                # Retain compiled boot images; disable only guest Java JIT.
                diagnostics=diagnostics.replace(b'    setprop dalvik.vm.extra-opts -Xint\n',b'')
            cpio+=archive_entry('hallow-diagnostics.rc',0o100644,diagnostics,ino=16)
            cpio+=archive_entry('hallow-cpu-check',0o100755,cpu_fixture.read_bytes(),ino=17)
            cpio+=archive_entry('hallow-boot-report.sh',0o100755,(ROOT/'Tests/Fixtures/AndroidWinlatorReport.sh').read_bytes(),ino=18)
            cpio+=archive_entry('hallow-boot-progress.sh',0o100755,(ROOT/'Tests/Fixtures/AndroidBootProgress.sh').read_bytes(),ino=19)
            expected={'virtio_pci_modern_dev.ko':'066ef149d89e36968c7e0c3eeac886a0a0f42ab8',
                      'virtio_pci_legacy_dev.ko':'c3d7fa16eb5d573c46b492f34a7ede9fa272b1b3',
                      'virtio_pci.ko':'d39488d17f403cb1519a8ed3328f2fd679a804c7',
                      'virtio_blk.ko':'a0038300066f8c36e7f6e71968de1e934bedaa72'}
            for i,(name,digest) in enumerate(expected.items()):
                data=(a.modules/name).read_bytes()
                if hashlib.sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest()!=digest:
                    raise RuntimeError('Matching AOSP module required: '+name)
                cpio+=archive_entry('modules/'+name,0o100644,data,ino=11+i)
            cpio+=archive_entry('TRAILER!!!',0,ino=15)
        (app/'probe-mode.json').write_text(json.dumps({'mode':'android' if disk_manifest else 'kernel',
            'timeoutSeconds':a.timeout_seconds,'translationCacheMiB':a.translation_cache_mib,
            'ARTMode':a.art_mode,'diskManifest':disk_manifest},indent=2)+'\n')
        (app / 'initramfs.cpio').write_bytes(cpio)
        (app / 'kernel.Image').write_bytes(kernel)
        sdk = run(['xcrun', '--sdk', 'iphoneos', '--show-sdk-path'], True).strip()
        native = out / 'android-system.o'; header = out / 'bridge.h'
        header.write_text('#include "' + str(ROOT / 'RuntimeDeviceProbe/AndroidSystemEmulator.h') + '"\n')
        run(['xcrun', '--sdk', 'iphoneos', 'clang', '-target', 'arm64-apple-ios18.0', '-isysroot', sdk,
             '-std=c11', '-O2', '-Wall', '-Wextra', '-Werror', '-c',
             ROOT / 'RuntimeDeviceProbe/AndroidSystemEmulator.c', '-o', native])
        run(['xcrun', '--sdk', 'iphoneos', 'swiftc', '-target', 'arm64-apple-ios18.0', '-sdk', sdk,
             '-O', '-parse-as-library', '-module-cache-path', out / 'module-cache',
             '-import-objc-header', header, ROOT / 'Tests/AndroidSystemProbeApp.swift', native,
             '-Xlinker', '-rpath', '-Xlinker', '@executable_path/Frameworks', '-o', app / 'AndroidSystem'])
        build = datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')
        (app / 'Info.plist').write_bytes(plistlib.dumps({
            'CFBundleIdentifier': 'local.RuntimeDeviceProbe', 'CFBundleExecutable': 'AndroidSystem',
            'CFBundleName': 'Android System Experiment', 'CFBundleDisplayName': 'Android System Experiment',
            'CFBundleVersion': build, 'CFBundleShortVersionString': '1.0', 'CFBundlePackageType': 'APPL',
            'MinimumOSVersion': '18.0', 'LSRequiresIPhoneOS': True, 'UIDeviceFamily': [1],
            'UIRequiredDeviceCapabilities': ['arm64'], 'UIFileSharingEnabled': True, 'UILaunchScreen': {},
            'UISupportedInterfaceOrientations': ['UIInterfaceOrientationLandscapeLeft', 'UIInterfaceOrientationLandscapeRight']}))
        shutil.copyfile(a.profile, app / 'embedded.mobileprovision')
        ent = out / 'entitlements.plist'
        keys = ['application-identifier', 'com.apple.developer.team-identifier', 'get-task-allow', 'keychain-access-groups']
        ent.write_bytes(plistlib.dumps({k:v for k,v in profile['Entitlements'].items() if k in keys}))
        for name in sorted(original): run(['codesign', '--force', '--sign', identity, frameworks / name])
        run(['codesign', '--force', '--sign', identity, '--entitlements', ent, app])
        run(['codesign', '--verify', '--deep', '--strict', app])
    for name, digest in sources.items():
        if sha(ROOT / name) != digest: raise RuntimeError('Source changed during build: ' + name)
    manifest = {'buildID': build, 'app': str(app), 'bundleIdentifier': 'local.RuntimeDeviceProbe',
        'sourceSHA256': sources, 'commands': commands, 'vendorIPA_SHA256': IPA_SHA256,
        'vendorRelease': 'https://github.com/utmapp/UTM/releases/tag/v5.0.8', 'kernelGitBlob': blob,
        'originalFrameworkSHA256': original, 'strippedFrameworkSHA256': stripped,
        'emulatorCompatibilityPatches': compatibility_patches, 'ARTMode': a.art_mode,
        'signedFrameworkSHA256': {n:sha(frameworks/n/n.removesuffix('.framework')) for n in original},
        'kernelSHA256': sha(app/'kernel.Image'), 'initramfsSHA256': sha(app/'initramfs.cpio'),
        'cpuFixtureSHA256':sha(cpu_fixture) if cpu_fixture else None,
        'modeSHA256':sha(app/'probe-mode.json'), 'mode':'android' if disk_manifest else 'kernel',
        'diskManifest':disk_manifest,
        'executableSHA256': sha(app/'AndroidSystem'), 'HALLOWModified': False,
        'androidFrameworkBooted': False, 'winlatorAppExecuted': False, 'gameplayQualified': False,
        'fpsQualified': False, 'nativeJITSetupRequested': False, 'physicalIPhoneTested': False}
    (out/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
    print(json.dumps({'buildID':build,'app':str(app),'frameworkCount':len(original)}))


if __name__ == '__main__': main()
