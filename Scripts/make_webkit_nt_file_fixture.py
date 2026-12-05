#!/usr/bin/env python3
"""Original AMD64 PE: open, sequential/explicit read, EOF and close via NTDLL.

Uses only our own test data; not a launcher or game-code modification.
"""
import struct
from make_jit_free_module_fixtures import Code, image


def fixture(create=False):
    frame=0x78 if create else 0x58
    c = Code(0x1000); c.emit('48 83 ec');c.bytes.append(frame)
    failures = []
    def require_zero():
        c.emit('85 c0'); failures.append(c.jump('0f 85'))
    def stack_value(offset, value):
        c.emit('48 c7 44 24'); c.bytes.append(offset); c.bytes.extend(struct.pack('<i', value))
    def stack_pointer(offset, rva):
        c.rip('48 8d 05', rva); c.emit('48 89 44 24'); c.bytes.append(offset)
    c.rip('48 8d 0d', 0x2000)  # PHANDLE
    c.emit('ba 01 00 10 00')   # FILE_READ_DATA | SYNCHRONIZE
    c.rip('4c 8d 05', 0x2080)  # OBJECT_ATTRIBUTES
    c.rip('4c 8d 0d', 0x2010)  # IO_STATUS_BLOCK
    if create:
        for offset,value in [(0x20,0),(0x28,0x80),(0x30,3),(0x38,1),(0x40,0x60),(0x48,0),(0x50,0)]:
            stack_value(offset,value)
    else:stack_value(0x20, 1); stack_value(0x28, 0x60)
    c.rip('ff 15', 0x3060); require_zero()
    for buffer, length, offset in [(0x2040, 4, None), (0x2050, 16, 0x2020), (0x2060, 4, None)]:
        c.rip('48 8b 0d', 0x2000); c.emit('31 d2 45 31 c0 45 31 c9')
        stack_pointer(0x20, 0x2010); stack_pointer(0x28, buffer)
        stack_value(0x30, length)
        if offset is None: stack_value(0x38, 0)
        else: stack_pointer(0x38, offset)
        stack_value(0x40, 0); c.rip('ff 15', 0x3068)
        if buffer != 0x2060: require_zero()
        else:
            c.rip('89 05', 0x2030); c.emit('3d 11 00 00 c0'); failures.append(c.jump('0f 85'))
    c.rip('48 8b 0d', 0x2000); c.rip('ff 15', 0x3070)
    end = len(c.bytes); c.emit('48 83 c4');c.bytes.append(frame);c.emit('c3')
    for branch in failures: c.patch(branch, end)
    data = bytearray(image('webkit-files.exe', False, 0x1000,
        ('ntdll.dll', ['NtCreateFile' if create else 'NtOpenFile', 'NtReadFile', 'NtClose']), [], [(0x1000, c.bytes)]))
    path = '\\??\\C:\\SAMPLE.BIN'.encode('utf-16le')
    struct.pack_into('<Q', data, 0x820, 4)
    data[0x840:0x870] = b'\xa5' * 0x30
    struct.pack_into('<I', data, 0x880, 48)
    struct.pack_into('<Q', data, 0x888, 0)
    struct.pack_into('<Q', data, 0x890, 0x1400020c0)
    struct.pack_into('<I', data, 0x898, 0x40) # OBJ_CASE_INSENSITIVE
    struct.pack_into('<QQ', data, 0x8a0, 0, 0)
    struct.pack_into('<HHIQ', data, 0x8c0, len(path), len(path), 0, 0x140002100)
    data[0x900:0x900 + len(path)] = path
    return bytes(data)
