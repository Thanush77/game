#!/usr/bin/env python3
"""Focused large-PE admission, corruption and exact image-embedding checks.

No game execution, GPU benchmark or phone operation. Compiler calls are serial.
"""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'jsnow/Compiler'))
from PreparePE import PE
from PEImageStorage import binary_image_storage


def fixture():
    raw=bytearray(0x610);raw[:2]=b'MZ';struct.pack_into('<I',raw,0x3c,0x80)
    raw[0x80:0x84]=b'PE\0\0';struct.pack_into('<HHIIIHH',raw,0x84,0x8664,2,0,0,0,240,0x22)
    optional=0x98
    struct.pack_into('<H',raw,optional,0x20b);struct.pack_into('<I',raw,optional+16,0x1000)
    struct.pack_into('<Q',raw,optional+24,0x140000000)
    struct.pack_into('<II',raw,optional+56,17*1024*1024,0x200)
    struct.pack_into('<I',raw,optional+108,16)
    for index,rva,size in [(1,0x2000,40),(3,0x20c0,12),(4,0x600,16),(5,0x2100,12)]:
        struct.pack_into('<II',raw,optional+112+index*8,rva,size)
    for index,rva,disk,flags in [(0,0x1000,0x200,0x60000020),(1,0x2000,0x400,0xc0000040)]:
        entry=optional+240+index*40
        struct.pack_into('<IIII',raw,entry+8,0x1000,rva,0x200,disk)
        struct.pack_into('<I',raw,entry+36,flags)
    raw[0x200]=0xc3
    struct.pack_into('<IIIII',raw,0x400,0x2084,0,0,0x2040,0x2064)
    raw[0x440:0x44d]=b'KERNEL32.dll\0'
    struct.pack_into('<Q',raw,0x464,0x20a0);struct.pack_into('<Q',raw,0x484,0x20a0)
    raw[0x4a2:0x4ae]=b'ExitProcess\0'
    struct.pack_into('<III',raw,0x4c0,0x1000,0x1001,0x20d0)
    raw[0x4d0]=0x21
    struct.pack_into('<III',raw,0x4d4,0x1000,0x1001,0x20e0);raw[0x4e0]=1
    struct.pack_into('<IIHH',raw,0x500,0x2000,12,0xa140,0)
    struct.pack_into('<Q',raw,0x540,0x140001000)
    struct.pack_into('<IHH',raw,0x600,16,0x200,2)
    raw[0x608:0x610]=b'testcert'
    return raw


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();out=args.output.resolve();out.mkdir(parents=True,exist_ok=False)
    receipt={'status':'INCOMPLETE','checks':[],'commands':[],'gameExecuted':False,'phoneUsed':False}
    tracked=['Tests/PreparedLargeImageChecks.py','jsnow/Compiler/PreparePE.py','jsnow/Compiler/PEImageStorage.py','jsnow/Compiler/PEMetadata.py','Scripts/build_jsnow_directx_game_ios.py']
    receipt['sourceSHA256']={name:hashlib.sha256((ROOT/name).read_bytes()).hexdigest() for name in tracked}
    for name in tracked:
        target=out/'sources'/name;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes((ROOT/name).read_bytes())
    def check(name,value):
        if not value:raise AssertionError(name)
        receipt['checks'].append(name)
    def rejects(name,raw):
        try:PE(raw,True,True)
        except ValueError:receipt['checks'].append(name)
        else:raise AssertionError(name)
    def run(command,name):
        command=list(map(str,command));receipt['commands'].append(command)
        result=subprocess.run(command,capture_output=True,text=True,timeout=90)
        (out/(name+'.log')).write_text(result.stdout+result.stderr)
        if result.returncode:raise RuntimeError(name+': '+result.stderr[-2000:])
        return result.stdout.strip()
    try:
        raw=fixture();pe=PE(raw,True,True)
        check('large image accepted with original bytes unchanged',len(pe.image)==17*1024*1024 and pe.raw==raw)
        check('unaligned IAT retained',pe.imports[0x2064]['name']=='ExitProcess')
        check('certificate retained without trust claim',pe.certificates[0]['fileOffset']==0x600 and not pe.certificates[0]['signatureVerified'])
        check('relocation code root retained',pe.relocations==[0x2140] and 0x1000 in pe.code_roots)
        changed=bytearray(raw);struct.pack_into('<Q',changed,0x484,0x2150)
        changed[0x552:0x5f3]=b'x'*160+b'\0'
        check('long decorated import name retained',len(PE(changed,True,True).imports[0x2064]['name'])==160)
        changed=bytearray(raw)
        struct.pack_into('<I',changed,0x98+240+40+36,0x60000040)
        rx=PE(changed,True,True)
        check('RX-section import data accepted without executable byte patching',rx.raw==changed)
        try:rx.read(0x2064,1,5)
        except ValueError:receipt['checks'].append('import data excluded from instruction decoding')
        else:raise AssertionError('IAT was executable')
        try:rx.read(0x2060,8,5)
        except ValueError:receipt['checks'].append('instruction overlapping import data rejected')
        else:raise AssertionError('IAT overlap was executable')
        try:PE(raw,True)
        except ValueError:receipt['checks'].append('default small-image limit retained')
        else:raise AssertionError('small-image limit')
        changed=bytearray(raw);struct.pack_into('<I',changed,0x98+56,129*1024*1024)
        rejects('large-image allocation cap',changed)
        changed=bytearray(raw);struct.pack_into('<I',changed,0x600,17)
        rejects('truncated certificate record',changed)
        changed=bytearray(raw);struct.pack_into('<I',changed,0x98+112+4*8,0x200)
        rejects('certificate overlapping original section',changed)
        changed=bytearray(raw);struct.pack_into('<I',changed,0x4dc,0x20d0)
        rejects('cyclic chained unwind',changed)
        changed=bytearray(raw);changed[0x4d0]=0x29
        rejects('chained unwind with exception handler flags',changed)
        changed=bytearray(raw);struct.pack_into('<Q',changed,0x484,(1<<63)|42)
        ordinal=PE(changed,True,True).imports[0x2064]
        check('ordinal identity retained as unresolved backend import',ordinal['ordinal']==42 and ordinal['name']=='#42' and ordinal['function']>=4096)
        struct.pack_into('<Q',changed,0x484,(1<<63)|(1<<40)|42)
        rejects('malformed ordinal reserved bits',changed)
        changed=bytearray(raw);struct.pack_into('<I',changed,0x98+112+8+4,60)
        struct.pack_into('<IIIII',changed,0x414,0x2084,0,0,0x2040,0x2068)
        rejects('overlapping unaligned import slots',changed)
        changed=bytearray(raw);struct.pack_into('<H',changed,0x50a,0xa144)
        rejects('overlapping unaligned relocations',changed)
        assembly,assets=binary_image_storage(out,pe.raw,pe.image)
        (out/'PreparedImage.S').write_text(assembly)
        check('binary assets contain exact original and image',all(hashlib.sha256((out/name).read_bytes()).hexdigest()==digest for name,digest in assets.items()))
        sdk=run(['xcrun','--sdk','iphoneos','--show-sdk-path'],'sdk')
        run(['xcrun','clang','-target','arm64-apple-ios18.0','-isysroot',sdk,'-Wall','-Wextra','-Werror','-Wa,-I'+str(out),'-c',out/'PreparedImage.S','-o',out/'image-ios.o'],'ios-image-compile')
        check('assembler emits actual iOS image symbols','_jn_prepared_image' in run(['xcrun','nm','-g',out/'image-ios.o'],'ios-image-symbols'))
        run(['xcrun','clang','-Wa,-I'+str(out),'-c',out/'PreparedImage.S','-o',out/'image-mac.o'],'mac-image-compile')
        # Link and inspect emitted arrays, not just the source assets. This
        # catches symbol/section/assembler-path mistakes in both image arrays.
        source='#include <stdint.h>\n#include <string.h>\n#include <stdio.h>\nextern const uint8_t jn_prepared_original[],jn_prepared_image[];\nint main(void){uint32_t size;memcpy(&size,jn_prepared_image+0x98+56,4);return size!=17825792 || memcmp(jn_prepared_original+0x608,"testcert",8) || jn_prepared_image[0x1000]!=0xc3 || jn_prepared_image[17825791]!=0;}\n'
        (out/'check.c').write_text(source)
        run(['xcrun','clang','-Wall','-Wextra','-Werror',out/'check.c',out/'image-mac.o','-o',out/'image-check'],'image-link')
        run([out/'image-check'],'emitted-image-check')
        receipt['binaryAssetSHA256']=assets
        receipt['status']='LARGE_PE_METADATA_AND_BINARY_EMBEDDING_CHECKED_NOT_GAMEPLAY'
    finally:
        (out/'receipt.json').write_text(json.dumps(receipt,indent=2)+'\n')
    print(receipt['status'])


if __name__=='__main__':main()
