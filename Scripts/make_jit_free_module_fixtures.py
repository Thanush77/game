#!/usr/bin/env python3
"""Original x64 EXE + DLLs: forwarded name/ordinal/data exports and NT clock."""
import hashlib
import json
import struct
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = 0x140000000


class Code:
    def __init__(self, rva):
        self.rva = rva
        self.bytes = bytearray()
        self.jumps = []

    def emit(self, text):
        self.bytes.extend(bytes.fromhex(text))

    def rip(self, text, target, immediate=b''):
        self.emit(text)
        self.bytes.extend(struct.pack('<i', target-(self.rva+len(self.bytes)+4+len(immediate))))
        self.bytes.extend(immediate)

    def jump(self, text):
        self.emit(text)
        position = len(self.bytes)
        self.bytes.extend(b'\0'*4)
        return position

    def patch(self, position, target=None):
        target = len(self.bytes) if target is None else target
        struct.pack_into('<i', self.bytes, position, target-(position+4))


def image(name, dll, entry, imports, exports, code):
    data = bytearray(0x1200)
    def u16(offset, value): struct.pack_into('<H', data, offset, value)
    def u32(offset, value): struct.pack_into('<I', data, offset, value)
    def u64(offset, value): struct.pack_into('<Q', data, offset, value)
    data[:2] = b'MZ'; u32(0x3c, 0x80); data[0x80:0x84] = b'PE\0\0'
    struct.pack_into('<HHIIIHH', data, 0x84, 0x8664, 5, 0, 0, 0, 240, 0x2022 if dll else 0x22)
    o = 0x98
    u16(o, 0x20b); u32(o+4, 0x400); u32(o+8, 0xa00)
    u32(o+16, entry); u32(o+20, 0x1000); u64(o+24, BASE)
    u32(o+32, 0x1000); u32(o+36, 0x200); u16(o+40, 6); u16(o+48, 6)
    u32(o+56, 0x6000); u32(o+60, 0x400); u16(o+68, 3)
    u64(o+72, 0x100000); u64(o+80, 0x1000); u64(o+88, 0x100000); u64(o+96, 0x1000)
    u32(o+108, 16); u32(o+112+5*8, 0x5000); u32(o+116+5*8, 12)
    for i, (section, rva, size, raw, flags) in enumerate([
        (b'.text', 0x1000, 0x400, 0x400, 0x60000020),
        (b'.data', 0x2000, 0x200, 0x800, 0xc0000040),
        (b'.idata', 0x3000, 0x200, 0xa00, 0xc0000040),
        (b'.edata', 0x4000, 0x400, 0xc00, 0x40000040),
        (b'.reloc', 0x5000, 0x200, 0x1000, 0x42000040),
    ]):
        struct.pack_into('<8sIIIIIIHHI', data, o+240+i*40, section, size, rva, size, raw, 0, 0, 0, 0, flags)
    if imports:
        library, symbols = imports
        assert len(symbols) <= 3
        u32(o+120, 0x3000); u32(o+124, 40)
        struct.pack_into('<IIIII', data, 0xa00, 0x3040, 0, 0, 0x3090, 0x3060)
        lib = library.encode()+b'\0'; data[0xa90:0xa90+len(lib)] = lib
        cursor = 0x30b0
        for i, symbol in enumerate(symbols):
            if isinstance(symbol, int): thunk = (1 << 63) | symbol
            else:
                thunk = cursor; text = b'\0\0'+symbol.encode()+b'\0'
                raw = 0xa00+cursor-0x3000; data[raw:raw+len(text)] = text
                cursor = (cursor+len(text)+1)&~1
            u64(0xa40+i*8, thunk); u64(0xa60+i*8, thunk)
        assert cursor <= 0x3200
    if exports:
        ordinal_base = min(ordinal for ordinal, _, _ in exports)
        count = max(ordinal for ordinal, _, _ in exports)-ordinal_base+1
        names = sorted((alias, ordinal-ordinal_base) for ordinal, aliases, _ in exports for alias in aliases)
        assert count <= 4 and len(names) <= 8
        u32(o+112, 0x4000); u32(o+116, 0x300)
        struct.pack_into('<IIHHIIIIIII', data, 0xc00, 0, 0, 0, 0, 0x4080, ordinal_base,
                         count, len(names), 0x40a0, 0x40b0, 0x40d0)
        text = name.encode()+b'\0'; data[0xc80:0xc80+len(text)] = text
        cursor = 0x40e0
        def string(text):
            nonlocal cursor
            address = cursor; text = text.encode()+b'\0'
            raw = 0xc00+cursor-0x4000; data[raw:raw+len(text)] = text; cursor += len(text)
            return address
        for ordinal, _, target in exports:
            u32(0xca0+(ordinal-ordinal_base)*4, string(target) if isinstance(target, str) else target)
        for i, (alias, index) in enumerate(names):
            u32(0xcb0+i*4, string(alias)); u16(0xcd0+i*2, index)
        assert cursor < 0x4300
    for rva, instructions in code:
        raw = 0x400+rva-0x1000
        assert 0x400 <= raw and raw+len(instructions) <= 0x800
        data[raw:raw+len(instructions)] = instructions
    u64(0x880, BASE+0x2000)
    struct.pack_into('<IIHH', data, 0x1000, 0x2000, 12, 0xa080, 0)
    return bytes(data)


