#!/usr/bin/env python3
"""Compress older sealed diagnostic output while leaving active runs untouched."""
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
BASE = ROOT / 'Reports/local/jsnow-gta-intake-20261109'


def sha(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda: f.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    out = args.output.resolve()
    out.relative_to(BASE)
    assert not out.exists()
    out.mkdir()
    report = dict(status='INCOMPLETE', sourceSHA256=sha(Path(__file__)),
                  startedUTC=datetime.now(timezone.utc).isoformat(),
                  availableBefore=shutil.disk_usage(ROOT).free, records=[],
                  byteChangesPermitted=False, originalOrAccountDataSelected=False)
    def store():
        (out/'receipt.json').write_text(json.dumps(report, indent=2)+'\n')
    store()
    try:
        for folder in sorted(BASE.glob('gta-*startup*')):
            rp = folder/'receipt.json'
            if not rp.is_file():
                continue
            receipt_hash = sha(rp)
            receipt = json.loads(rp.read_text())
            if not receipt.get('finishedUTC'):
                continue
            for name in ('host.stdout', 'reentry.stdout', 'post-stop-responses.jsonl'):
                path = folder/name
                expected = receipt.get('artifactSHA256', {}).get(name)
                if not expected or not path.is_file() or path.is_symlink():
                    continue
                before = path.stat()
                if before.st_nlink != 1 or before.st_size < 5_000_000 or before.st_flags & stat.UF_COMPRESSED:
                    continue
                assert path.resolve() == path and sha(path) == expected
                temporary = path.with_name(name+'.hallow-compressed')
                assert not temporary.exists() and not temporary.is_symlink()
                item = dict(path=str(path.relative_to(ROOT)), sha256=expected,
                            receiptSHA256=receipt_hash, logicalBytes=before.st_size,
                            allocatedBefore=before.st_blocks*512, compressed=False)
                report['records'].append(item)
                store()
                try:
                    subprocess.run(['ditto','--hfsCompression','--nocache',str(path),str(temporary)],check=True,timeout=120)
                    after = temporary.stat()
                    assert after.st_size == before.st_size and sha(temporary) == expected
                    assert (after.st_uid,after.st_gid,stat.S_IMODE(after.st_mode)) == (before.st_uid,before.st_gid,stat.S_IMODE(before.st_mode))
                    assert after.st_flags & stat.UF_COMPRESSED
                    assert sha(path) == expected and sha(rp) == receipt_hash
                    assert json.loads(rp.read_text()).get('finishedUTC')
                    os.replace(temporary,path)
                    assert sha(path) == expected
                    item.update(compressed=True,allocatedAfter=path.stat().st_blocks*512)
                    store()
                finally:
                    if temporary.exists():
                        temporary.unlink()
                if shutil.disk_usage(ROOT).free >= 1_000_000_000:
                    report['status']='DONE'
                    return
        report['status']='DONE'
    except BaseException as error:
        report['failure']=type(error).__name__+': '+str(error)
        raise
    finally:
        report.update(finishedUTC=datetime.now(timezone.utc).isoformat(),availableAfter=shutil.disk_usage(ROOT).free)
        store()
        print(json.dumps({k:report[k] for k in ('status','availableBefore','availableAfter')}),flush=True)


if __name__ == '__main__':
    main()
