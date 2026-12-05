#!/usr/bin/env python3
"""Add an accepted original Winlator OAT to a new owned Android image.

Requires a complete compiler receipt and an independent ART loader receipt.
Never edits the input disk, APK, native libraries, phone or user data.
"""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import struct
import subprocess
import sys

from build_android_system_probe_ios import ROOT, sha
from prepare_android_app_aot import SYSTEM_SHA, KERNEL_SHA, APPS, oat_value

APK_SHA = 'ea5c81bf0e5b90a6b9ccb8007121ab6738c8646a5a60b341ce0ac2b33f1d100a'
APK_PATH = '/system/app/HallowWinlator/HallowWinlator.apk'


def quote(value):
    value = str(value)
    if any(c in value for c in '\r\n\x00'):
        raise ValueError('Invalid debugfs pathname')
    return '"' + value.replace('\\', '\\\\').replace('"', '\\"') + '"'


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--base', type=Path, required=True)
    p.add_argument('--compiled', type=Path, required=True)
    p.add_argument('--verified', type=Path, required=True)
    p.add_argument('--additional-compiled', type=Path, action='append', default=[],
                   help='Completed original SystemUI/launcher compilation; runtime acceptance remains pending')
    p.add_argument('--debugfs', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    a = p.parse_args()
    base, compiled, verified, out = (v.resolve() for v in
                                    (a.base, a.compiled, a.verified, a.output))
    if out.exists():
        raise ValueError('Fresh output required')
    compiler = json.loads((compiled/'result.json').read_text())
    if (not compiler['passed'] or compiler['installed'] or compiler['compilerControlOnly'] or
            set(compiler['apps']) != {'HallowWinlator'} or
            compiler['systemSHA256'] != SYSTEM_SHA or compiler['kernelSHA256'] != KERNEL_SHA or
            compiler['apps']['HallowWinlator']['path'] != APK_PATH or
            compiler['apps']['HallowWinlator']['sha256'] != APK_SHA):
        raise ValueError('Completed original Winlator compilation required')
    loader = json.loads((verified/'result.json').read_text())
    accepted = json.loads((verified/'inputs.json').read_text())
    parent = json.loads((base/'manifest.json').read_text())
    if (not loader['passed'] or loader['installed'] or not loader['loadedCacheUnchanged'] or
            accepted['compilerResultSHA256'] != sha(compiled/'result.json')):
        raise ValueError('Matching successful original ART loader receipt required')
    for name, digest in {**compiler['sourceSHA256'], **accepted['sourceSHA256']}.items():
        if sha(ROOT/name) != digest:
            raise ValueError('Qualified source changed: '+name)
    system = base/'system.img'
    if (sha(system) != SYSTEM_SHA or parent['systemImageSHA256'] != SYSTEM_SHA or
            parent['privilegedApp'] or parent['filesystemCheckReturnCode'] != 0 or
            parent['ordinarySystemAPK'] != APK_PATH):
        raise ValueError('Unchanged qualified original system image required')
    artifacts = {}
    for suffix, key in [('odex', 'sha256'), ('vdex', 'vdexSHA256')]:
        path = compiled/'compiler-output'/('HallowWinlator.'+suffix)
        digest = sha(path)
        if (digest != compiler['artifacts']['HallowWinlator'][key] or
                digest != accepted['oatSHA256' if suffix == 'odex' else 'vdexSHA256']):
            raise ValueError('Accepted compiled output changed')
        artifacts[suffix] = path
    oat = artifacts['odex'].read_bytes()
    if (oat[:6] != b'\x7fELF\x02\x01' or struct.unpack_from('<H', oat, 18)[0] != 183 or
            oat_value(oat, 'compiler-filter') != 'speed' or oat_value(oat, 'classpath') != 'PCL[]'):
        raise ValueError('Accepted ARM64 speed OAT required')
    sys.path.insert(0, str(base.parent/'python-libs'))
    from dissect.extfs import ExtFS
    extra_files = {}
    extra_receipts = {}
    with system.open('rb') as stream:
        fs = ExtFS(stream)
        for prepared in a.additional_compiled:
            prepared = prepared.resolve()
            receipt = json.loads((prepared/'result.json').read_text())
            if (not receipt['passed'] or receipt['installed'] or receipt['compilerControlOnly'] or
                    receipt['systemSHA256'] != SYSTEM_SHA or receipt['kernelSHA256'] != KERNEL_SHA):
                raise ValueError('Complete original system app compilation required')
            for source, digest in receipt['sourceSHA256'].items():
                if sha(ROOT/source) != digest:
                    raise ValueError('Compiler source changed: '+source)
            for name, app in receipt['apps'].items():
                if name not in {'SystemUI', 'Launcher3QuickStep'} or name in extra_receipts:
                    raise ValueError('Expected one original UI package per compilation')
                if app['path'] != APPS[name]:
                    raise ValueError('Original system app path required')
                physical = '/system'+app['path']
                with fs.get(physical).open() as original:
                    if hashlib.file_digest(original, 'sha256').hexdigest() != app['sha256']:
                        raise ValueError('Compiled system app differs from original')
                directory = str(Path(physical).parent/'oat/arm64')
                for suffix, key in [('odex', 'sha256'), ('vdex', 'vdexSHA256')]:
                    path = prepared/'compiler-output'/(name+'.'+suffix)
                    if sha(path) != receipt['artifacts'][name][key]:
                        raise ValueError('Compiled system app output changed')
                    target = directory+'/'+name+'.'+suffix
                    # Both original files must exist; only their clone's entries change.
                    fs.get(target)
                    extra_files[target] = path
                output = extra_files[directory+'/'+name+'.odex'].read_bytes()
                original = fs.get(directory+'/'+name+'.odex').open().read()
                if (output[:6] != b'\x7fELF\x02\x01' or struct.unpack_from('<H', output, 18)[0] != 183 or
                        oat_value(output, 'compiler-filter') != 'speed' or
                        oat_value(output, 'bootclasspath') != oat_value(original, 'bootclasspath') or
                        oat_value(output, 'classpath') != oat_value(original, 'classpath')):
                    raise ValueError('Original system app compilation context required')
                extra_receipts[name] = {'compilerResultSHA256': sha(prepared/'result.json'),
                                        'APKPath': physical, 'APK_SHA256': app['sha256'],
                                        'acceptedByOriginalART': False,
                                        'runtimeVerificationPending': True}
    if shutil.disk_usage(ROOT).free < 1024**3:
        raise ValueError('At least 1 GiB free preparation storage required')
    # The sibling original image is a rollback, never an in-place update.
    out.mkdir(parents=True)
    image = out/'system.img'
    subprocess.run(['cp', '-c', str(system), str(image)], check=True)
    directory = '/system/app/HallowWinlator/oat'
    commands = ['mkdir '+quote(directory), 'mkdir '+quote(directory+'/arm64')]
    added = {}
    for suffix, path in artifacts.items():
        target = directory+'/arm64/HallowWinlator.'+suffix
        commands += ['write '+quote(path)+' '+quote(target),
                     'set_inode_field '+quote(target)+' mode 0100644',
                     'set_inode_field '+quote(target)+' uid 0',
                     'set_inode_field '+quote(target)+' gid 0']
        added[target] = {'sha256': sha(path), 'bytes': path.stat().st_size}
    for target in [directory, directory+'/arm64']:
        commands += ['set_inode_field '+quote(target)+' mode 040755',
                     'set_inode_field '+quote(target)+' uid 0',
                     'set_inode_field '+quote(target)+' gid 0']
    for target, path in extra_files.items():
        commands += ['rm '+quote(target), 'write '+quote(path)+' '+quote(target),
                     'set_inode_field '+quote(target)+' mode 0100644',
                     'set_inode_field '+quote(target)+' uid 0',
                     'set_inode_field '+quote(target)+' gid 0']
        added[target] = {'sha256': sha(path), 'bytes': path.stat().st_size}
    batch = out/'install.commands'
    batch.write_text('\n'.join(commands)+'\n')
    result = subprocess.run([str(a.debugfs.resolve()), '-w', '-f', str(batch), str(image)],
                            check=True, capture_output=True, text=True)
    (out/'debugfs.log').write_text(result.stdout+result.stderr)
    # Independently reread the ext4 bytes, rather than trusting debugfs exit 0.
    preserved = [{'path': APK_PATH, 'sha256': APK_SHA},
                 {'path': '/hallow/Winlator.apk', 'sha256': APK_SHA}] + parent['nativeLibraries']
    preserved += [{'path': v['APKPath'], 'sha256': v['APK_SHA256']} for v in extra_receipts.values()]
    with image.open('rb') as stream:
        fs = ExtFS(stream)
        for item in preserved + [dict(path=n, **v) for n, v in added.items()]:
            node = fs.get(item['path'])
            with node.open() as source:
                if hashlib.file_digest(source, 'sha256').hexdigest() != item['sha256']:
                    raise ValueError('Prepared image bytes differ: '+item['path'])
            if 'bytes' in item and node.size != item['bytes']:
                raise ValueError('Prepared image size differs: '+item['path'])
    check = subprocess.run([str(a.debugfs.resolve().parent/'e2fsck'), '-f', '-n', str(image)],
                           capture_output=True, text=True)
    (out/'filesystem-check.log').write_text(check.stdout+check.stderr)
    if check.returncode != 0:
        raise ValueError('Prepared ext4 filesystem failed its independent check')
    if sha(system) != SYSTEM_SHA:
        raise ValueError('Original system image changed')
    manifest = dict(parent)
    manifest.update(baseSystemImageSHA256=SYSTEM_SHA, systemImageSHA256=sha(image),
                    systemBytes=image.stat().st_size,
                    systemImageFilename='system-app-aot-v2.img' if extra_receipts else 'system-winlator-aot-v1.img',
                    parentManifestSHA256=sha(base/'manifest.json'),
                    filesystemCheckReturnCode=check.returncode,
                    appAot={'compilerResultSHA256': sha(compiled/'result.json'),
                            'loaderResultSHA256': sha(verified/'result.json'),
                            'compilerFilter': 'speed', 'instructionSet': 'arm64',
                            'classLoaderContext': 'PCL[]', 'files': added,
                            'acceptedByOriginalART': True, 'additionalApps': extra_receipts},
                    sourceSHA256={str(Path(__file__).resolve().relative_to(ROOT)): sha(Path(__file__))},
                    androidFrameworkBooted=False, winlatorProcessObserved=False, gameplayQualified=False)
    (out/'manifest.json').write_text(json.dumps(manifest, indent=2)+'\n')
    snapshot = out/'source-snapshot'/Path(__file__).resolve().relative_to(ROOT)
    snapshot.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(Path(__file__), snapshot)
    print(json.dumps({'systemImage': str(image), 'filesystemCheckPassed': True,
                      'originalAPKAndLibrariesUnchanged': True, 'appAotPrepared': True,
                      'installed': False, 'gameplayQualified': False}))


if __name__ == '__main__':
    main()
