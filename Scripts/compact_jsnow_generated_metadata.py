#!/usr/bin/env python3
"""Compress sealed historical generated C/metadata, retaining exact bytes."""
import argparse
from datetime import datetime,timezone
import hashlib
import json
import mmap
import os
from pathlib import Path
import shutil
import stat
import subprocess

ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/'Reports/local/jsnow-gta-intake-20261109'


def sha(path):
    h=hashlib.sha256()
    with path.open('rb')as f:
        for data in iter(lambda:f.read(1048576),b''):h.update(data)
    return h.hexdigest()


def fields(path):
    result={}
    with path.open('rb')as f,mmap.mmap(f.fileno(),0,access=mmap.ACCESS_READ)as mapped:
        for key in ('status','artifactSHA256'):
            token=('\n  "'+key+'": ').encode();at=mapped.find(token)
            if at<0:return None
            start=at+len(token)
            value,length=json.JSONDecoder().raw_decode(mapped[start:start+4194304].decode())
            assert length<4194304
            result[key]=value
    return result


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--target-free-bytes',type=int,default=4_000_000_000)
    args=parser.parse_args();out=args.output.resolve();out.relative_to(BASE)
    assert not out.exists()
    busy={'owned-startup','clang','clang++','ld','make','cmake','xcodebuild','swiftc','swift-frontend'}
    assert not any(Path(p.strip()).name in busy for p in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines())
    out.mkdir()
    report=dict(status='INCOMPLETE',sourceSHA256=sha(Path(__file__)),
        startedUTC=datetime.now(timezone.utc).isoformat(),availableBefore=shutil.disk_usage(ROOT).free,
        targetFreeBytes=args.target_free_bytes,records=[],logicalBytesChanged=False,
        originalGameAccountOrSaveDataSelected=False)
    def store():(out/'receipt.json').write_text(json.dumps(report,indent=2)+'\n')
    store()
    try:
        folders=list(BASE.glob('gta-*-code-*'))
        for old_root in (ROOT/'Reports/local/jsnow-m6-20261105',ROOT/'Reports/local/jsnow-m6-20261108',ROOT/'Reports/local/jsnow-m6-20261107'):
            if old_root.exists():folders.extend(p for p in old_root.iterdir()if p.is_dir()and p.name.startswith('gta'))
        canonical={}
        for folder in sorted(folders):
            rp=folder/'receipt.json'
            metadata=fields(rp)if rp.is_file()and rp.stat().st_size else None
            metadata=metadata or {}
            receipt_hash=sha(rp)if rp.is_file()else None
            for name in ('options.json','execution-windows.json','execution-entry-roots.json','code-provenance.json',
                         'layout.json','prepared/PreparedProgram.c','prepared/manifest.json'):
                path=folder/name
                if not path.is_file()or path.is_symlink():continue
                before=path.stat()
                if before.st_nlink!=1 or before.st_size<100_000:continue
                expected=metadata.get('artifactSHA256',{}).get(name)or sha(path)
                key=(expected,before.st_uid,before.st_gid,stat.S_IMODE(before.st_mode))
                if before.st_flags&stat.UF_COMPRESSED:
                    canonical.setdefault(key,path);continue
                assert path.resolve()==path and sha(path)==expected
                item=dict(path=str(path.relative_to(ROOT)),sha256=expected,
                          receiptSHA256=receipt_hash,logicalBytes=before.st_size,
                          priorArtifactDigestAvailable=bool(metadata.get('artifactSHA256',{}).get(name)),
                          allocatedBefore=before.st_blocks*512,compressed=False)
                report['records'].append(item);store()
                temp=path.with_name(path.name+'.hallow-compressed')
                assert not temp.exists()and not temp.is_symlink()
                try:
                    prior=canonical.get(key)
                    if prior:
                        assert sha(prior)==expected
                        subprocess.run(['cp','-pc',str(prior),str(temp)],check=True,timeout=180)
                    else:subprocess.run(['ditto','--hfsCompression','--nocache',str(path),str(temp)],check=True,timeout=180)
                    after=temp.stat()
                    assert after.st_flags&stat.UF_COMPRESSED and after.st_size==before.st_size and sha(temp)==expected
                    assert (after.st_uid,after.st_gid,stat.S_IMODE(after.st_mode))==(before.st_uid,before.st_gid,stat.S_IMODE(before.st_mode))
                    assert sha(path)==expected and (receipt_hash is None or sha(rp)==receipt_hash)
                    os.utime(temp,ns=(before.st_atime_ns,before.st_mtime_ns))
                    os.replace(temp,path);assert sha(path)==expected
                    canonical.setdefault(key,path)
                    item.update(compressed=True,allocatedAfter=path.stat().st_blocks*512);store()
                finally:
                    if temp.exists():temp.unlink()
                if shutil.disk_usage(ROOT).free>=args.target_free_bytes:
                    report['status']='DONE';return
        report['status']='CANDIDATES_EXHAUSTED'
    except BaseException as error:
        report['failure']=type(error).__name__+': '+str(error);raise
    finally:
        report.update(finishedUTC=datetime.now(timezone.utc).isoformat(),availableAfter=shutil.disk_usage(ROOT).free)
        store();print(json.dumps({k:report[k]for k in ('status','availableBefore','availableAfter')}),flush=True)


if __name__=='__main__':main()
