#!/usr/bin/env python3
"""Execute the repository's original PE32+ console fixture using Unicorn.

No guest host-file access, network, process creation or unknown API stubs.
Only the exact three KERNEL32 imports used by the test are permitted.
"""
import base64
import hashlib
import json
import platform
import struct
import subprocess
import sys
import time
from pathlib import Path
import unicorn
from unicorn import Uc, UC_ARCH_X86, UC_MODE_64, UC_HOOK_CODE, UC_PROT_READ, UC_PROT_WRITE, UC_PROT_EXEC
from unicorn.x86_const import UC_X86_REG_RSP, UC_X86_REG_RIP, UC_X86_REG_RCX, UC_X86_REG_RDX, UC_X86_REG_R8, UC_X86_REG_R9, UC_X86_REG_RAX

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "PCGameRuntime/Fixtures/hello-x64.exe"
expected = json.loads(FIXTURE.with_suffix(".expected.json").read_text())
tool = ROOT / ".build/debug/runtime-tool"
mapped = json.loads(subprocess.check_output([str(tool), "map", str(FIXTURE)], timeout=30))
report = mapped["report"]
image = base64.b64decode(mapped["bytes"], validate=True)
if report["architecture"] != "x86-64" or report["hasTLS"]:
    raise SystemExit("Unsupported fixture architecture or TLS")
allowed = {"GetStdHandle", "WriteFile", "ExitProcess"}
if len(report["imports"]) != 3 or {x["symbol"] for x in report["imports"]} != allowed:
    raise SystemExit("Unexpected import set")
if any(x["library"].lower() != "kernel32.dll" or x["delayed"] for x in report["imports"]):
    raise SystemExit("Unsupported DLL or delayed import")
uc = Uc(UC_ARCH_X86, UC_MODE_64)
base = report["imageBase"]
uc.mem_map(base, len(image), UC_PROT_READ | UC_PROT_WRITE)
uc.mem_write(base, image)
stack, stack_size, traps = 0x70000000, 0x10000, 0x71000000
uc.mem_map(stack, stack_size, UC_PROT_READ | UC_PROT_WRITE)
uc.mem_map(traps, 0x1000, UC_PROT_READ | UC_PROT_EXEC)
uc.mem_write(traps, b"\xC3" * 0x1000)
trap_names = {}
for i, entry in enumerate(report["imports"]):
    address = traps + i * 16
    trap_names[address] = entry["symbol"]
    uc.mem_write(base + entry["iatRVA"], struct.pack("<Q", address))
# Apply guest page protections after loader fixups.
for section in report["sections"]:
    flags = section["characteristics"]
    protection = (UC_PROT_READ if flags & 0x40000000 else 0) | (UC_PROT_WRITE if flags & 0x80000000 else 0) | (UC_PROT_EXEC if flags & 0x20000000 else 0)
    size = (max(section["virtualSize"], section["rawSize"]) + 4095) & ~4095
    uc.mem_protect(base + section["virtualAddress"], size, protection)
uc.mem_protect(base, 4096, UC_PROT_READ)
uc.reg_write(UC_X86_REG_RSP, stack + stack_size - 8)
output = bytearray()
calls = []
exit_code = None
instructions = 0
def hook(cpu, address, size, _):
    global exit_code, instructions
    instructions += 1
    name = trap_names.get(address)
    if name is None:
        return
    calls.append(name)
    rsp = cpu.reg_read(UC_X86_REG_RSP)
    if rsp & 15 != 8:
        raise RuntimeError("Windows x64 ABI stack alignment failure")
    if name == "GetStdHandle":
        if cpu.reg_read(UC_X86_REG_RCX) & 0xFFFFFFFF != 0xFFFFFFF5:
            raise RuntimeError("Unsupported standard handle")
        cpu.reg_write(UC_X86_REG_RAX, 1)
    elif name == "WriteFile":
        if cpu.reg_read(UC_X86_REG_RCX) != 1:
            raise RuntimeError("Only console output handle is supported")
        count = cpu.reg_read(UC_X86_REG_R8) & 0xFFFFFFFF
        if count > 4096 or len(output) + count > 4096:
            raise RuntimeError("Console output budget exceeded")
        overlapped = struct.unpack("<Q", bytes(cpu.mem_read(rsp + 40, 8)))[0]
        if overlapped != 0:
            raise RuntimeError("Asynchronous I/O is unsupported")
        output.extend(cpu.mem_read(cpu.reg_read(UC_X86_REG_RDX), count))
        cpu.mem_write(cpu.reg_read(UC_X86_REG_R9), struct.pack("<I", count))
        cpu.reg_write(UC_X86_REG_RAX, 1)
    elif name == "ExitProcess":
        exit_code = cpu.reg_read(UC_X86_REG_RCX) & 0xFFFFFFFF
        cpu.emu_stop()
        return
    # Return from the imported call using the actual guest return address.
    target = struct.unpack("<Q", bytes(cpu.mem_read(rsp, 8)))[0]
    cpu.reg_write(UC_X86_REG_RSP, rsp + 8)
    cpu.reg_write(UC_X86_REG_RIP, target)
uc.hook_add(UC_HOOK_CODE, hook)
start = time.perf_counter_ns()
uc.emu_start(base + report["entryPointRVA"], base + len(image), timeout=2_000_000, count=100_000)
elapsed = (time.perf_counter_ns() - start) / 1_000_000
result = struct.unpack("<I", bytes(uc.mem_read(base + expected["resultRVA"], 4)))[0]
written = struct.unpack("<I", bytes(uc.mem_read(base + expected["writtenRVA"], 4)))[0]
passed = (output.decode() == expected["stdout"] and exit_code == expected["exitCode"] and
          result == expected["result"] and written == expected["messageBytes"] and
          calls == ["GetStdHandle", "WriteFile", "ExitProcess"])
record = {"scope": "MAC TEST — minimal console ABI only", "hostArchitecture": platform.machine(),
          "hostOS": platform.mac_ver()[0], "engine": "Unicorn", "engineVersion": unicorn.__version__,
          "guestArchitecture": "x86-64", "fixtureSHA256": hashlib.sha256(FIXTURE.read_bytes()).hexdigest(),
          "passed": passed, "stdout": output.decode(), "exitCode": exit_code, "computedResult": result,
          "writtenBytes": written, "importCalls": calls, "instructionHookCount": instructions,
          "executionMilliseconds": elapsed, "arm64TranslationTested": False, "iPhoneTested": False,
          "wineIntegrated": False, "gtaVTested": False}
print(json.dumps(record, indent=2))
sys.exit(0 if passed else 2)
