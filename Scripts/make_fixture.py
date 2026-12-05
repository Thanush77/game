#!/usr/bin/env python3
"""Original, redistribution-safe PE32+ console fixture; no Microsoft or game code.

All instructions below are hand-authored x86-64. The fixture computes 6*7,
writes a console message through KERNEL32, then ExitProcess(result != 42).
This is an executable producer, not an x86 interpreter or Windows runtime.
"""
import json
import struct
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEST = ROOT / "PCGameRuntime/Fixtures"
DEST.mkdir(parents=True, exist_ok=True)
data = bytearray(0xA00)
def u16(o, v): struct.pack_into("<H", data, o, v)
def u32(o, v): struct.pack_into("<I", data, o, v)
def u64(o, v): struct.pack_into("<Q", data, o, v)
data[:2] = b"MZ"; u32(0x3C, 0x80); data[0x80:0x84] = b"PE\0\0"
struct.pack_into("<HHIIIHH", data, 0x84, 0x8664, 3, 0, 0, 0, 240, 0x0023)
o = 0x98
u16(o, 0x20B); data[o + 2] = 14
u32(o + 4, 0x200); u32(o + 8, 0x400)
u32(o + 16, 0x1000); u32(o + 20, 0x1000); u64(o + 24, 0x140000000)
u32(o + 32, 0x1000); u32(o + 36, 0x200)
u16(o + 40, 6); u16(o + 48, 6)
u32(o + 56, 0x4000); u32(o + 60, 0x400); u16(o + 68, 3); u16(o + 70, 0x0100)
u64(o + 72, 0x100000); u64(o + 80, 0x1000); u64(o + 88, 0x100000); u64(o + 96, 0x1000)
u32(o + 108, 16)
u32(o + 112 + 8, 0x3000); u32(o + 116 + 8, 40)
u32(o + 112 + 12 * 8, 0x3060); u32(o + 116 + 12 * 8, 32)
for i, (name, rva, raw, flags) in enumerate([
    (b".text", 0x1000, 0x400, 0x60000020),
    (b".data", 0x2000, 0x600, 0xC0000040),
    (b".idata", 0x3000, 0x800, 0xC0000040),
]):
    struct.pack_into("<8sIIIIIIHHI", data, o + 240 + i * 40, name, 0x200, rva, 0x200, raw, 0, 0, 0, 0, flags)
message = b"PCGameRuntime x64 guest: 42\n"
data[0x600:0x600 + len(message)] = message
# Import descriptor, lookup table, IAT and IMAGE_IMPORT_BY_NAME entries.
struct.pack_into("<IIIII", data, 0x800, 0x3040, 0, 0, 0x3090, 0x3060)
data[0x890:0x89D] = b"KERNEL32.dll\0"
for i, (symbol, rva) in enumerate([("GetStdHandle", 0x30B0), ("WriteFile", 0x30D0), ("ExitProcess", 0x30F0)]):
    u64(0x840 + i * 8, rva); u64(0x860 + i * 8, rva)
    start = 0x800 + rva - 0x3000
    encoded = b"\0\0" + symbol.encode() + b"\0"
    data[start:start + len(encoded)] = encoded
code = bytearray()
def emit(hex_bytes): code.extend(bytes.fromhex(hex_bytes))
def rip(prefix, target):
    emit(prefix); code.extend(struct.pack("<i", target - (0x1000 + len(code) + 4)))
emit("48 83 ec 38")        # sub rsp, 56 (shadow space, fifth arg, stack alignment)
emit("31 db b9 06 00 00 00") # xor ebx, ebx; mov ecx, 6
loop = len(code)
emit("83 c3 07 ff c9")     # add ebx, 7; dec ecx
emit("75"); code.append((loop - (len(code) + 1)) & 255)
rip("89 1d", 0x2080)      # store computed result
emit("b9 f5 ff ff ff")     # STD_OUTPUT_HANDLE
rip("ff 15", 0x3060)      # GetStdHandle
emit("48 89 c1")          # rcx = handle
rip("48 8d 15", 0x2000)  # message
emit("41 b8"); code.extend(struct.pack("<I", len(message)))
rip("4c 8d 0d", 0x2084)  # bytes written
emit("48 c7 44 24 20 00 00 00 00")
rip("ff 15", 0x3068)      # WriteFile
emit("31 c9 83 fb 2a 0f 95 c1") # ecx = (ebx != 42)
rip("ff 15", 0x3070)      # ExitProcess
emit("0f 0b")             # unreachable UD2
data[0x400:0x400 + len(code)] = code
(DEST / "hello-x64.exe").write_bytes(data)
(DEST / "hello-x64.expected.json").write_text(json.dumps({
    "stdout": message.decode(), "exitCode": 0, "resultRVA": 0x2080, "result": 42,
    "writtenRVA": 0x2084, "messageBytes": len(message), "instructionBytes": len(code)
}, indent=2) + "\n")
print(f"Generated {len(data)}-byte Windows PE32+ executable")
