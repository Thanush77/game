#!/usr/bin/env python3
"""Share identical generated C storage with APFS clones; retain every byte/path."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import time
import subprocess

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT/'Reports/local/jsnow-gta-intake-20261109'


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def idle():
    busy = {'clang', 'clang++', 'ld', 'xcodebuild', 'make', 'cmake', 'ninja',
            'swiftc', 'swift-frontend', 'codesign', 'owned-startup'}
    assert not any(Path(name.strip()).name in busy for name in
                   subprocess.check_output(['ps', '-Ao', 'comm='], text=True).splitlines())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--apply', action='store_true')
    parser.add_argument('--skip-ledger', type=Path, action='append', default=[])
    args = parser.parse_args()
    idle()
    out = args.output.resolve()
    out.relative_to(BASE)
    assert not out.exists()
    report = dict(status='RUNNING', apply=args.apply, startedUTC=datetime.now(timezone.utc).isoformat(),
                  sourceSHA256=sha(Path(__file__)), availableBefore=shutil.disk_usage(ROOT).free,
                  targetFreeBytes=1280*1024**2, logicalLimitBytes=3*1024**3,
                  scope='Only manifest-verified generated C in GTA prepared snapshots; no path removed',
                  files=[], manifests=[], logicalBytesConsolidated=0)
    def store():
        out.write_text(json.dumps(report, indent=2)+'\n')
    store()
    canonical = {}
    already_shared={}
    report['skipLedgers']=[]
    report['alreadySharedPathsSkipped']=0
    for ledger in args.skip_ledger:
        ledger=ledger.resolve();ledger.relative_to(BASE)
        value=json.loads(ledger.read_bytes())
        report['skipLedgers'].append(dict(path=str(ledger.relative_to(ROOT)),sha256=sha(ledger)))
        for item in value.get('files',[]):
            if item.get('cloned'):already_shared[item['path']]=item['sha256']
    started=time.monotonic()
    deadline_reached=False
    try:
        manifests = sorted(BASE.glob('gta-*-code-v*/prepared/manifest.json'),
                           key=lambda path:path.stat().st_mtime_ns, reverse=True)
        for manifest_path in manifests:
            if deadline_reached:break
            if args.apply and shutil.disk_usage(ROOT).free >= report['targetFreeBytes']:
                break
            folder = manifest_path.parent
            receipt_path = folder.parent/'receipt.json'
            if not receipt_path.is_file():
                continue
            receipt = json.loads(receipt_path.read_bytes())
            if receipt.get('manifestSHA256') != sha(manifest_path):
                continue
            manifest = json.loads(manifest_path.read_bytes())
            units = manifest.get('translationUnits')
            if not isinstance(units, dict):
                continue
            report['manifests'].append(dict(path=str(manifest_path.relative_to(ROOT)), sha256=sha(manifest_path)))
            for name, digest in units.items():
                if time.monotonic()-started>=60:
                    deadline_reached=True;break
                # Preparations also declare assembly image units. They are
                # outside this C-only consolidation scope and remain intact.
                if not re.fullmatch(r'Prepared(?:Group-\d+|Entry|Program)\.c', name):
                    continue
                path = folder/name
                assert path.resolve() == path and not path.is_symlink() and path.is_file()
                assert sha(path) == digest
                stat = path.stat()
                key = (stat.st_size, digest)
                source = canonical.get(key)
                if source is None:
                    canonical[key] = path
                    continue
                if source == path or stat.st_size < 16384:
                    continue
                if already_shared.get(str(path.relative_to(ROOT)))==digest:
                    report['alreadySharedPathsSkipped']+=1
                    continue
                if report['logicalBytesConsolidated']+stat.st_size > report['logicalLimitBytes']:
                    continue
                item = dict(path=str(path.relative_to(ROOT)), canonical=str(source.relative_to(ROOT)),
                            bytes=stat.st_size, sha256=digest, cloned=False)
                report['files'].append(item)
                if args.apply:
                    idle()
                    temporary = path.with_name(path.name+'.jsnow-identical-clone')
                    assert not temporary.exists() and not temporary.is_symlink()
                    try:
                        subprocess.run(['cp', '-pc', str(source), str(temporary)], check=True)
                        assert sha(temporary) == sha(path) == digest
                        os.chmod(temporary, stat.st_mode & 0o7777)
                        os.utime(temporary, ns=(stat.st_atime_ns, stat.st_mtime_ns))
                        os.replace(temporary, path)
                        assert sha(path) == digest
                        item['cloned'] = True
                    finally:
                        if temporary.exists():
                            temporary.unlink()
                report['logicalBytesConsolidated'] += stat.st_size
                if len(report['files']) % 100 == 0:
                    store()
            store()
        report['status'] = 'IDENTICAL_GENERATED_SOURCE_PATHS_AND_CONTENT_RETAINED' if args.apply else 'DRY_RUN'
        report['boundedTimeStop']=deadline_reached
        report['maximumMutationWindowSeconds']=60
    except BaseException as error:
        report['status'] = 'INCOMPLETE'
        report['failure'] = type(error).__name__+': '+str(error)
        raise
    finally:
        report['availableAfter'] = shutil.disk_usage(ROOT).free
        report['observedFreeSpaceDelta'] = report['availableAfter']-report['availableBefore']
        report['finishedUTC'] = datetime.now(timezone.utc).isoformat()
        store()
    print(json.dumps({key:report[key] for key in ('status', 'logicalBytesConsolidated', 'observedFreeSpaceDelta', 'availableAfter')}))


if __name__ == '__main__':
    main()
