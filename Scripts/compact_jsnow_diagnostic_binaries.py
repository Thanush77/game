#!/usr/bin/env python3
"""Transparently compress sealed diagnostic binaries, preserving their bytes.

Only generated original-entry Mac observers are eligible. The current owner-link
and type-factory binaries are kept uncompressed. No game, account or save file
is selected; every replacement must retain its recorded SHA-256 and permissions.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT/'Reports/local/jsnow-gta-intake-20261109'


def sha(path):
    h = hashlib.sha256()
    with path.open('rb') as source:
        for block in iter(lambda: source.read(1048576), b''):
            h.update(block)
    return h.hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()
    busy = {'owned-startup', 'clang', 'clang++', 'ld', 'make', 'cmake', 'xcodebuild', 'swiftc', 'swift-frontend'}
    assert not any(Path(n.strip()).name in busy for n in subprocess.check_output(['ps', '-Ao', 'comm='], text=True).splitlines())
    output = args.output.resolve()
    output.relative_to(BASE)
    output.mkdir(exist_ok=False)
    report = dict(status='INVENTORY', apply=args.apply, startedUTC=datetime.now(timezone.utc).isoformat(),
                  sourceSHA256=sha(Path(__file__)), availableBefore=shutil.disk_usage(ROOT).free,
                  byteChangesPermitted=False, records=[])
    def store():
        (output/'receipt.json').write_text(json.dumps(report, indent=2)+'\n')
    store()
    try:
        for path in sorted(BASE.glob('gta-*startup*/owned-startup')):
            if path.parent.name in {'gta-owner-link-startup-v1', 'gta-type-factory-startup-v1'}:
                continue
            st = path.stat()
            if path.is_symlink() or path.resolve() != path or st.st_nlink != 1 or st.st_flags & stat.UF_COMPRESSED:
                continue
            receipt_path = path.parent/'receipt.json'
            if not receipt_path.exists():
                continue
            prior = json.loads(receipt_path.read_text())
            digest = prior.get('hostSHA256')
            if not digest or prior.get('artifactSHA256', {}).get('owned-startup') != digest:
                continue
            with path.open('rb') as stream:
                if stream.read(4) != bytes.fromhex('cffaedfe'):
                    continue
            assert sha(path) == digest
            item = dict(path=str(path.relative_to(ROOT)), sha256=digest,
                        receiptSHA256=sha(receipt_path), logicalBytes=st.st_size,
                        allocatedBefore=st.st_blocks*512, compressed=False)
            report['records'].append(item)
            store()
            if not args.apply:
                continue
            temporary = path.with_name('owned-startup.hallow-compressed')
            assert not temporary.exists() and not temporary.is_symlink()
            try:
                subprocess.run(['ditto', '--hfsCompression', '--nocache', str(path), str(temporary)], check=True, timeout=120)
                new = temporary.stat()
                assert new.st_size == st.st_size and sha(temporary) == digest
                assert stat.S_IMODE(new.st_mode) == stat.S_IMODE(st.st_mode)
                assert (new.st_uid, new.st_gid) == (st.st_uid, st.st_gid)
                assert new.st_flags & stat.UF_COMPRESSED
                assert sha(path) == digest
                os.replace(temporary, path)
                assert sha(path) == digest
                item.update(compressed=True, allocatedAfter=path.stat().st_blocks*512)
                store()
            finally:
                if temporary.exists():
                    temporary.unlink()
            if shutil.disk_usage(ROOT).free >= 2_000_000_000:
                break
        report['status'] = 'DONE' if args.apply else 'INVENTORY'
    except BaseException as error:
        report.update(status='INCOMPLETE', failure=type(error).__name__+': '+str(error))
        raise
    finally:
        report.update(availableAfter=shutil.disk_usage(ROOT).free, finishedUTC=datetime.now(timezone.utc).isoformat())
        store()
    print(json.dumps({k: report[k] for k in ('status', 'availableBefore', 'availableAfter')}), flush=True)


if __name__ == '__main__':
    main()
