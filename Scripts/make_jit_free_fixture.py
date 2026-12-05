#!/usr/bin/env python3
"""Original x64 PE for the bounded interpreter-to-native-Wine clock bridge.

Calls NTDLL clock functions four times and returns NTSTATUS. No game code,
licensing code, launcher, executable host allocation or Windows SDK is used.
"""
import hashlib
import json
import struct
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def fixture():
    data = bytearray(0xA00)
    def u16(o, v): struct.pack_into('<H', data, o, v)
    def u32(o, v): struct.pack_into('<I', data, o, v)
    def u64(o, v): struct.pack_into('<Q', data, o, v)
    data[:2] = b'MZ'
    u32(0x3C, 0x80)
    data[0x80:0x84] = b'PE\0\0'
    struct.pack_into('<HHIIIHH', data, 0x84, 0x8664, 3, 0, 0, 0, 240, 0x0023)
    o = 0x98
    u16(o, 0x20B)
    u32(o+4, 0x200); u32(o+8, 0x400)
    u32(o+16, 0x1000); u32(o+20, 0x1000); u64(o+24, 0x140000000)
    u32(o+32, 0x1000); u32(o+36, 0x200)
    u16(o+40, 6); u16(o+48, 6)
    u32(o+56, 0x4000); u32(o+60, 0x400); u16(o+68, 3)
    u64(o+72, 0x100000); u64(o+80, 0x1000)
    u64(o+88, 0x100000); u64(o+96, 0x1000); u32(o+108, 16)
    u32(o+120, 0x3000); u32(o+124, 40)
    u32(o+112+12*8, 0x3060); u32(o+116+12*8, 24)
    for i, (name, rva, raw, flags) in enumerate([
        (b'.text', 0x1000, 0x400, 0x60000020),
        (b'.data', 0x2000, 0x600, 0xC0000040),
        (b'.idata', 0x3000, 0x800, 0xC0000040),
    ]):
        struct.pack_into('<8sIIIIIIHHI', data, o+240+i*40,
                         name, 0x200, rva, 0x200, raw, 0, 0, 0, 0, flags)
    struct.pack_into('<IIIII', data, 0x800, 0x3040, 0, 0, 0x3090, 0x3060)
    data[0x890:0x89A] = b'ntdll.dll\0'
    for i, (name, rva) in enumerate([
        ('NtQueryPerformanceCounter', 0x30B0), ('NtQuerySystemTime', 0x30E0)
    ]):
        u64(0x840+i*8, rva); u64(0x860+i*8, rva)
        encoded = b'\0\0'+name.encode()+b'\0'
        start = 0x800+rva-0x3000
        data[start:start+len(encoded)] = encoded
    code = bytearray()
    failures = []
    def emit(h): code.extend(bytes.fromhex(h))
    def rip(h, target):
        emit(h)
        code.extend(struct.pack('<i', target-(0x1000+len(code)+4)))
    def check_status():
        emit('85 c0 0f 85')  # test eax,eax; jne return
        failures.append(len(code)); code.extend(b'\0'*4)
    emit('48 83 ec 28')  # Win64 shadow space and alignment
    rip('48 8d 0d', 0x2000)
    rip('48 8d 15', 0x2008)
    rip('ff 15', 0x3060)
    check_status()
    rip('48 8d 0d', 0x2018)
    rip('ff 15', 0x3068)
    check_status()
    rip('48 8d 0d', 0x2010)
    emit('31 d2')  # optional frequency = NULL
    rip('ff 15', 0x3060)
    check_status()
    rip('48 8d 0d', 0x2020)
    rip('ff 15', 0x3068)
    end = len(code)
    emit('48 83 c4 28 c3')
    for offset in failures: struct.pack_into('<i', code, offset, end-(offset+4))
    data[0x400:0x400+len(code)] = code
    return bytes(data)


if __name__ == '__main__':
    binary = fixture()
    folder = ROOT/'PCGameRuntime/Fixtures'
    folder.mkdir(exist_ok=True)
    (folder/'jit-free-clocks-x64.exe').write_bytes(binary)
    report = {'schemaVersion': 1, 'sha256': hashlib.sha256(binary).hexdigest(),
              'scope': 'Original NT clock calls only; no full Windows runtime or game',
              'imageBase': 0x140000000, 'entryRVA': 0x1000,
              'imports': {'NtQueryPerformanceCounter': 0x3060, 'NtQuerySystemTime': 0x3068},
              'resultRVA': 0x2000, 'resultBytes': 40, 'counterCalls': 2, 'systemTimeCalls': 2}
    (folder/'jit-free-clocks-x64.expected.json').write_text(json.dumps(report, indent=2)+'\n')
    print(json.dumps(report, indent=2))
