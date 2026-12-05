#!/usr/bin/env python3
"""Remove project-only Xcode caches and clone byte-identical generated files.

No original game, account, save, source, product or evidence file is deleted.
APFS clones preserve duplicate paths/content and remain independent on writes.
"""
import argparse
from collections import defaultdict
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / 'Reports/local'
CACHE_NAMES = {'ModuleCache.noindex', 'Intermediates.noindex', 'Index.noindex',
               'SDKStatCaches.noindex', 'SymbolCache.noindex'}
EXCLUDE = {'.git', '.venv', 'venv', 'node_modules', 'Incoming', 'GameData',
           'GameStore', 'Source', 'ThirdParty'}
BUSY = {'clang', 'clang++', 'ld', 'xcodebuild', 'make', 'cmake', 'ninja',
        'swiftc', 'swift-frontend', 'codesign', 'owned-startup'}


def sha(path):
    h = hashlib.sha256()
    with path.open('rb') as stream:
        for b in iter(lambda: stream.read(1024 * 1024), b''):
            h.update(b)
    return h.hexdigest()


def idle():
    names = subprocess.check_output(['ps', '-Ao', 'comm='], text=True).splitlines()
    if any(Path(n.strip()).name in BUSY for n in names):
        raise RuntimeError('Build/run lane is occupied; leave files alone')


def regular(path):
    return not path.is_symlink() and path.resolve() == path and path.is_file()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output', type=Path, required=True)
    p.add_argument('--apply', action='store_true')
    a = p.parse_args()
    idle()
    out = a.output.resolve()
    out.relative_to(REPORTS)
    out.mkdir(parents=True, exist_ok=False)
    receipt = {'status': 'INVENTORY', 'apply': a.apply,
               'startedUTC': datetime.now(timezone.utc).isoformat(),
               'availableBefore': shutil.disk_usage(ROOT).free,
               'limitBytes': 60 * 1000**3, 'caches': [], 'clones': [],
               'notes': ['Scope: this project only; no iPhone or Telegram operation.',
                         'Clone sizes are logical; free-space delta measures reclaimed space.',
                         'Keep all products, source snapshots, raw receipts and game/account/save files.']}

    def store():
        (out / 'receipt.json').write_text(json.dumps(receipt, indent=2) + '\n')

    store()
    candidates = defaultdict(list)
    caches = []
    # Skip duplicates already consolidated in this session.
    done = REPORTS / 'jsnow-gta-intake-20261109/generated-image-clone-dedup-20261111.json'
    prior = json.loads(done.read_text()) if done.is_file() else {}
    # It is also safe to clone an already shared file, but avoid unnecessary I/O.
    already = set()
    for value in prior.values():
        if isinstance(value, list):
            for item in value:
                if isinstance(item, dict):
                    for key in ('path', 'destination', 'duplicate'):
                        if isinstance(item.get(key), str):
                            already.add(item[key])
    for directory, children, names in os.walk(REPORTS, followlinks=False):
        parent = Path(directory)
        children[:] = [n for n in children if n not in EXCLUDE
                       and not (parent / n).is_symlink() and parent / n != out]
        for name in list(children):
            if name in CACHE_NAMES:
                path = parent / name
                # Only Xcode-generated directories below an explicit derived root.
                if 'derived' in path.relative_to(REPORTS).parts:
                    caches.append(path)
                children.remove(name)
        parts = parent.relative_to(REPORTS).parts
        in_app = any(n.endswith('.app') for n in parts)
        snapshot = 'sources' in parts
        for name in names:
            path = parent / name
            if not regular(path):
                continue
            st = path.stat()
            generated_image = parent.name == 'prepared' and name in {
                'PreparedOriginal.bin', 'PreparedImage.bin'}
            if st.st_size < 1024 * 1024 or st.st_nlink != 1:
                continue
            if in_app or generated_image or (snapshot and path.suffix in {'.c', '.h', '.inc', '.py'}):
                candidates[st.st_size].append(path)
    for path in sorted(caches):
        if path.resolve() != path or path.is_symlink():
            raise ValueError('Unexpected cache link')
        total = files = 0
        for directory, children, names in os.walk(path, followlinks=False):
            parent = Path(directory)
            children[:] = [n for n in children if not (parent / n).is_symlink()]
            for name in names:
                q = parent / name
                if q.is_symlink():
                    continue
                total += q.stat().st_size
                files += 1
        receipt['caches'].append({'path': str(path.relative_to(ROOT)),
                                  'logicalBytes': total, 'files': files, 'removed': False})
    selected = sum(n['logicalBytes'] for n in receipt['caches'])
    if selected > receipt['limitBytes']:
        raise ValueError('Cache plan exceeds cleanup limit')
    store()
    if a.apply:
        idle()
        for item in receipt['caches']:
            path = ROOT / item['path']
            if path.resolve() != path or path.is_symlink() or path.name not in CACHE_NAMES:
                raise ValueError('Cache identity changed')
            shutil.rmtree(path)
            item['removed'] = True
            store()
    for size, paths in sorted(candidates.items(), reverse=True):
        if len(paths) < 2:
            continue
        known = {}
        for path in sorted(paths):
            digest = sha(path)
            if digest not in known:
                known[digest] = path
                continue
            canonical = known[digest]
            if str(path.relative_to(ROOT)) in already or str(path) in already:
                continue
            if selected + size > receipt['limitBytes']:
                continue
            selected += size
            item = {'path': str(path.relative_to(ROOT)),
                    'canonical': str(canonical.relative_to(ROOT)),
                    'bytes': size, 'sha256': digest, 'cloned': False}
            receipt['clones'].append(item)
            store()
            if not a.apply:
                continue
            before = path.stat()
            temp = path.with_name(path.name + '.hallow-cleanup-clone')
            if temp.exists() or temp.is_symlink():
                raise ValueError('Unexpected temporary clone')
            try:
                subprocess.run(['cp', '-pc', str(canonical), str(temp)], check=True)
                if sha(temp) != digest or sha(path) != digest:
                    raise ValueError('File changed while consolidating')
                os.chmod(temp, before.st_mode & 0o7777)
                os.utime(temp, ns=(before.st_atime_ns, before.st_mtime_ns))
                os.replace(temp, path)
                if sha(path) != digest:
                    raise ValueError('Clone content mismatch')
                item['cloned'] = True
            finally:
                if temp.exists():
                    temp.unlink()
            store()
    receipt.update(status='DONE' if a.apply else 'DRY_RUN',
                   selectedLogicalBytes=selected,
                   availableAfter=shutil.disk_usage(ROOT).free,
                   finishedUTC=datetime.now(timezone.utc).isoformat())
    receipt['reclaimedBytes'] = receipt['availableAfter'] - receipt['availableBefore']
    store()
    print(json.dumps({k: receipt[k] for k in ['status', 'reclaimedBytes', 'availableAfter']}))
    print(json.dumps({'removedCaches': sum(n['removed'] for n in receipt['caches']),
                      'consolidatedFiles': sum(n['cloned'] for n in receipt['clones'])}))


if __name__ == '__main__':
    main()
