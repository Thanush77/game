#!/usr/bin/env python3
"""Disassemble an owned diagnostic's captured runtime bytes, without execution.

The original PE may have different on-disk bytes. A bounded object is produced
only for LLVM's disassembler; no executable is linked and no game is patched.
"""
import argparse
from contextlib import nullcontext
import hashlib
import json
from pathlib import Path
import re
import subprocess


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--trace", type=Path)
    source.add_argument("--runtime-report", type=Path,
                        help="Decode the original exception context, not post-run image bytes")
    parser.add_argument("--data-fault-sequence", type=int,
                        help="Select one original data-fault window in a trace; ambiguous matches are rejected")
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    if args.data_fault_sequence is not None and (not args.trace or args.data_fault_sequence < 1):
        raise ValueError("A positive data-fault sequence requires --trace")
    if args.output.exists():
        raise ValueError("Fresh output required")
    fault, captured, original_context = None, None, None
    if args.runtime_report:
        runtime = json.loads(args.runtime_report.read_text())
        games = [p for p in runtime.get("processes", []) if p.get("imageName", "").lower() == "gta5.exe"]
        if len(games) != 1:
            raise ValueError("One identified GTA process required; do not mix process faults")
        game = games[0]
        original_context = game.get("originalFaultContext")
        if not original_context or original_context.get("source") not in (1, 2):
            raise ValueError("Original exception context unavailable; post-run bytes are not a substitute")
        fault = original_context.get("pc")
        if not isinstance(fault, int) or fault != game.get("faultPC"):
            raise ValueError("Original exception context does not match the reported fault PC")
        registers = original_context.get("registers", [])
        if len(registers) != 17 or registers[-1] != fault:
            raise ValueError("Original Windows context/register PC mismatch")
        encoded = original_context.get("instructionBytes", "")
        if not re.fullmatch(r"(?:[0-9a-f]{2}){1,32}", encoded):
            raise ValueError("Missing or invalid original bounded instruction bytes")
        captured = fault, bytes.fromhex(encoded)
    data_windows = []
    with (args.trace.open() if args.trace else nullcontext([])) as stream:
        for line in stream:
            if args.data_fault_sequence is not None:
                if line.startswith("[native-data-fault-code]"):
                    match = re.fullmatch(r"\[native-data-fault-code\] sequence=(\d+) pc=([0-9a-f]+) base=([0-9a-f]+) bytes=([0-9a-f]{320})\s*", line)
                    if not match:
                        raise ValueError("Invalid bounded original data-fault record")
                    if int(match[1]) == args.data_fault_sequence:
                        data_windows.append((int(match[2], 16), int(match[3], 16), bytes.fromhex(match[4])))
                continue
            if line.startswith("[native-execution-code]"):
                match = re.fullmatch(r"\[native-execution-code\] processID=\d+ pc=([0-9a-f]+) base=([0-9a-f]+) error=\d+ bytes=([0-9a-f]{2,8192})\s*", line)
                if not match or len(match[3]) % 2:
                    raise ValueError("Invalid bounded execution-code record")
                fault = int(match[1], 16)
                captured = int(match[2], 16), bytes.fromhex(match[3])
                break
            elif line.startswith("[native-clflush-fault]"):
                match = re.search(r"\bpc=([0-9a-f]+)\b", line)
                fault = int(match[1], 16) if match else None
            elif line.startswith("[native-clflush-code]"):
                match = re.fullmatch(r"\[native-clflush-code\] base=([0-9a-f]+) bytes=([0-9a-f]{2,8192})\s*", line)
                if not match or len(match[2]) % 2:
                    raise ValueError("Invalid bounded diagnostic code record")
                captured = int(match[1], 16), bytes.fromhex(match[2])
                break
    if args.data_fault_sequence is not None:
        if len(data_windows) != 1:
            raise ValueError("One matching original data-fault window required; do not mix process faults")
        fault, base, code = data_windows[0]
        captured = base, code
    if fault is None or captured is None:
        raise ValueError("No actual runtime fault/code snapshot in this trace")
    base, code = captured
    if not base <= fault < base + len(code):
        raise ValueError("Fault is outside the recorded code window")
    args.output.mkdir(parents=True)
    (args.output / "captured-runtime.bin").write_bytes(code)
    source = args.output / "captured-runtime.S"
    lines = [".text", ".globl _captured_runtime_start", "_captured_runtime_start:"]
    offset = fault-base
    for first, last, label in ((0, offset, None), (offset, len(code), "_captured_fault")):
        if label:
            lines += [".globl " + label, label + ":"]
        for i in range(first, last, 16):
            lines.append(".byte " + ",".join(str(byte) for byte in code[i:min(last, i+16)]))
    source.write_text("\n".join(lines) + "\n")
    obj = args.output / "captured-runtime.o"
    # ELF supports llvm-objdump's VMA adjustment; Mach-O left the printed
    # offsets unadjusted. This is a data-only disassembly object, never linked.
    commands = [["xcrun", "clang", "-target", "x86_64-unknown-linux-gnu", "-c", str(source), "-o", str(obj)],
                ["xcrun", "llvm-objdump", "-d", "--x86-asm-syntax=intel", "--adjust-vma=" + str(base), str(obj)]]
    outputs = []
    for i, command in enumerate(commands):
        result = subprocess.run(command, capture_output=True, text=True, timeout=20)
        (args.output / f"command-{i}.stderr.log").write_text(result.stderr)
        result.check_returncode()
        outputs.append(result.stdout)
    (args.output / "disassembly.txt").write_text(outputs[-1])
    report = {"scope": "Bounded captured runtime-code analysis; not an executed or modified game",
              "faultPC": hex(fault), "windowBase": hex(base), "bytes": len(code),
              "capturedSHA256": hashlib.sha256(code).hexdigest(),
              "traceSHA256": hashlib.sha256(args.trace.read_bytes()).hexdigest() if args.trace else None,
              "runtimeReportSHA256": hashlib.sha256(args.runtime_report.read_bytes()).hexdigest() if args.runtime_report else None,
              "originalFaultContext": original_context,
              "dataFaultSequence": args.data_fault_sequence,
              "commands": commands, "originalGameModified": False, "guestExecutionPerformed": False}
    (args.output / "analysis.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({k: report[k] for k in ("faultPC", "windowBase", "bytes", "guestExecutionPerformed")}))


if __name__ == "__main__":
    main()
