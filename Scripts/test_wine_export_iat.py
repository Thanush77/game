#!/usr/bin/env python3
"""Test the original replacement helper. Parse PE data; never execute a DLL."""
import ctypes
import datetime
import hashlib
import json
from pathlib import Path
import struct
import subprocess

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "Reports/local/wine-export-iat"
HELPER = ROOT / "ThirdParty/Compat/arm64ec_x64_export_iat.c"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def mapped_pe(path):
    """Bounded static mapper for known build artifacts, not an executable loader."""
    raw = path.read_bytes()
    def r(fmt, offset):
        return struct.unpack_from("<" + fmt, raw, offset)[0]
    if raw[:2] != b"MZ":
        raise ValueError("Missing DOS header")
    pe = r("I", 0x3c)
    if raw[pe:pe+4] != b"PE\0\0" or r("H",pe+24) != 0x20b:
        raise ValueError("Not PE32+")
    optional = pe + 24
    image_size, header_size = r("I", optional+56), r("I", optional+60)
    if not 0 < header_size <= len(raw) or not header_size <= image_size <= 64*1024*1024:
        raise ValueError("Unexpected image size")
    image = bytearray(image_size)
    image[:header_size] = raw[:header_size]
    sections = pe + 24 + r("H",pe+20)
    for i in range(r("H",pe+6)):
        off = sections + 40*i
        virtual_size, address, size, offset = struct.unpack_from("<IIII",raw,off+8)
        if address > image_size or max(size,virtual_size) > image_size-address or offset+size > len(raw):
            raise ValueError("Section outside image/file")
        image[address:address+size] = raw[offset:offset+size]
    directories = [struct.unpack_from("<II",raw,optional+112+8*i)
                   for i in range(min(16,r("I",optional+108)))]
    return image, directories, r("Q",optional+24), r("H",pe+4)


def inspect_slots(path, classify):
    image, directories, base, machine = mapped_pe(path)
    def u32(off): return struct.unpack_from("<I",image,off)[0]
    def span(off, length):
        if off < 0 or off > len(image) or length > len(image)-off:
            raise ValueError("Metadata outside image")
    export, export_size = directories[0]
    load, load_size = directories[10]
    span(load,208)
    if load_size < 208 or u32(load) < 208:
        raise ValueError("Missing hybrid metadata")
    metadata = struct.unpack_from("<Q",image,load+200)[0] - base
    span(metadata,12)
    code_map, code_count = u32(metadata+4), u32(metadata+8)
    span(code_map,code_count*8)
    ranges = []
    for i in range(code_count):
        encoded, length = struct.unpack_from("<II",image,code_map+i*8)
        start, kind = encoded & ~3, encoded & 3
        span(start,length)
        ranges.append((start,start+length,kind))
    span(export,max(export_size,40))
    count, eat = u32(export+20), u32(export+28)
    span(eat,count*4)
    expected = set()
    for i in range(count):
        rva = u32(eat+i*4)
        if export <= rva < export+export_size:
            continue
        if not any(start <= rva and rva+6 <= end and kind == 2 for start,end,kind in ranges):
            continue
        if image[rva:rva+2] == b"\xff\x25":
            target = rva+6+struct.unpack_from("<i",image,rva+2)[0]
            span(target,8)
            expected.add(target)
    imports, import_size = directories[1]
    span(imports,import_size)
    slots = set()
    for desc in range(imports,imports+import_size-19,20):
        fields = struct.unpack_from("<5I",image,desc)
        if not any(fields): break
        slot = fields[4]
        while True:
            span(slot,8)
            if not struct.unpack_from("<Q",image,slot)[0]: break
            slots.add(slot)
            slot += 8
    # Some FF25 exports jump through private data pointers. Wine only calls
    # the helper for actual import slots; those other pointers aren't IATs.
    if not expected.intersection(slots) or not slots-expected:
        raise ValueError(f"{path.name}: fixture needs positive and negative IAT cases")
    buffer = (ctypes.c_ubyte * len(image)).from_buffer(image)
    selected = set()
    for slot in slots:
        actual = classify(buffer,len(image),slot,export,export_size,code_map,code_count)
        if actual != int(slot in expected):
            raise AssertionError(f"Wrong selection in {path.name}, slot {slot:#x}")
        if actual: selected.add(slot)
    return {"file":str(path.relative_to(ROOT)), "sha256":digest(path),
            "machine":hex(machine), "exports":count, "importSlotsChecked":len(slots),
            "x64ExportSlotsSelected":len(selected), "otherSlotsNotSelected":len(slots-selected),
            "exportedIndirectPointersOutsideIAT":len(expected-slots),
            "codeMapRanges":code_count, "executed":False}


def main():
    OUT.mkdir(parents=True,exist_ok=True)
    def run(args):
        return subprocess.check_output(args,cwd=ROOT,text=True,stderr=subprocess.STDOUT,timeout=120)
    flags = ["-std=c11","-Wall","-Wextra","-Werror"]
    test = ROOT / "Scripts/test_wine_export_iat.c"
    binary = OUT / "conformance"
    run(["clang",*flags,"-O1","-g","-fsanitize=address,undefined",str(test),"-o",str(binary)])
    result = run([str(binary)]).strip()
    wrapper = OUT / "wrapper.c"
    wrapper.write_text('#include "'+str(HELPER)+'"\n'
        'int classify(const void *p, size_t a, size_t b, size_t c, size_t d, size_t e, size_t f)\n'
        '{ return arm64ec_iat_slot_is_x64_export(p,a,b,c,d,e,f); }\n')
    library = OUT / "classifier.dylib"
    run(["clang",*flags,"-O2","-dynamiclib",str(wrapper),"-o",str(library)])
    dll = ctypes.CDLL(str(library))
    classify = dll.classify
    classify.argtypes = [ctypes.c_void_p]+[ctypes.c_size_t]*6
    classify.restype = ctypes.c_int
    files = ROOT / "ThirdParty/downloads/madeira/app/Madeira/arm64ec-windows"
    inspected = [inspect_slots(files/name,classify) for name in ["kernel32.dll","advapi32.dll","user32.dll"]]
    rebuilt = ROOT / "ThirdParty/downloads/madeira/wine/build-arm64ec/dlls/kernel32/arm64ec-windows/kernel32.dll"
    if rebuilt.exists():
        inspected.append(inspect_slots(rebuilt,classify))
    tc = ROOT / "ThirdParty/downloads/llvm-mingw-20260421-ucrt-macos-universal/bin"
    run([str(tc/"arm64ec-w64-mingw32-clang"),*flags,"-O2","-c",str(wrapper),"-o",str(OUT/"classifier-arm64ec.o")])
    report = {"checkedAtUTC":datetime.datetime.now(datetime.timezone.utc).isoformat(),
              "result":"HOST_TESTS_AND_ARM64EC_COMPILE_PASSED", "helperSHA256":digest(HELPER),
              "testSourceSHA256":digest(test),"sanitizers":["address","undefined"],
              "conformance":result,"staticDLLChecks":inspected,
              "windowsDLLsExecuted":False,"physicalIPhoneTested":False}
    (ROOT/"Reports/wine-export-iat.json").write_text(json.dumps(report,indent=2)+"\n")
    print(result)
    print(json.dumps(inspected,indent=2))


if __name__ == "__main__":
    main()
