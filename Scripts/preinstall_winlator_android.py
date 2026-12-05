#!/usr/bin/env python3
"""Prepare a new diagnostic Android image with the original ordinary system APK.

No privileged-app placement, platform signing, game changes or host mounts.
The APK is hard-linked inside ext4; its bytes and original path are retained.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import zipfile
from prepare_android_system_disk import WINLATOR_SHA, sha

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base',type=Path,required=True)
    parser.add_argument('--apk',type=Path,required=True)
    parser.add_argument('--debugfs',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    base=args.base.resolve();out=args.output.resolve();apk=args.apk.resolve()
    old=json.loads((base/'manifest.json').read_text())
    if sha(apk)!=WINLATOR_SHA or sha(base/'system.img')!=old['systemImageSHA256']:
        raise RuntimeError('Original qualified Android image and Winlator APK required')
    out.mkdir(exist_ok=False,parents=True);image=out/'system.img'
    subprocess.run(['cp','-c',str(base/'system.img'),str(image)],check=True)
    stage=out/'native-libraries';stage.mkdir()
    directory='/system/app/HallowWinlator';package=directory+'/HallowWinlator.apk'
    commands=['mkdir '+directory,'mkdir '+directory+'/lib','mkdir '+directory+'/lib/arm64',
              'ln /hallow/Winlator.apk '+package,
              'set_inode_field /hallow/Winlator.apk links_count 2']
    files=[]
    with zipfile.ZipFile(apk) as archive:
        for info in archive.infolist():
            if not info.filename.startswith('lib/arm64-v8a/'):continue
            name=Path(info.filename).name
            if not re.fullmatch(r'[A-Za-z0-9_.+\-]+\.so',name):raise RuntimeError('Unexpected native library')
            data=archive.read(info);local=stage/name;local.write_bytes(data)
            target=directory+'/lib/arm64/'+name
            commands.extend(['write '+str(local)+' '+target,
                             'set_inode_field '+target+' mode 0100644',
                             'set_inode_field '+target+' uid 0',
                             'set_inode_field '+target+' gid 0'])
            files.append({'path':target,'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest()})
    if not files:raise RuntimeError('ARM64 native libraries missing')
    for target in [directory,directory+'/lib',directory+'/lib/arm64']:
        commands.extend(['set_inode_field '+target+' mode 040755',
                         'set_inode_field '+target+' uid 0','set_inode_field '+target+' gid 0'])
    script=out/'preinstall.commands';script.write_text('\n'.join(commands)+'\n')
    result=subprocess.run([str(args.debugfs.resolve()),'-w','-f',str(script),str(image)],capture_output=True,text=True,check=True)
    (out/'debugfs.log').write_text(result.stdout+result.stderr)
    if any(s in result.stderr for s in ['File not found','Command not found','Invalid','No space']):
        raise RuntimeError('ext4 image update failed; see debugfs.log')
    sys.path.insert(0,str(base.parent/'python-libs'))
    from dissect.extfs import ExtFS
    with image.open('rb') as stream:
        fs=ExtFS(stream)
        for target in ['/hallow/Winlator.apk',package]:
            with fs.get(target).open() as source:
                if hashlib.file_digest(source,'sha256').hexdigest()!=WINLATOR_SHA:
                    raise RuntimeError('APK byte seal changed')
        for file in files:
            node=fs.get(file['path'])
            with node.open() as source:
                if node.size!=file['bytes'] or hashlib.file_digest(source,'sha256').hexdigest()!=file['sha256']:
                    raise RuntimeError('Native library changed in image')
    check=subprocess.run([str(args.debugfs.resolve().parent/'e2fsck'),'-f','-n',str(image)],capture_output=True,text=True)
    (out/'filesystem-check.log').write_text(check.stdout+check.stderr)
    if check.returncode:raise RuntimeError('Prepared ext4 filesystem did not pass e2fsck')
    manifest={'baseSystemImageSHA256':old['systemImageSHA256'],'systemImageSHA256':sha(image),
              'systemBytes':image.stat().st_size,'winlatorAPK_SHA256':WINLATOR_SHA,
              'ordinarySystemAPK':package,'privilegedApp':False,'nativeLibraries':files,
              'sourceSHA256':sha(Path(__file__)),'filesystemCheckReturnCode':check.returncode,
              'androidFrameworkBooted':False,'winlatorProcessObserved':False,'gameplayQualified':False}
    (out/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
    shutil.rmtree(stage)
    print(json.dumps({'systemImage':str(image),'nativeLibraries':len(files),'APKBytesUnchanged':True,
                      'filesystemCheckPassed':True,'privilegedApp':False}))

if __name__=='__main__':main()
