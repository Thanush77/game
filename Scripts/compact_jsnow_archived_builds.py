#!/usr/bin/env python3
"""Recover workspace from old diagnostic receipts/objects without byte changes."""
import argparse
from datetime import datetime,timezone
import hashlib
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess

from compact_jsnow_saved_observations_v2 import receipt_metadata
ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/'Reports/local/jsnow-gta-intake-20261109'


def sha(path):
    h=hashlib.sha256()
    with path.open('rb')as f:
        for b in iter(lambda:f.read(1048576),b''):h.update(b)
    return h.hexdigest()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--target-free-bytes',type=int,default=4_000_000_000)
    args=parser.parse_args();out=args.output.resolve();out.relative_to(BASE);assert not out.exists()
    busy={'owned-startup','clang','clang++','ld','make','cmake','xcodebuild','swiftc','swift-frontend'}
    assert not any(Path(n.strip()).name in busy for n in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines())
    candidates=[]
    for folder in BASE.glob('gta-*startup*'):
        if any(s in folder.name for s in ('qword-clear','owner-link','type-factory')):continue
        rp=folder/'receipt.json'
        if not rp.is_file():continue
        m=receipt_metadata(rp)
        if not m['finishedUTC']:continue
        if rp.stat().st_size>=5_000_000:candidates.append((rp,sha(rp),'sealed-historical-receipt'))
        for p in folder.glob('*.o'):
            expected=(m['artifactSHA256']or{}).get(p.name)
            if expected and p.stat().st_size>=1_000_000:candidates.append((p,expected,'sealed-diagnostic-object'))
    build=ROOT/'ThirdParty/build'
    for suffix in ('*.o','*.a'):
        for p in build.rglob(suffix):
            if p.is_file()and not p.is_symlink()and p.stat().st_size>=2_000_000:
                candidates.append((p,None,'regenerable-thirdparty-build-product'))
    candidates.sort(key=lambda x:x[0].stat().st_size,reverse=True)
    out.mkdir()
    report=dict(status='INCOMPLETE',sourceSHA256=sha(Path(__file__)),
        metadataReaderSHA256=sha(ROOT/'Scripts/compact_jsnow_saved_observations_v2.py'),
        startedUTC=datetime.now(timezone.utc).isoformat(),availableBefore=shutil.disk_usage(ROOT).free,
        targetFreeBytes=args.target_free_bytes,candidates=len(candidates),records=[],
        logicalBytesChanged=False,gameAccountOrSaveFilesSelected=False)
    def store():(out/'receipt.json').write_text(json.dumps(report,indent=2)+'\n')
    store();canonical={}
    try:
        for path,expected,kind in candidates:
            if path.is_symlink()or path.resolve()!=path:continue
            before=path.stat()
            if before.st_nlink!=1:continue
            digest=expected or sha(path);key=(digest,before.st_uid,before.st_gid,stat.S_IMODE(before.st_mode))
            if before.st_flags&stat.UF_COMPRESSED:
                canonical.setdefault(key,path);continue
            assert sha(path)==digest
            item=dict(path=str(path.relative_to(ROOT)),kind=kind,sha256=digest,
                logicalBytes=before.st_size,allocatedBefore=before.st_blocks*512,compressed=False)
            report['records'].append(item);store()
            temp=path.with_name(path.name+'.hallow-compressed');assert not temp.exists()
            try:
                prior=canonical.get(key)
                if prior:
                    assert sha(prior)==digest
                    subprocess.run(['cp','-pc',str(prior),str(temp)],check=True,timeout=180)
                    item['clonedCompressedCanonical']=str(prior.relative_to(ROOT))
                else:
                    subprocess.run(['ditto','--hfsCompression','--nocache',str(path),str(temp)],check=True,timeout=180)
                after=temp.stat()
                assert after.st_size==before.st_size and after.st_flags&stat.UF_COMPRESSED
                assert sha(temp)==digest==sha(path)
                assert(after.st_uid,after.st_gid,stat.S_IMODE(after.st_mode))==(before.st_uid,before.st_gid,stat.S_IMODE(before.st_mode))
                os.utime(temp,ns=(before.st_atime_ns,before.st_mtime_ns))
                os.replace(temp,path);assert sha(path)==digest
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
        report['freeSpaceTargetMet']=report['availableAfter']>=report['targetFreeBytes']
        store();print(json.dumps({k:report[k]for k in ('status','availableBefore','availableAfter','freeSpaceTargetMet')}),flush=True)


if __name__=='__main__':main()
