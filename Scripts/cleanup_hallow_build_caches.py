#!/usr/bin/env python3
"""Inventory/remove only regenerable caches; retain products, data and evidence."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT/'Reports/local'
USER = Path('/Users/syedkhaja')
CURRENT = REPORTS/'jsnow-m2-20261102/device-app-v1/derived'
NAMES = ['ModuleCache.noindex', 'Index.noindex', 'SDKStatCaches.noindex', 'SymbolCache.noindex', 'Build/Intermediates.noindex']


def sha(path):
    digest = hashlib.sha256()
    with path.open('rb') as source:
        for block in iter(lambda: source.read(1_048_576), b''):
            digest.update(block)
    return digest.hexdigest()


def available():
    return shutil.disk_usage(ROOT).free


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()
    names = subprocess.check_output(['ps', '-Ao', 'comm'], text=True).splitlines()
    if any(Path(n.strip()).name in {'xcodebuild', 'swiftc', 'swift-frontend', 'clang', 'make', 'cmake', 'ld'} for n in names):
        raise SystemExit('A build is active; refuse cache removal')
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=False)
    targets = {}

    def add(path, kind):
        if path.is_dir() and not path.is_symlink() and path.resolve() == path:
            if path.stat().st_uid == os.getuid():
                targets[str(path)] = kind

    roots = [REPORTS, USER/'Library/Developer/Xcode/DerivedData']
    for base in roots:
        if not base.is_dir():
            continue
        for directory, children, files in os.walk(base, followlinks=False):
            path = Path(directory)
            if path == CURRENT:
                children[:] = []
                continue
            if 'info.plist' in files and 'Build' in children:
                for name in NAMES:
                    add(path/name, 'Xcode rebuild cache')
                # Products contain signed apps/symbols. Retain and do not scan.
                children[:] = [n for n in children if n not in {'Build', *NAMES}]
            if path == USER/'Library/Developer/Xcode/DerivedData':
                for name in NAMES[:-1]:
                    add(path/name, 'Xcode rebuild cache')
            children[:] = [n for n in children if n not in {'.git', 'node_modules', '.venv', 'venv', 'ThirdParty', 'Incoming', 'GameData', 'GameStore', 'Products'} and not (path/n).is_symlink() and str(path/n) not in targets]

    chrome = USER/'Library/Caches/Google/Chrome'
    if chrome.is_dir():
        for profile in chrome.iterdir():
            if profile.is_dir() and (profile.name == 'Default' or profile.name.startswith('Profile ')):
                for name in ['Cache', 'Code Cache', 'GPUCache']:
                    add(profile/name, 'Chrome rendered/web response cache; no cookies/history/login store')
        for name in ['ShaderCache', 'GrShaderCache', 'GraphiteDawnCache']:
            add(chrome/name, 'Chrome shader cache')
    add(USER/'Library/Caches/pip', 'Re-downloadable Python package cache')
    add(USER/'Library/Caches/Homebrew/downloads', 'Re-downloadable package archives')

    # No overlapping recursive removals.
    ordered = sorted(targets, key=lambda n: (len(Path(n).parts), n))
    selected = []
    for name in ordered:
        if not any(Path(name).is_relative_to(Path(parent)) for parent in selected):
            selected.append(name)
    sizes = {}
    for start in range(0, len(selected), 100):
        result = subprocess.run(['du', '-sk', *selected[start:start+100]], capture_output=True, text=True)
        for line in result.stdout.splitlines():
            value, name = line.split('\t', 1)
            sizes[name] = int(value)*1024
    protected = [ROOT/'CloudGaming/gameStream/HallowNativeSaves.swift',
                 ROOT/'CloudGaming/gameStream/HallowSavedCatalog.swift',
                 REPORTS/'jsnow-m1-20261102/device-app-v1/derived/Build/Products/Release-iphoneos/HaloPlay.app/HaloPlay',
                 CURRENT/'Build/Products/Release-iphoneos/HaloPlay.app/HaloPlay']
    fingerprints = {str(p): sha(p) for p in protected if p.is_file()}
    receipt = {'schema': 'hallow.regenerable-cache-cleanup/1', 'status': 'INVENTORIED',
               'startedUTC': datetime.now(timezone.utc).isoformat(), 'apply': args.apply,
               'availableBefore': available(), 'sourceAndProductSHA256Before': fingerprints,
               'currentM2BuildCacheRetained': str(CURRENT), 'selectedBytesBefore': sum(sizes.values()),
               'targets': [{'path': n, 'kind': targets[n], 'allocatedBytesBefore': sizes.get(n), 'removed': False} for n in selected],
               'notes': ['Actual free-space delta may differ from cache sizes because of APFS sharing and background writes.',
                         'No game/save/account/session/config/source/product/receipt/trash/simulator/unknown cache deletion.']}
    report = out/'receipt.json'
    report.write_text(json.dumps(receipt, indent=2)+'\n')
    if args.apply:
        for item in receipt['targets']:
            path = Path(item['path'])
            try:
                if path.is_symlink() or path.resolve() != path or path.stat().st_uid != os.getuid():
                    raise RuntimeError('Cache identity changed; skipped')
                shutil.rmtree(path)
                item['removed'] = True
            except Exception as error:
                item['errorType'] = type(error).__name__
            report.write_text(json.dumps(receipt, indent=2)+'\n')
        unchanged = all(p.is_file() and sha(p) == digest for name, digest in fingerprints.items() for p in [Path(name)])
        receipt['protectedFingerprintsUnchanged'] = unchanged
        receipt['status'] = 'DONE' if unchanged and all(n['removed'] for n in receipt['targets']) else 'DONE_WITH_SKIPS'
    receipt.update(availableAfter=available(), completedUTC=datetime.now(timezone.utc).isoformat())
    report.write_text(json.dumps(receipt, indent=2)+'\n')
    print(json.dumps({k: receipt[k] for k in ['status', 'apply', 'selectedBytesBefore', 'availableBefore', 'availableAfter']}))
    print('Targets:', len(selected), 'Receipt:', report)


if __name__ == '__main__':
    main()