def fixtures():
    entry = Code(0x1000); entry.emit('48 83 ec 28')
    failures = []
    for a, b, iat in [(20, 22, 0x3060), (7, 35, 0x3068)]:
        entry.emit('b9'); entry.bytes.extend(struct.pack('<I', a))
        entry.emit('ba'); entry.bytes.extend(struct.pack('<I', b))
        entry.rip('ff 15', iat); entry.emit('83 f8 2a'); failures.append(entry.jump('0f 85'))
    entry.rip('48 8b 05', 0x3070); entry.emit('83 38 01'); failures.append(entry.jump('0f 85'))
    entry.emit('31 c0 48 83 c4 28 c3')
    for jump in failures: entry.patch(jump)
    entry.emit('b8 01 00 00 00 48 83 c4 28 c3')
    main = image('module-main.exe', False, 0x1000,
                 ('forward.dll', ['ViaName', 'ViaOrdinal', 'SharedState']), [], [(0x1000, entry.bytes)])
    forward = image('forward.dll', True, 0, None, [
        (100, ['ViaName'], 'math.Add'), (101, ['ViaOrdinal'], 'math.#7'),
        (102, ['SharedState'], 'math.#8')], [])
    dll = Code(0x1000)
    dll.emit('83 fa 01'); attach = dll.jump('0f 84')
    dll.emit('83 fa 00'); detach = dll.jump('0f 84')
    dll.emit('b8 01 00 00 00 c3')
    dll.patch(attach); dll.rip('c7 05', 0x2000, struct.pack('<I', 1)); dll.rip('ff 05', 0x2004)
    dll.emit('b8 01 00 00 00 c3')
    dll.patch(detach); dll.rip('c7 05', 0x2000, struct.pack('<I', 0)); dll.rip('ff 05', 0x2008)
    dll.emit('b8 01 00 00 00 c3')
    add = Code(0x1100); add.emit('48 83 ec 28 8d 04 11'); add.rip('89 05', 0x200c)
    add.rip('48 8d 0d', 0x2010); add.emit('31 d2'); add.rip('ff 15', 0x3060)
    add.emit('85 c0'); bad = add.jump('0f 85')
    add.rip('83 3d', 0x2000, b'\x01'); uninitialized = add.jump('0f 85')
    add.rip('8b 05', 0x200c); add.emit('48 83 c4 28 c3')
    add.patch(bad); add.patch(uninitialized); add.emit('b8 ff ff ff ff 48 83 c4 28 c3')
    math = image('math.dll', True, 0x1000, ('ntdll.dll', ['NtQueryPerformanceCounter']),
                 [(7, ['Add', 'Sum'], 0x1100), (8, ['SharedState'], 0x2000)],
                 [(0x1000, dll.bytes), (0x1100, add.bytes)])
    return {'module-main.exe': main, 'forward.dll': forward, 'math.dll': math}


if __name__ == '__main__':
    folder = ROOT/'PCGameRuntime/Fixtures/jit-free-modules'
    folder.mkdir(exist_ok=True)
    files = fixtures()
    for name, binary in files.items(): (folder/name).write_bytes(binary)
    expected = {'schemaVersion': 1, 'scope': 'Original three-module x64 interpreter workload only',
                'sha256': {name: hashlib.sha256(binary).hexdigest() for name, binary in files.items()},
                'moduleOrder': ['math.dll', 'forward.dll', 'module-main.exe'], 'counterCalls': 2,
                'dllAttachCalls': 1, 'dllDetachCalls': 1, 'mainReturnValue': 0, 'gtaVTested': False}
    (folder/'expected.json').write_text(json.dumps(expected, indent=2)+'\n')
    print(json.dumps(expected, indent=2))
