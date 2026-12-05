#!/usr/bin/env python3
"""Compress older sealed diagnostic output while leaving active runs untouched."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import mmap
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


def receipt_metadata(path):
    # Saved observations contain tens of thousands of API objects. Only these
    # two small top-level fields are needed; do not materialize the full trace.
    with path.open('rb') as stream, mmap.mmap(stream.fileno(),0,access=mmap.ACCESS_READ) as mapped:
        result={}
        for key in ('finishedUTC','artifactSHA256'):
            token=('"'+key+'":').encode()
            offset=mapped.find(token)
            if offset<0:
                result[key]=None
                continue
            start=offset+len(token)
            while mapped[start:start+1] in (b' ',b'\r',b'\n',b'\t'):
                start+=1
            value,length=json.JSONDecoder().raw_decode(mapped[start:start+1048576].decode())
            assert length<1048576 and mapped.find(token,start+length)<0
            result[key]=value
        return result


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
            candidates=[]
            for name in ('host.stdout','reentry.stdout','post-stop-responses.jsonl'):
                path=folder/name
                if not path.is_file() or path.is_symlink():
                    continue
                st=path.stat()
                if st.st_nlink==1 and st.st_size>=5_000_000 and not st.st_flags & stat.UF_COMPRESSED:
                    candidates.append(name)
            if not candidates:
                continue
            receipt_hash = sha(rp)
            receipt = receipt_metadata(rp)
            if not receipt.get('finishedUTC'):
                continue
            for name in candidates:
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
                    assert receipt_metadata(rp).get('finishedUTC')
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
