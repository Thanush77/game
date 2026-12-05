"""Capture a stopped iPhone process without executing expressions or changing memory."""
import json
from datetime import datetime, timezone
from pathlib import Path
import time
import lldb
import struct


def wine_waits(target, process):
    """Read the pinned native bridge's registries, without running expressions."""
    def address(name):
        value = target.FindFirstGlobalVariable(name)
        if value.IsValid():
            return value.GetLoadAddress()
        symbols = target.FindSymbols(name)
        if symbols.GetSize():
            return symbols.GetContextAtIndex(0).GetSymbol().GetStartAddress().GetLoadAddress(target)
        return 0

    def read(location, size):
        if not location or location == lldb.LLDB_INVALID_ADDRESS:
            return None
        error = lldb.SBError()
        data = process.ReadMemory(location, size, error)
        if not error.Success() or not data or len(data) != size:
            return None
        return data.encode('latin1') if isinstance(data, str) else data

    def integer(location, size=8):
        data = read(location, size)
        return int.from_bytes(data, 'little') if data else 0

    result = {"readOnly": True, "images": [], "waits": []}
    mappings = address('ios_jit_mappings')
    count = integer(address('ios_jit_mapping_count'), 4)
    if mappings and 0 <= count <= 512:
        for index in range(count):
            data = read(mappings + index * 80, 80)
            if not data:
                break
            pe, jit, size = struct.unpack_from('<3Q', data)
            if pe and jit and size:
                result['images'].append({"pe": hex(pe), "jit": hex(jit), "size": size,
                                         "ownerPEB": hex(struct.unpack_from('<Q', data, 64)[0])})

    def normalize(pc):
        for image in result['images']:
            start = int(image['jit'], 16)
            if start <= pc < start + image['size']:
                return hex(int(image['pe'], 16) + pc - start)
        return hex(pc)

    registry = address('ios_thread_registry')
    count = integer(address('ios_thread_count'), 4)
    seen = set()
    if registry and 0 <= count <= 512:
        for index in range(count):
            teb = integer(registry + index * 24 + 8)
            if not teb or teb in seen:
                continue
            seen.add(teb)
            frame = integer(teb + 0x378)
            data = read(frame, 0x120)
            if not data:
                continue
            pc, sp = integer(frame + 0x100), integer(frame + 0xf8)
            stack = read(sp, 256)
            result['waits'].append({"teb": hex(teb), "guestPID": integer(teb + 0x40),
                "guestTID": integer(teb + 0x48), "ownerPEB": hex(integer(teb + 0x60)),
                "frame": hex(frame), "savedPC": hex(pc), "normalizedPC": normalize(pc),
                "savedSP": hex(sp), "stackWords": [normalize(value) for value in struct.unpack('<32Q', stack)] if stack else []})
    return result


def capture(debugger, destination, wait_seconds=60, include_wine=False):
    process = debugger.GetSelectedTarget().GetProcess()
    record = {"processIdentifier": process.GetProcessID(), "threads": [],
              "capturedAtUTC": datetime.now(timezone.utc).isoformat(),
              "debuggerAttachedDuringCapture": True, "gameplayVerified": False}
    try:
        deadline = time.monotonic() + wait_seconds
        while process.GetState() != lldb.eStateStopped and time.monotonic() < deadline:
            process = debugger.GetSelectedTarget().GetProcess()
            if process.GetState() in (lldb.eStateExited, lldb.eStateDetached):
                break
            time.sleep(0.25)
        record["state"] = lldb.SBDebugger.StateAsCString(process.GetState())
        record["processIdentifier"] = process.GetProcessID()
        if process.GetState() != lldb.eStateStopped:
            raise RuntimeError("Attach did not stop the process: " + record["state"])
        if include_wine:
            record['wineWaits'] = wine_waits(debugger.GetSelectedTarget(), process)
        for thread in process:
            top = thread.GetFrameAtIndex(0)
            record["threads"].append({
                "id": thread.GetThreadID(), "name": thread.GetName(),
                "stopReason": thread.GetStopDescription(1024),
                "frames": [{"pc": hex(frame.GetPC()), "symbol": frame.GetDisplayFunctionName(),
                            "module": str(frame.GetModule().GetFileSpec())}
                           for frame in list(thread)[:32]],
                "registers": {r: top.FindRegister(r).GetValue()
                              for r in ("pc", "lr", "sp", "x0", "x1", "x2", "x3", "x16", "x18", "x28")},
            })
    finally:
        if process.GetState() not in (lldb.eStateExited, lldb.eStateDetached):
            record["detachError"] = str(process.Detach())
        Path(destination).write_text(json.dumps(record, indent=2) + "\n")
