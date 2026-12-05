#!/usr/bin/env python3
"""Original x64 workload calling three genuine Wine NTDLL exports.

The functions are linked to the supplied unmodified x64 Wine DLL by the
production loader. No game, protection, JIT or Windows startup claim.
"""
import hashlib
import json
import struct
from pathlib import Path
from make_jit_free_module_fixtures import Code, image

ROOT=Path(__file__).resolve().parents[1]


def fixture():
    code=Code(0x1000); code.emit('48 83 ec 28')
    failures=[]
    # RtlComputeCrc32(0, "123456789", 9).
    code.emit('31 c9'); code.rip('48 8d 15',0x2100)
    code.emit('41 b8 09 00 00 00'); code.rip('ff 15',0x3060)
    code.rip('89 05',0x2000); code.emit('3d 26 39 f4 cb')
    failures.append(code.jump('0f 85'))
    # RtlCompareMemory returns the prefix length before the differing byte.
    code.rip('48 8d 0d',0x2100); code.rip('48 8d 15',0x2110)
    code.emit('41 b8 09 00 00 00'); code.rip('ff 15',0x3068)
    code.rip('48 89 05',0x2008); code.emit('48 83 f8 04')
    failures.append(code.jump('0f 85'))
    # RtlInitUnicodeString: lengths are byte counts, Buffer references guest data.
    code.rip('48 8d 0d',0x2010); code.rip('48 8d 15',0x2120)
    code.rip('ff 15',0x3070)
    code.rip('81 3d',0x2010,struct.pack('<I',0x0010000e))
    failures.append(code.jump('0f 85'))
    code.rip('48 8d 15',0x2120); code.rip('48 39 15',0x2018)
    failures.append(code.jump('0f 85'))
    code.emit('31 c0 48 83 c4 28 c3')
    for jump in failures: code.patch(jump)
    code.emit('b8 01 00 00 00 48 83 c4 28 c3')
    data=bytearray(image('wine-core-main.exe',False,0x1000,
        ('ntdll.dll',['RtlComputeCrc32','RtlCompareMemory','RtlInitUnicodeString']),[],[(0x1000,code.bytes)]))
    data[0x900:0x909]=b'123456789'
    data[0x910:0x919]=b'1234X6789'
    text='Windows'.encode('utf-16le')+b'\0\0'
    data[0x920:0x920+len(text)]=text
    return bytes(data)


if __name__=='__main__':
    folder=ROOT/'PCGameRuntime/Fixtures/jit-free-wine-core'
    folder.mkdir(exist_ok=True)
    binary=fixture(); (folder/'wine-core-main.exe').write_bytes(binary)
    report={'schemaVersion':1,'scope':'Original x64 workload for genuine Wine NTDLL exports only',
        'sha256':{'wine-core-main.exe':hashlib.sha256(binary).hexdigest()},
        'expectedCRC32':0xcbf43926,'expectedMatchingBytes':4,'expectedUnicodeLength':14,
        'expectedUnicodeMaximumLength':16,'returnValue':0,'fullWineProcessTested':False,'gtaVTested':False}
    (folder/'expected.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report,indent=2))
