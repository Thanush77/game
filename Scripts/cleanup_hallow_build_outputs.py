#!/usr/bin/env python3
"""Retire superseded local build outputs; preserve product/source/runtime inputs.

Dry-run by default. The deletion plan is restricted to named report families,
versioned app bundles, stopped Android host replay disks and Swift build caches.
Original sources, evidence beside bundles, Telegram data and games are excluded.
"""
import argparse
from collections import defaultdict
import hashlib
import io
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tarfile
import time

ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT/'Reports/local'
FAMILIES = [
    'hallow-webkit-integration-20261016', 'webkit-packed-float-20261015',
    'webkit-translator-20261011', 'webkit-translator-20261012',
    'webkit-translator-20261013', 'webkit-translator-20261014',
    'webkit-memory-20261014', 'gta-hybrid-20261005',
    'standalone-start-screen-20261007', 'standalone-start-screen-20261008',
    'jit-free-metal-20261004', 'performance-20261010',
    'telegram-play-20261010', 'menu-startup-20261003',
    'android-system-20261019',
]
PROTECTED = [
    REPORTS/'hallow-webkit-integration-20261016/candidate-v45',
    REPORTS/'hallow-webkit-integration-20261016/candidate-v46',
    *[REPORTS/f'android-system-20261019/ios-android-v{n}' for n in [13, 14, 26, 36, 37]],
    REPORTS/'android-system-20261019/android-disks-v3',
    REPORTS/'android-system-20261019/android-system-preinstalled-v1',
    REPORTS/'android-system-20261019/ubuntu-kernel-5.15',
    REPORTS/'android-system-20261019/ios-graphics-v3',
    REPORTS/'android-system-20261019/ios-checkpoint-v4',
    REPORTS/'android-system-20261019/ios-display-v4',
    REPORTS/'android-system-20261019/ios-kernel-v2',
    REPORTS/'android-userland-20261019',
    REPORTS/'telegram-ios-20261004',
    ROOT/'PCGameRuntime/App', ROOT/'PCGameRuntime/Core',
    ROOT/'PCGameRuntime/Assets.xcassets', ROOT/'PCGameRuntime/WebKitGuestEngine',
    ROOT/'RuntimeDeviceProbe', ROOT/'Tests', ROOT/'ThirdParty',
]
SOURCE_SUFFIXES = {'.c', '.h', '.m', '.mm', '.cpp', '.swift', '.metal', '.java',
                   '.js', '.html', '.css', '.py', '.sh', '.json', '.md'}
GAME_NAMES = {'gta5.exe', 'playgtav.exe', 'gtavlauncher.exe'}


def digest_file(path):
    h = hashlib.sha256()
    with path.open('rb') as stream:
        for data in iter(lambda: stream.read(1024*1024), b''):
            h.update(data)
    return h.hexdigest()


def files(path):
    if path.is_file():
        yield path
    else:
        for parent, dirs, names in os.walk(path, followlinks=False):
            dirs[:] = [d for d in dirs if not (Path(parent)/d).is_symlink()]
            for name in names:
                p = Path(parent)/name
                if not p.is_symlink():
                    yield p


def fingerprint(paths):
    """Deletion must not change any retained file's identity, size or bytes' mtime."""
    h = hashlib.sha256()
    count = 0
    for path in paths:
        if not path.exists():
            raise ValueError('Required preserved path missing: '+str(path))
        for p in sorted(files(path)):
            st = p.stat()
            h.update(json.dumps([str(p.relative_to(ROOT)), st.st_ino,
                                 st.st_size, st.st_mtime_ns]).encode())
            count += 1
    return {'sha256': h.hexdigest(), 'fileCount': count}


def ensure_idle():
    output = subprocess.run(['ps', '-axo', 'comm='], capture_output=True, text=True, check=True).stdout
    active = [s for s in output.splitlines() if Path(s.strip()).name in
              {'runner', 'xcodebuild', 'codesign', 'ninja', 'make', 'cmake',
               'swift-build', 'swift-frontend', 'clang', 'clang++', 'qemu-system-aarch64'}]
    if active:
        raise ValueError('Stop build/VM/signing jobs before cleanup: '+', '.join(active))


