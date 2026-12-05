#!/usr/bin/env python3
"""Prepare an owned Windows console PE, validate native execution, build ARM64.

No game launch, app installation, Telegram operation or runtime JIT. The Mac
host is recorded honestly; a native ARM64 phone demonstration is a later step.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import platform
import os
import signal
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "jsnow/Compiler"))
from PreparePE import PE, prepare


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    for name in subprocess.check_output(["ps", "-Ao", "comm="], text=True).splitlines():
        if Path(name.strip()).name in {"xcodebuild", "clang", "swiftc", "swift-frontend", "make", "cmake", "ld"}:
            raise ValueError("Build lane occupied")
    output = args.output.resolve()
    output.relative_to(ROOT / "Reports/local")
    output.mkdir(parents=True, exist_ok=False)
    tracked = [ROOT / name for name in ["jsnow/Compiler/PreparePE.py", "jsnow/Compiler/CompileBlocks.py",
        "jsnow/Compiler/DecodeBlocks.c", "jsnow/Compiler/PrepareInstructions.py", "jsnow/Compiler/PrepareVectorInstructions.py", "jsnow/Compiler/PrepareFloatingInstructions.py", "jsnow/Windows/PreparedFloatingPoint.h", "jsnow/Compiler/PEMetadata.py", "jsnow/Compiler/PartitionPrepared.py", "jsnow/Compiler/PreparedUnits.py", "Scripts/generate_aot_block_replay.py", "Scripts/build_jsnow_prepared_hello.py",
        "jsnow/Windows/PreparedPE.c", "jsnow/Windows/PreparedPE.h", "jsnow/Windows/PreparedTargetMembership.h", "jsnow/Windows/PreparedImageLifecycle.inc", "jsnow/Windows/PreparedImageNamespace.inc", "jsnow/Windows/PreparedSimpleCallbacks.inc", "jsnow/Windows/PreparedBoolEnumeration.inc", "jsnow/Windows/PreparedAddressSpace.h", "jsnow/Windows/PreparedCallbacks.h", "Tests/PreparedPEChecks.c", "Tests/Fixtures/JsnowPreparedHello.S"]]
    receipt = {"status": "INCOMPLETE", "startedUTC": datetime.now(timezone.utc).isoformat(),
        "sourceSHA256": {str(path.relative_to(ROOT)): sha(path) for path in tracked}, "commands": [],
        "hostArchitecture": platform.machine(), "AppleSiliconMacRun": False, "phoneUsed": False,
        "uploadedGameTouched": False, "gameplayQualified": False, "fpsQualified": False}
    lane = ROOT / "Reports/local/wine-pipeline.log"
    with lane.open("a") as log:
        log.write("\nJSNOW PREPARED M3 " + receipt["startedUTC"] + " sole sequential clang; " + output.name + "\n")

    def run(command, name, timeout=120):
        command = list(map(str, command));receipt["commands"].append(command)
        process = subprocess.Popen(command, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, start_new_session=True)
        try:
            stdout, stderr = process.communicate(timeout=timeout)
        except BaseException:
            if process.poll() is None:
                os.killpg(process.pid,signal.SIGTERM)
                try: stdout,stderr=process.communicate(timeout=10)
                except subprocess.TimeoutExpired:
                    os.killpg(process.pid,signal.SIGKILL);stdout,stderr=process.communicate()
            else: stdout,stderr=process.communicate()
            (output / (name + ".stdout.log")).write_text(stdout)
            (output / (name + ".stderr.log")).write_text(stderr)
            raise
        (output / (name + ".stdout.log")).write_text(stdout)
        (output / (name + ".stderr.log")).write_text(stderr)
        if process.returncode:raise subprocess.CalledProcessError(process.returncode,command,stdout,stderr)
        return stdout

    try:
        core = ROOT / "ThirdParty/downloads/blink-interpreter"
        decoder = output / "decode-pe"
        run(["xcrun", "clang", "-std=c11", "-O2", "-Wall", "-Wextra", "-Werror", "-iquote", core,
            ROOT / "jsnow/Compiler/DecodeBlocks.c", core / "o/opt/blink/blink.a", "-pthread", "-lm", "-o", decoder], "decoder")
        compiler = ROOT / "ThirdParty/downloads/llvm-mingw-20260421-ucrt-macos-universal/bin/x86_64-w64-mingw32-clang"
        cases = []
        for name, defines, expected_exit, expected_output, expected_status in [
            ("hello", [], 0, "JSNOW: hello from Windows x64!\r\n", 0),
            ("second-message", ["-DJN_HELLO_SECOND_MESSAGE=1"], 0, "JSNOW: a different Windows message!\r\n", 0),
            ("internal-functions", ["-DJN_HELLO_INTERNAL_CALLS=1"], 0, "JSNOW: hello from Windows x64!\r\n", 0),
            ("indirect-functions", ["-DJN_HELLO_INDIRECT_CALLS=1"], 0, "JSNOW: hello from Windows x64!\r\n", 0),
            ("conditional-moves-padding", ["-DJN_HELLO_CMOV_NOP=1"], 0, "JSNOW: hello from Windows x64!\r\n", 0),
            ("import-tail-thunk", ["-DJN_HELLO_IMPORT_TAIL=1"], 0, "JSNOW: hello from Windows x64!\r\n", 0),
            ("register-import-tail", ["-DJN_HELLO_REGISTER_TAIL=1"], 0, "JSNOW: hello from Windows x64!\r\n", 0),
            ("backend-session", ["-DJN_HELLO_BACKEND_CALLS=1"], 0, "JSNOW: hello from Windows x64!\r\n", 0),
            ("long-session", ["-DJN_HELLO_LONG_SESSION=1"], 0, "JSNOW: hello from Windows x64!\r\n", 0),
            ("partitioned-functions", ["-DJN_HELLO_PARTITIONED=1","-DJN_HELLO_INTERNAL_CALLS=1"], 0, "JSNOW: hello from Windows x64!\r\n", 0),
            ("small-register-immediates", ["-DJN_HELLO_SMALL_IMMEDIATES=1"], 0, "JSNOW: hello from Windows x64!\r\n", 0),
            ("invalid-function-pointer", ["-DJN_HELLO_INVALID_INDIRECT=1"], 0, "", 6),
            ("invalid-return-address", ["-DJN_HELLO_INVALID_RETURN=1"], 0, "", 4),
            ("invalid-tail-return-address", ["-DJN_HELLO_INVALID_TAIL_RETURN=1"], 0, "", 4),
            ("invalid-register-tail-return", ["-DJN_HELLO_INVALID_REGISTER_TAIL=1"], 0, "", 4),
            ("bad-handle", ["-DJN_HELLO_BAD_STDOUT=1"], 17, "", 0),
            ("readonly-output-count", ["-DJN_HELLO_READONLY_COUNT=1"], 17, "", 0)]:
            executable = output / (name + ".exe")
            run([compiler, "-nostdlib", "-Wl,--entry,HelloMain", "-Wl,--subsystem,console", "-Wl,--image-base,0x140000000",
                "-Wl,--no-insert-timestamp", *defines, ROOT / "Tests/Fixtures/JsnowPreparedHello.S", "-lkernel32", "-o", executable], name + "-pe")
            prepared = output / (name + "-prepared")
            manifest = prepare(executable, decoder, prepared)
            if name=="partitioned-functions" and manifest["nativeDispatchGroups"]<3:
                raise ValueError("Native cross-group regression did not exercise multiple groups")
            binary = output / (name + "-native")
            native_objects=[]
            for unit_name in manifest["translationUnits"] or {"PreparedProgram.c":manifest["generatedSourceSHA256"]}:
                target=output / (name+"-"+Path(unit_name).stem+"-host.o")
                run(["xcrun","clang","-target","x86_64-apple-macos14.8","-O0","-gline-tables-only","-std=c11","-Wall","-Wextra","-Werror",
                    "-fsanitize=address,undefined","-fno-omit-frame-pointer","-I",ROOT / "jsnow/Windows","-c",prepared / unit_name,"-o",target],name+"-"+Path(unit_name).stem+"-host",300)
                native_objects.append(target)
            run(["xcrun", "clang", "-target", "x86_64-apple-macos14.8", "-O2", "-g", "-std=c11", "-Wall", "-Wextra", "-Werror",
                 "-fsanitize=address,undefined", "-fno-omit-frame-pointer", "-I", ROOT / "jsnow/Windows",
                 *native_objects, ROOT / "jsnow/Windows/PreparedPE.c", ROOT / "Tests/PreparedPEChecks.c", "-o", binary], name + "-native-build")
            result = json.loads(run([binary, executable, str(expected_exit), expected_output, str(expected_status),
                                    *(["long"] if name=="long-session" else [])], name + "-run"))
            if not result["passed"]:
                raise ValueError("Native Windows output/control-flow mismatch")
            cases.append({"name": name, "inputSHA256": sha(executable), "manifestSHA256": sha(prepared / "manifest.json"),
                          "reachableInstructions": manifest["reachableInstructions"], "nativeDispatchGroups":manifest["nativeDispatchGroups"], "expectedOutput": expected_output, **result})
        pe = PE((output / "hello.exe").read_bytes())
        first = next(section for section in pe.sections if section["rva"] <= pe.entry < section["rva"] + section["size"])
        raw = (output / "hello.exe").read_bytes()
        pe_header = int.from_bytes(raw[0x3c:0x40], "little")
        optional_size = int.from_bytes(raw[pe_header + 20:pe_header + 22], "little")
        section_table = pe_header + 24 + optional_size
        section_count = int.from_bytes(raw[pe_header + 6:pe_header + 8], "little")
        code_offset = None
        for index in range(section_count):
            position = section_table + index * 40
            rva = int.from_bytes(raw[position + 12:position + 16], "little")
            if rva == first["rva"]:
                code_offset = int.from_bytes(raw[position + 20:position + 24], "little") + pe.entry - rva
        if code_offset is None:
            raise ValueError("Missing source code extent")
        rejected = []
        for name, transform in [
            ("unsupported-ud2", lambda data: data.__setitem__(slice(code_offset, code_offset + 2), b"\x0f\x0b")),
            ("overlapping-control-flow", lambda data: data.__setitem__(slice(code_offset, code_offset + 2), b"\xeb\xff")),
            ("unknown-import", lambda data: data.__setitem__(slice(data.index(b"WriteFile"), data.index(b"WriteFile") + 9), b"WrongFile")),
            ("invalid-entry", lambda data: data.__setitem__(slice(pe_header + 40, pe_header + 44), b"\xff\xff\xff\x7f"))]:
            changed = bytearray(raw);transform(changed)
            path = output / (name + ".exe");path.write_bytes(changed)
            try:
                prepare(path, decoder, output / (name + "-prepared"))
            except (ValueError, subprocess.CalledProcessError) as error:
                rejected.append({"name": name, "rejected": True, "reason": str(error)[:240]})
            else:
                raise ValueError("Unsupported input incorrectly accepted: " + name)
        sdk = subprocess.check_output(["xcrun", "--sdk", "iphoneos", "--show-sdk-path"], text=True).strip()
        runtime_object = output / "runtime-arm64.o"
        compiler_flags = ["xcrun", "clang", "-target", "arm64-apple-ios18.0", "-isysroot", sdk,
            "-std=c11", "-O2", "-Wall", "-Wextra", "-Werror", "-I", ROOT / "jsnow/Windows"]
        run([*compiler_flags, "-c", ROOT / "jsnow/Windows/PreparedPE.c", "-o", runtime_object], "runtime-ios")
        for case in cases:
            name = case["name"]
            folder=output / (name+"-prepared");manifest=json.loads((folder / "manifest.json").read_text());targets=[]
            for unit_name in manifest["translationUnits"] or {"PreparedProgram.c":manifest["generatedSourceSHA256"]}:
                source=folder / unit_name;target=output / (name+"-"+source.stem+"-arm64.o")
                run([*compiler_flags,"-O0","-c",source,"-o",target],name+"-"+source.stem+"-ios",300);targets.append(target)
            archive = output / ("libjsnow-prepared-" + name + ".a")
            run(["xcrun", "libtool", "-static", "-o", archive, *targets, runtime_object], name + "-ios-archive")
            imports = run(["xcrun", "nm", "-u", archive], name + "-ios-imports")
            forbidden = [token for token in ("DecodeInstruction", "uc_emu", "blink", "mprotect", "mmap", "ptrace", "pthread_jit") if token in imports]
            if forbidden:
                raise ValueError("Prepared runtime unexpectedly links an interpreter or executable-memory operation")
            platform_info = run(["xcrun", "vtool", "-show-build", target], name + "-ios-platform")
            if "platform IOS" not in platform_info:
                raise ValueError("Prepared code is not compiled for iPhoneOS")
            case.update(arm64Archive=archive.name, arm64ArchiveSHA256=sha(archive))
        archive = output / "libjsnow-prepared-hello.a"
        if any(sha(path) != receipt["sourceSHA256"][str(path.relative_to(ROOT))] for path in tracked):
            raise ValueError("Preparation sources changed")
        receipt.update(status="PASS_HOST_PREPARED_WINDOWS_HELLO_AND_ARM64_BUILD", cases=cases, rejectedInputs=rejected,
            archiveSHA256=sha(archive), interpreterLinked=False, runtimeCodeGeneration=False,
            generalUploadPreparationComplete=False, M3DeviceDemonstrated=False)
        receipt.update(resumableNativeSessions=True, cancellationChecked=True, backendCopyAndReentryChecked=True,
            sessionIsolationChecked=True, longSessionInstructions=next(case["nativeInstructions"] for case in cases if case["name"]=="long-session"))
    finally:
        receipt["completedUTC"] = datetime.now(timezone.utc).isoformat()
        (output / "receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
        with lane.open("a") as log:
            log.write("JSNOW PREPARED M3 DONE " + receipt["status"] + " lane released\n")
    print(json.dumps({key: receipt[key] for key in ("status", "hostArchitecture", "interpreterLinked", "M3DeviceDemonstrated")}))


if __name__ == "__main__":
    main()
