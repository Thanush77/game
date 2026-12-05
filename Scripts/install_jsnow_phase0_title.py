#!/usr/bin/env python3
"""Fetch the exact free phase-0 source/content privately; execute no installer."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import tarfile
import zipfile

SOURCE_REVISION='67db338ff4d27fdbcead61d4e54938d758ae62cb'
SOURCE_HASH='57d42b71613c092303cf8be817ef3d84c867e3c7ec9d61f06bd890c26d4c15c2'
GAME_HASH='623e463b35811216244f9ba15e0c45abc1765288650b5e3d36a899b35e4bcf3d'


def sha(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for data in iter(lambda:f.read(1048576),b''):h.update(data)
    return h.hexdigest()


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    if a.output.is_symlink():raise ValueError('Private install directory must not be a symlink')
    out=a.output.resolve();out.mkdir(parents=True,exist_ok=True)
    packages=[('source.tar.gz','https://codeload.github.com/libretro/tyrquake/tar.gz/'+SOURCE_REVISION,SOURCE_HASH),
              ('librequake-full-v0.09-beta.zip','https://github.com/lavenderdotpet/LibreQuake/releases/download/v0.09-beta/full.zip',GAME_HASH)]
    for name,url,expected in packages:
        dest=out/name
        if dest.exists():
            if dest.is_symlink() or sha(dest)!=expected:raise ValueError('Existing archive differs; preserve it and use a fresh destination')
        else:
            temporary=dest.with_suffix(dest.suffix+'.download')
            if temporary.exists():raise ValueError('Partial download exists; inspect it before retrying')
            subprocess.run(['curl','--fail','--location','--proto','=https','--proto-redir','=https','--max-time','300','--output',str(temporary),url],check=True,timeout=310)
            if sha(temporary)!=expected:raise ValueError('Pinned archive checksum mismatch')
            temporary.rename(dest)
    source_root='tyrquake-'+SOURCE_REVISION;files={}
    def put(name,data):
        relative=Path(name)
        if not name or relative.is_absolute() or any(n in ('','.','..') for n in relative.parts):raise ValueError('Unsafe archive path')
        dest=out/relative
        for parent in [dest,*dest.parents]:
            if parent==out.parent:break
            if parent.is_symlink():raise ValueError('Symlink in private install')
        digest=hashlib.sha256(data).hexdigest()
        if dest.exists():
            if not dest.is_file() or sha(dest)!=digest:raise ValueError('Existing extracted input changed: '+name)
        else:
            dest.parent.mkdir(parents=True,exist_ok=True)
            with dest.open('xb') as f:f.write(data)
        files[str(relative)]=digest
    with tarfile.open(out/'source.tar.gz') as archive:
        members=archive.getmembers()
        if sum(m.size for m in members)>24*1024*1024:raise ValueError('Source expansion bound')
        for member in members:
            if member.isdir():continue
            if not member.isfile() or not member.name.startswith(source_root+'/'):raise ValueError('Source member contract')
            with archive.extractfile(member) as f:put(member.name,f.read())
    with zipfile.ZipFile(out/'librequake-full-v0.09-beta.zip') as archive:
        if sum(i.file_size for i in archive.infolist())>512*1024*1024:raise ValueError('Game expansion bound')
        for info in archive.infolist():
            if info.is_dir():continue
            if (info.external_attr>>16)&0o170000==0o120000 or not info.filename.startswith('full/'):raise ValueError('Game member contract')
            put('librequake-full-v0.09-beta/'+info.filename,archive.read(info))
    provenance={'version':1,'sourceRepository':'https://github.com/libretro/tyrquake','sourceRevision':SOURCE_REVISION,
                'gameRelease':'https://github.com/lavenderdotpet/LibreQuake/releases/tag/v0.09-beta',
                'packages':[{'name':n,'url':u,'sha256':h} for n,u,h in packages],
                'filesSHA256':files,'packageScriptsExecuted':False,'paidResourcesUsed':False,
                'phoneUsed':False,'gameExecuted':False,
                'licenses':'GPL-2.0-or-later engine/gameplay and retained dependency notices; LibreQuake BSD content with supplied exceptions/notices'}
    (out/'provenance.json').write_text(json.dumps(provenance,indent=2,sort_keys=True)+'\n')
    print(json.dumps({'status':'PINNED_PHASE0_SOURCE_AND_FREE_GAME_CONTENT_VERIFIED','files':len(files),'output':str(out)}))


if __name__=='__main__':main()
