#!/usr/bin/env python3
"""Original x64 program: real Wine NT memory exports and bounded NT call ABI."""
import hashlib
import json
import struct
from pathlib import Path
from make_jit_free_module_fixtures import Code, image

ROOT=Path(__file__).resolve().parents[1]


def fixture():
    c=Code(0x1000); c.emit('48 83 ec 38')
    failures=[]
    def require_zero():
        c.emit('85 c0'); failures.append(c.jump('0f 85'))
    def check_cell(rva,value):
        c.rip('48 83 3d',rva,bytes([value])); failures.append(c.jump('0f 85'))
    def allocate(process=-1):
        c.emit('48 c7 c1'); c.bytes.extend(struct.pack('<i',process))
        c.rip('48 8d 15',0x2000); c.emit('45 31 c0'); c.rip('4c 8d 0d',0x2008)
        c.emit('c7 44 24 20 00 30 00 00 c7 44 24 28 04 00 00 00'); c.rip('ff 15',0x3060)
    # NT calls must not overwrite the caller's Win32 LastError.
    c.emit('65 c7 04 25 68 00 00 00 7b 00 00 00')
    allocate(); require_zero()
    c.rip('48 8b 05',0x2000); c.emit('48 85 c0'); failures.append(c.jump('0f 84'))
    c.rip('81 3d',0x2008,struct.pack('<I',0x2000)); failures.append(c.jump('0f 85'))
    c.emit('48 b9 b8 2a 00 00 00 c3 90 90 48 89 08') # guest function returns 42
    c.rip('48 83 05',0x2000,b'\x0d'); c.rip('48 c7 05',0x2008,struct.pack('<I',8))
    c.emit('48 c7 c1 ff ff ff ff'); c.rip('48 8d 15',0x2000); c.rip('4c 8d 05',0x2008)
    c.emit('41 b9 20 00 00 00'); c.rip('48 8d 05',0x2010); c.emit('48 89 44 24 20')
    c.rip('ff 15',0x3068); require_zero()
    c.rip('83 3d',0x2010,b'\x04'); failures.append(c.jump('0f 85'))
    c.rip('81 3d',0x2008,struct.pack('<I',0x1000)); failures.append(c.jump('0f 85'))
    c.rip('ff 15',0x2000); c.rip('89 05',0x2018)
    c.emit('83 f8 2a'); failures.append(c.jump('0f 85'))
    c.rip('48 c7 05',0x2008,struct.pack('<I',0))
    c.emit('48 c7 c1 ff ff ff ff'); c.rip('48 8d 15',0x2000); c.rip('4c 8d 05',0x2008)
    c.emit('41 b9 00 80 00 00'); c.rip('ff 15',0x3070); require_zero()
    check_cell(0x2000,0); check_cell(0x2008,0)
    c.rip('48 c7 05',0x2008,struct.pack('<I',4096)); allocate(process=0)
    c.emit('3d 08 00 00 c0'); failures.append(c.jump('0f 85')); check_cell(0x2000,0)
    # Original local syscall ABI fixtures also exercise real native Wine clock gates.
    c.rip('48 8d 0d',0x2020); c.rip('48 8d 15',0x2028)
    c.rip('e8',0x1300); require_zero()
    c.rip('48 83 3d',0x2020,b'\x00'); failures.append(c.jump('0f 86'))
    c.rip('81 3d',0x2028,struct.pack('<I',10000000)); failures.append(c.jump('0f 85'))
    c.rip('48 8d 0d',0x2030); c.rip('e8',0x1340); require_zero()
    c.rip('48 83 3d',0x2030,b'\x00'); failures.append(c.jump('0f 86'))
    c.rip('e8',0x1380); c.emit('3d 02 00 00 c0'); failures.append(c.jump('0f 85'))
    c.emit('65 83 3c 25 68 00 00 00 7b'); failures.append(c.jump('0f 85'))
    c.emit('31 c0 48 83 c4 38 c3')
    for jump in failures: c.patch(jump)
    c.emit('b8 01 00 00 00 48 83 c4 38 c3')
    assert len(c.bytes)<0x300
    thunks=[]
    for rva,number in [(0x1300,0x31),(0x1340,0x5a),(0x1380,0xffff)]:
        thunk=bytes.fromhex('4c 8b d1 b8')+struct.pack('<I',number)+bytes.fromhex('ff 14 25 00 10 fe 7f c3')
        thunks.append((rva,thunk))
    data=bytearray(image('nt-memory-main.exe',False,0x1000,
        ('ntdll.dll',['NtAllocateVirtualMemory','NtProtectVirtualMemory','NtFreeVirtualMemory']),[],
        [(0x1000,c.bytes),*thunks]))
    struct.pack_into('<Q',data,0x808,0x1001)
    return bytes(data)


if __name__=='__main__':
    folder=ROOT/'PCGameRuntime/Fixtures/jit-free-wine-core'; folder.mkdir(exist_ok=True)
    binary=fixture(); (folder/'nt-memory-main.exe').write_bytes(binary)
    expected={'schemaVersion':1,'sha256':{'nt-memory-main.exe':hashlib.sha256(binary).hexdigest()},
        'ntSyscalls':7,'ntUnimplementedCalls':1,'counterCalls':1,'systemTimeCalls':1,'memoryAllocations':1,
        'memoryReleases':1,'returnValue':0,'guestFunctionReturn':42,'peakGuestReservedBytes':8192,
        'scope':'Real Wine NT memory exports plus original clock/unsupported NT ABI fixtures only',
        'fullWindowsProcessTested':False,'gtaVTested':False}
    (folder/'nt-memory-expected.json').write_text(json.dumps(expected,indent=2)+'\n')
    print(json.dumps(expected,indent=2))