def make_plan():
    groups = defaultdict(list)
    for family in FAMILIES:
        root = REPORTS/family
        if root.is_symlink():
            raise ValueError('Report family must not be a symlink: '+str(root))
        for parent, dirs, _ in os.walk(root, followlinks=False):
            for name in list(dirs):
                p = Path(parent)/name
                if p.is_symlink():
                    dirs.remove(name)
                    continue
                if p.suffix != '.app':
                    continue
                dirs.remove(name)
                match = re.fullmatch(r'(.+)-v(\d+)', p.parent.name)
                if match:
                    groups[(p.parent.parent, match[1], name)].append((int(match[2]), p))
    selected, skipped = [], []
    for group in groups.values():
        ordered = sorted(group, reverse=True)
        for _, app in ordered[2:]:
            if any(app == p or app.is_relative_to(p) or p.is_relative_to(app) for p in PROTECTED):
                continue
            manifest = app.parent/'manifest.json'
            if manifest.exists():
                data = json.loads(manifest.read_text())
                if data.get('gameBytesBundled') is True:
                    skipped.append(str(app.relative_to(ROOT)))
                    continue
            inventory = list(files(app))
            if any(f.name.lower() in GAME_NAMES or f.suffix.lower() in {'.rpf', '.p12', '.key'} for f in inventory):
                skipped.append(str(app.relative_to(ROOT)))
                continue
            selected.append({'path': str(app.relative_to(ROOT)), 'kind': 'superseded-app',
                             'reason': 'Two newer bundles retained; sources/evidence retained',
                             'logicalBytes': sum(f.stat().st_size for f in inventory),
                             'allocatedBytes': sum(f.stat().st_blocks*512 for f in inventory),
                             'fileCount': len(inventory)})
    host = REPORTS/'android-system-20261019/host-android-comparison'
    # These are stopped diagnostic clones, never attached to Telegram/game storage.
    # Retain both the newest cold replay and newest cached replay for comparison.
    for name in ['firstboot-v1', 'firstboot-v2', 'firstboot-v18', 'firstboot-v19', 'firstboot-v21']:
        for disk in ['data.img', 'system.img']:
            p = host/name/disk
            if p.exists() and not p.is_symlink():
                st = p.stat()
                selected.append({'path': str(p.relative_to(ROOT)), 'kind': 'stopped-host-replay-disk',
                                 'reason': 'Superseded isolated host replay; original runtime disks retained',
                                 'logicalBytes': st.st_size, 'allocatedBytes': st.st_blocks*512, 'fileCount': 1})
    for name in ['.build/x86_64-apple-macosx', 'PCGameRuntime/.build/x86_64-apple-macosx']:
        p = ROOT/name
        if p.exists() and not p.is_symlink():
            inventory = list(files(p))
            selected.append({'path': name, 'kind': 'swift-build-cache', 'reason': 'Generated Swift objects only',
                             'logicalBytes': sum(f.stat().st_size for f in inventory),
                             'allocatedBytes': sum(f.stat().st_blocks*512 for f in inventory),
                             'fileCount': len(inventory)})
    return sorted(selected, key=lambda v: v['path']), skipped


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--apply', action='store_true')
    a = parser.parse_args()
    ensure_idle()
    out = a.output.resolve()
    if not out.is_relative_to(REPORTS) or out.exists():
        raise ValueError('Use a fresh audit directory beneath Reports/local')
    plan, skipped = make_plan()
    out.mkdir(parents=True)
    initial_free = shutil.disk_usage(ROOT).free
    before = fingerprint(PROTECTED)
    report = {'scope': 'Local generated outputs only; no phone or Telegram operation',
              'dryRun': not a.apply, 'freeBefore': initial_free, 'preservedBefore': before,
              'protectedPaths': [str(p.relative_to(ROOT)) for p in PROTECTED],
              'items': plan, 'skippedGameOrKeyBundles': skipped,
              'allocatedBytesAreSharedExtentEstimates': True}
    (out/'plan.json').write_text(json.dumps(report, indent=2)+'\n')
    if not a.apply:
        print(json.dumps({'dryRun': True, 'items': len(plan),
                          'estimatedAllocatedGiB': round(sum(p['allocatedBytes'] for p in plan)/1024**3, 2),
                          'protectedFiles': before['fileCount'], 'gameOrKeyBundlesSkipped': len(skipped)}))
        return
    # Preserve distinct source snapshots carried only inside old app bundles.
    # Payloads/libraries are reproducible outputs, not original user game files.
    index, objects = [], set()
    with tarfile.open(out/'retired-bundle-sources.tar.gz', 'w:gz') as archive:
        for item in plan:
            if item['kind'] != 'superseded-app':
                continue
            for p in files(ROOT/item['path']):
                if p.suffix.lower() not in SOURCE_SUFFIXES:
                    continue
                if p.stat().st_size > 16*1024*1024:
                    raise ValueError('Unexpected large source; inspect before deleting: '+str(p))
                digest = digest_file(p)
                index.append({'path': str(p.relative_to(ROOT)), 'sha256': digest, 'bytes': p.stat().st_size})
                if digest not in objects:
                    archive.add(p, arcname='objects/'+digest, recursive=False)
                    objects.add(digest)
        data = json.dumps(index, indent=2).encode()
        entry = tarfile.TarInfo('index.json')
        entry.size = len(data)
        archive.addfile(entry, io.BytesIO(data))
    # Read every archived object back before deleting its original snapshot.
    with tarfile.open(out/'retired-bundle-sources.tar.gz', 'r:gz') as archive:
        verified = set()
        for member in archive:
            if not member.name.startswith('objects/'):
                continue
            stream = archive.extractfile(member)
            if hashlib.sha256(stream.read()).hexdigest() != member.name.split('/')[1]:
                raise ValueError('Source snapshot archive verification failed')
            verified.add(member.name.split('/')[1])
        if verified != objects:
            raise ValueError('Incomplete source snapshot archive')
    report['sourceArchiveSHA256'] = digest_file(out/'retired-bundle-sources.tar.gz')
    report['archivedSourceFiles'] = len(index)
    report['archivedUniqueSourceFiles'] = len(objects)
    report['completed'] = []
    (out/'result.json').write_text(json.dumps(report, indent=2)+'\n')
    ensure_idle()
    for item in plan:
        p = ROOT/item['path']
        if p.is_symlink() or not p.exists() or p.resolve() != p or not p.resolve().is_relative_to(ROOT):
            raise ValueError('Cleanup path changed: '+str(p))
        if any(p == keep or p.is_relative_to(keep) or keep.is_relative_to(p) for keep in PROTECTED):
            raise ValueError('Cleanup overlaps retained files: '+str(p))
        if p.is_dir():
            shutil.rmtree(p)
        else:
            p.unlink()
        report['completed'].append(item['path'])
        if item['kind'] == 'superseded-app':
            (p.parent/'retired-build.json').write_text(json.dumps({
                'retiredApp': p.name, 'reason': item['reason'],
                'rebuildRequiredBeforeReplay': True,
                'sourceArchive': str((out/'retired-bundle-sources.tar.gz').relative_to(ROOT))}, indent=2)+'\n')
        (out/'result.json').write_text(json.dumps(report, indent=2)+'\n')
    after = fingerprint(PROTECTED)
    report.update({'preservedAfter': after, 'preservedFilesUnchanged': after == before,
                   'freeAfter': shutil.disk_usage(ROOT).free, 'finishedAtUnix': time.time()})
    report['reclaimedBytes'] = report['freeAfter']-initial_free
    (out/'result.json').write_text(json.dumps(report, indent=2)+'\n')
    if after != before:
        raise RuntimeError('Retained input fingerprint changed; inspect the audit')
    print(json.dumps({'deletedOutputs': len(report['completed']),
                      'reclaimedGiB': round(report['reclaimedBytes']/1024**3, 3),
                      'freeGiB': round(report['freeAfter']/1024**3, 3),
                      'preservedFilesUnchanged': True,
                      'sourceSnapshotsArchived': len(index)}))


if __name__ == '__main__':
    main()
