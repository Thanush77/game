#!/usr/bin/env python3
"""Original x64 PRIVATE memory allocate/protect/execute/rewrite/free workload."""
import hashlib
import json
import struct
from pathlib import Path
from make_jit_free_module_fixtures import Code, image

ROOT = Path(__file__).resolve().parents[1]
SYMBOLS = ['VirtualAlloc', 'VirtualProtect', 'VirtualFree', 'FlushInstructionCache',
           'GetLastError', 'SetLastError', 'GetCurrentProcess']


def fixture():
    c = Code(0x1000)
    c.emit('53 48 83 ec 20')  # Preserve RBX; Win64 shadow space/alignment.
    failures = []
    def call(name): c.rip('ff 15', 0x3080+8*SYMBOLS.index(name))
    def boolean():
        c.emit('85 c0'); failures.append(c.jump('0f 84'))
    def value(expected):
        c.emit('3d'); c.bytes.extend(struct.pack('<I', expected)); failures.append(c.jump('0f 85'))
    def protect(new):
        c.emit('48 89 d9 ba 06 00 00 00 41 b8'); c.bytes.extend(struct.pack('<I', new))
        c.rip('4c 8d 0d', 0x2010); call('VirtualProtect'); boolean()
    def flush():
        call('GetCurrentProcess'); c.emit('48 89 c1 48 89 da 41 b8 06 00 00 00')
        call('FlushInstructionCache'); boolean()
    c.emit('b9 d2 04 00 00'); call('SetLastError')
    c.emit('31 c9 ba 00 10 00 00 41 b8 00 30 00 00 41 b9 04 00 00 00')
    call('VirtualAlloc'); c.emit('48 85 c0'); failures.append(c.jump('0f 84'))
    c.rip('48 89 05',0x2000); c.emit('48 89 c3 48 83 3b 00'); failures.append(c.jump('0f 85'))
    # mov eax,42; ret. These are guest DATA bytes, never host executable code.
    c.emit('48 b8 b8 2a 00 00 00 c3 00 00 48 89 03')
    protect(32); flush(); c.emit('ff d3'); value(42); c.rip('89 05',0x2008)
    protect(4); c.emit('c7 43 01 2b 00 00 00')
    protect(32); flush(); c.emit('ff d3'); value(43); c.rip('89 05',0x200c)
    c.emit('48 89 d9 ba 00 10 00 00 41 b8 00 40 00 00'); call('VirtualFree'); boolean()
    c.emit('48 89 d9 ba 00 10 00 00 41 b8 00 10 00 00 41 b9 04 00 00 00')
    call('VirtualAlloc'); c.emit('48 39 d8'); failures.append(c.jump('0f 85'))
    c.emit('48 83 3b 00'); failures.append(c.jump('0f 85'))
    c.rip('c7 05',0x2014,struct.pack('<I',1))
    c.emit('48 89 d9 31 d2 41 b8 00 80 00 00'); call('VirtualFree'); boolean()
    call('GetLastError'); value(1234)
    c.emit('31 c9 31 d2 41 b8 00 30 00 00 41 b9 04 00 00 00'); call('VirtualAlloc')
    c.emit('48 85 c0'); failures.append(c.jump('0f 85'))
    call('GetLastError'); value(87); c.rip('89 05',0x2018)
    c.emit('31 c0 48 83 c4 20 5b c3')
    for jump in failures: c.patch(jump)
    c.emit('b8 01 00 00 00 48 83 c4 20 5b c3')
    binary = bytearray(image('memory-main.exe',False,0x1000,None,[],[(0x1000,c.bytes)]))
    struct.pack_into('<II',binary,0x98+120,0x3000,40)
    struct.pack_into('<IIIII',binary,0xa00,0x3040,0,0,0x30c0,0x3080)
    library=b'kernel32.dll\0'; binary[0xac0:0xac0+len(library)]=library
    cursor=0x30e0
    for i,symbol in enumerate(SYMBOLS):
        text=b'\0\0'+symbol.encode()+b'\0'; raw=0xa00+cursor-0x3000
        binary[raw:raw+len(text)]=text
        struct.pack_into('<Q',binary,0xa40+i*8,cursor)
        struct.pack_into('<Q',binary,0xa80+i*8,cursor)
        cursor=(cursor+len(text)+1)&~1
    assert cursor<=0x3200
    return bytes(binary)


if __name__=='__main__':
    binary=fixture(); folder=ROOT/'PCGameRuntime/Fixtures/jit-free-memory'
    folder.mkdir(exist_ok=True); (folder/'memory-main.exe').write_bytes(binary)
    expected={'scope':'Original PRIVATE memory interpreter workload only','sha256':hashlib.sha256(binary).hexdigest(),
              'guestFunctionsReturned':[42,43],'recommitZeroValidated':True,'lastError':87,
              'imports':SYMBOLS,'gtaVTested':False,'hostExecutableAllocationRequested':False}
    (folder/'expected.json').write_text(json.dumps(expected,indent=2)+'\n')
    print(json.dumps(expected,indent=2))
