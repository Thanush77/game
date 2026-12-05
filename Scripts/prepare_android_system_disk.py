#!/usr/bin/env python3
"""Prepare an owned Android guest disk from pinned Redroid and Winlator data.

Only the new guest image is written. No host mounts, root privileges, game
patches, credential access or network connections are used by this script.
"""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import subprocess
import tarfile
import shutil
import collections

ROOT = Path(__file__).resolve().parents[1]
REDROID_SHA = '4fb8aea32c9d378f7832bcd29c3853125ac6a30d293da87f2abc0d87bf0017c8'
WINLATOR_SHA = 'ea5c81bf0e5b90a6b9ccb8007121ab6738c8646a5a60b341ce0ac2b33f1d100a'


def sha(path):
    with path.open('rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()


def repair_case_collisions(layer, image, debugfs, out):
    # Default macOS volumes fold case; ext4 does not. Restore every spelling
    # directly in the guest filesystem, including the original file bytes.
    groups=collections.defaultdict(set)
    with tarfile.open(layer,mode='r|gz') as src:
        for m in src:groups[m.name.casefold()].add(m.name)
    names={n for values in groups.values() if len(values)>1 for n in values}
    restored=[]
    with tarfile.open(layer,mode='r|gz') as src:
        for i,m in enumerate(src):
            if m.name not in names:continue
            if not m.isfile():raise RuntimeError('Non-file case collision needs a case-sensitive importer')
            temporary=out/f'case-repair-{i}'
            with temporary.open('wb') as f:shutil.copyfileobj(src.extractfile(m),f)
            path='"/'+m.name.replace('\\','\\\\').replace('"','\\"')+'"'
            stat=subprocess.run([str(debugfs),'-R','stat '+path,str(image)],capture_output=True,text=True,check=True)
            commands=[]
            if 'File not found' not in stat.stderr:commands.append('rm '+path)
            commands.extend(['write '+str(temporary)+' '+path,
                             f'set_inode_field {path} mode {0o100000|m.mode:#o}',
                             f'set_inode_field {path} uid {m.uid}',f'set_inode_field {path} gid {m.gid}'])
            batch=out/'case-repair.commands';batch.write_text('\n'.join(commands)+'\n')
            r=subprocess.run([str(debugfs),'-w','-f',str(batch),str(image)],capture_output=True,text=True,check=True)
            if any(s in r.stderr for s in ['File not found','Command not found','Invalid']):raise RuntimeError(r.stderr)
            restored.append({'path':m.name,'sha256':sha(temporary)});temporary.unlink()
    return restored


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--layer',type=Path,required=True)
    p.add_argument('--apk',type=Path,required=True)
    p.add_argument('--mke2fs',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True)
    a=p.parse_args()
    if sha(a.layer)!=REDROID_SHA or sha(a.apk)!=WINLATOR_SHA:
        raise RuntimeError('Exact pinned ARM64 Android layer and official Winlator11.2 APK required')
    out=a.output.resolve();out.mkdir(parents=True,exist_ok=False)
    system=out/'system.img';data=out/'data.img'
    # Fixed, sparse guest block devices. Native system disks are never opened.
    with system.open('wb') as f:f.truncate(2304*1024*1024)
    with data.open('wb') as f:f.truncate(2048*1024*1024)
    env=os.environ.copy();config=out/'mke2fs.conf'
    config.write_text('[defaults]\nbase_features = sparse_super,large_file,filetype,resize_inode,dir_index,ext_attr\nblocksize = 4096\ninode_size = 256\ninode_ratio = 16384\n[fs_types]\next4 = {\nfeatures = has_journal,extent,huge_file,flex_bg,uninit_bg,dir_nlink,extra_isize\n}\n')
    env['MKE2FS_CONFIG']=str(config)
    stage=out/'staging';stage.mkdir()
    ownership=[];dir_modes=[]
    # mke2fs's macOS bottle has no tar importer. Extract only into this new,
    # owned staging directory; never traverse an archive-provided symlink.
    def target(name):
        rel=PurePosixPath(name)
        if rel.is_absolute() or '..' in rel.parts or '\n' in name or '\r' in name:
            raise RuntimeError('Unsafe image member')
        path=stage.joinpath(*rel.parts)
        if not path.parent.resolve().is_relative_to(stage.resolve()):
            raise RuntimeError('Image member traverses a symlink')
        return path
    with tarfile.open(a.layer,mode='r|gz') as src:
        for m in src:
            path=target(m.name);path.parent.mkdir(parents=True,exist_ok=True)
            if m.isdir():path.mkdir(exist_ok=True);dir_modes.append((path,m.mode))
            elif m.isfile():
                # Docker layers can repeat a regular pathname. Replace its
                # directory entry rather than following links or truncating
                # another guest hard link's contents.
                if os.path.lexists(path):path.unlink()
                with path.open('xb') as dst:shutil.copyfileobj(src.extractfile(m),dst)
                path.chmod(m.mode)
            elif m.issym():path.symlink_to(m.linkname)
            elif m.islnk():os.link(target(m.linkname),path)
            else:raise RuntimeError('Unsupported Android image entry: '+m.name)
            ownership.append((m.name,m.uid,m.gid))
    hallow=stage/'hallow';hallow.mkdir()
    shutil.copyfile(ROOT/'Tests/Fixtures/AndroidWinlatorReport.sh',hallow/'boot-report.sh')
    (hallow/'boot-report.sh').chmod(0o755)
    shutil.copyfile(a.apk,hallow/'Winlator.apk')
    rc=stage/'system/etc/init/hallow.rc'
    rc.write_text('service hallow-status /system/bin/sh /hallow/boot-report.sh\n    user root\n    group root\n    seclabel u:r:su:s0\n    oneshot\n    disabled\n\non property:sys.boot_completed=1\n    start hallow-status\n')
    added=['hallow','hallow/boot-report.sh','hallow/Winlator.apk','system/etc/init/hallow.rc']
    ownership.extend((n,0,0) for n in added)
    for path,mode in reversed(dir_modes):path.chmod(mode)
    command=[str(a.mke2fs.resolve()),'-q','-F','-t','ext4','-b','4096','-E','root_owner=0:0,lazy_itable_init=1,lazy_journal_init=1','-d',str(stage),str(system)]
    with (out/'prepare.log').open('wb') as log:
        subprocess.run(command,stdout=log,stderr=subprocess.STDOUT,env=env,check=True)
        # Restore guest ownership in the image with libext2fs, not host chown.
        def quote(s):return '"/'+s.replace('\\','\\\\').replace('"','\\"')+'"'
        commands=out/'guest-ownership.commands'
        commands.write_text(''.join(f'set_inode_field {quote(n)} uid {uid}\nset_inode_field {quote(n)} gid {gid}\n' for n,uid,gid in ownership))
        debugfs=a.mke2fs.resolve().parent/'debugfs'
        subprocess.run([str(debugfs),'-w','-f',str(commands),str(system)],stdout=log,stderr=subprocess.STDOUT,check=True)
        subprocess.run([str(a.mke2fs.resolve()),'-q','-F','-t','ext4','-b','4096','-E',
                        'root_owner=0:0,lazy_itable_init=1,lazy_journal_init=1',str(data)],
                       env=env,stdout=log,stderr=subprocess.STDOUT,check=True)
    shutil.rmtree(stage)
    repaired=repair_case_collisions(a.layer,system,a.mke2fs.resolve().parent/'debugfs',out)
    manifest={'redroidLayerSHA256':REDROID_SHA,'winlatorAPK_SHA256':WINLATOR_SHA,
              'systemImageSHA256':sha(system),'dataImageSHA256':sha(data),'added':added,
              'command':command,'systemBytes':system.stat().st_size,'dataBytes':data.stat().st_size,
              'sourceSHA256':{str(f.relative_to(ROOT)):sha(f) for f in [Path(__file__).resolve(),ROOT/'Tests/Fixtures/AndroidWinlatorReport.sh']},
              'caseSensitiveRepairs':repaired,
              'androidFrameworkBooted':False,'winlatorAppExecuted':False,'gameplayQualified':False}
    (out/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
    print(json.dumps({'output':str(out),'systemBytes':manifest['systemBytes'],'dataBytes':manifest['dataBytes']}))


if __name__=='__main__':main()
