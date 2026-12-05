#!/usr/bin/env python3
"""Select the real Winlator Box64 ELF and its native dependency closure.

Reads an upstream APK; never installs Android software or executes its code.
Only regular AArch64 libraries selected by ELF dependencies enter the root.
"""
import argparse
import hashlib
import json
from pathlib import Path
import posixpath
import struct
import subprocess
import tarfile
import zipfile

def needed(binary):
    if binary[:6]!=b'\x7fELF\x02\x01' or struct.unpack_from('<H',binary,18)[0]!=183:
        raise RuntimeError('AArch64 ELF64 library required')
    off=struct.unpack_from('<Q',binary,32)[0];width,count=struct.unpack_from('<HH',binary,54)
    if width!=56 or count>128 or off+count*width>len(binary):raise RuntimeError('Invalid ELF program headers')
    headers=[struct.unpack_from('<IIQQQQQQ',binary,off+i*width) for i in range(count)]
    dynamic=next((h for h in headers if h[0]==2),None)
    if not dynamic:return []
    if dynamic[2]+dynamic[5]>len(binary):raise RuntimeError('Invalid dynamic table')
    entries=[struct.unpack_from('<QQ',binary,i) for i in range(dynamic[2],dynamic[2]+dynamic[5],16)]
    address=next((v for k,v in entries if k==5),None)
    if address is None:return []
    segment=next(h for h in headers if h[0]==1 and h[3]<=address<h[3]+h[5])
    start=segment[2]+address-segment[3];result=[]
    for key,value in entries:
        if key!=1:continue
        name=binary[start+value:].split(b'\0',1)[0].decode('ascii')
        if not name or '/' in name or len(name)>255:raise RuntimeError('Unexpected library dependency name')
        result.append(name)
    return result

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--apk',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--native-library',action='append',default=[])
    parser.add_argument('--include-wine-loader',action='store_true')
    args=parser.parse_args();out=args.output.resolve();out.mkdir(parents=True,exist_ok=False)
    with zipfile.ZipFile(args.apk) as apk:
        for name in ['assets/rootfs.tzst','assets/box64/box64-0.4.4.tzst']:
            target=out/Path(name).name
            with apk.open(name) as source,target.open('wb') as destination:
                import shutil;shutil.copyfileobj(source,destination)
    binary=subprocess.check_output(['tar','-xOf',str(out/'box64-0.4.4.tzst'),'./usr/local/bin/box64'])
    dependencies=needed(binary)
    libraries={};aliases={};extra={}
    wine_files={'opt/wine/bin/wine','opt/wine/bin/wineserver',
        'opt/wine/lib/wine/x86_64-unix/wine','opt/wine/lib/wine/x86_64-unix/ntdll.so',
        'usr/lib/x86_64-linux-gnu/libgcc_s.so.1'} if args.include_wine_loader else set()
    zstd=subprocess.Popen(['zstd','-d','-c',str(out/'rootfs.tzst')],stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    try:
        with tarfile.open(fileobj=zstd.stdout,mode='r|') as archive:
            for member in archive:
                name=posixpath.normpath(member.name)
                if name in wine_files:
                    if not member.isfile() or not 64<=member.size<=2*1024*1024:raise RuntimeError('Invalid Wine component')
                    data=archive.extractfile(member).read()
                    if data[:6]!=b'\x7fELF\x02\x01' or struct.unpack_from('<H',data,18)[0]!=62:raise RuntimeError('x86-64 Wine component required')
                    extra[name]=data;continue
                if posixpath.dirname(name) not in ('usr/lib','lib'):continue
                short=posixpath.basename(name)
                if member.issym() or member.islnk():aliases[short]=posixpath.basename(member.linkname)
                elif member.isfile() and 64<=member.size<=32*1024*1024:
                    stream=archive.extractfile(member)
                    if stream is None:continue
                    data=stream.read()
                    if data[:6]==b'\x7fELF\x02\x01' and struct.unpack_from('<H',data,18)[0]==183:libraries[short]=data
    finally:
        zstd.stdout.close();stderr=zstd.stderr.read();code=zstd.wait()
    if code:raise RuntimeError('Root archive decompression failed: '+stderr.decode(errors='replace'))
    root=out/'root';(root/'usr/lib').mkdir(parents=True);(root/'usr/local/bin').mkdir(parents=True)
    (root/'usr/local/bin/box64').write_bytes(binary);(root/'usr/local/bin/box64').chmod(0o755)
    if any('/' in n or not n or len(n)>255 for n in args.native_library):raise RuntimeError('Bare native library names required')
    selected=set();pending=dependencies+['ld-linux-aarch64.so.1']+args.native_library
    while pending:
        name=pending.pop()
        if name in selected:continue
        target=name;seen=set()
        while target in aliases and target not in libraries:
            if target in seen:raise RuntimeError('Cyclic library alias')
            seen.add(target);target=aliases[target]
        if target not in libraries:raise RuntimeError('Native dependency missing from APK: '+name)
        data=libraries[target];(root/'usr/lib'/name).write_bytes(data);selected.add(name)
        pending.extend(needed(data))
    (root/'lib').symlink_to('usr/lib')
    if set(extra)!=wine_files:raise RuntimeError('Wine loader files missing from APK')
    for name,data in extra.items():
        path=root/name;path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(data);path.chmod(0o755)
    sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
    report={'scope':'Selected unchanged native Winlator userland; not Android or game qualification',
        'apkSHA256':sha(args.apk),'box64Version':'0.4.4','nativeLibraries':sorted(selected),
        'files':{str(p.relative_to(root)):sha(p) for p in root.rglob('*') if p.is_file()},
        'wineLoaderIncluded':args.include_wine_loader,'gameBytesBundled':False,'codeExecuted':False}
    (out/'manifest.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({'libraries':sorted(selected),'rootBytes':sum(p.stat().st_size for p in root.rglob('*') if p.is_file())}))

if __name__=='__main__':main()
