#!/usr/bin/env python3
"""Compile ordinary AMD64 USER conformance and GDI diagnostic processes.

This script builds only the authored executable. Wine DLLs must already have
been built from the reviewed pin; no user32, win32u or callback APIs are replaced.
"""
from pathlib import Path
import argparse
import hashlib
import json
import shutil
import struct
import subprocess

ROOT = Path(__file__).resolve().parents[1]
PIN = '723d1bf5132768276cea9bc35ab59c83557bb5fb'
MODULES = ('ntdll', 'kernelbase', 'kernel32', 'msvcrt', 'ucrtbase', 'sechost',
           'advapi32', 'win32u', 'gdi32', 'user32', 'imm32')
SCHEMA_PIN = '515f37514dd996b39deb86393ea5fd0c93bcf411e7d591351cc448d6221334b4'


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def amd64_header(path):
    data = path.read_bytes()
    if len(data) < 64 or data[:2] != b'MZ':
        raise RuntimeError('Missing DOS header: ' + str(path))
    pe = struct.unpack_from('<I', data, 0x3c)[0]
    if pe > len(data) - 24 or data[pe:pe + 4] != b'PE\0\0':
        raise RuntimeError('Missing PE header: ' + str(path))
    optional = pe + 24
    optional_size = struct.unpack_from('<H', data, pe + 20)[0]
    if (struct.unpack_from('<H', data, pe + 4)[0] != 0x8664 or optional_size < 112 or
            optional_size > len(data) - optional or struct.unpack_from('<H', data, optional)[0] != 0x20b):
        raise RuntimeError('Expected original AMD64 PE32+: ' + str(path))
    return dict(machine='0x8664', format='PE32+',
                entryPointRVA=struct.unpack_from('<I', data, optional + 16)[0],
                preferredBase=struct.unpack_from('<Q', data, optional + 24)[0],
                imageBytes=struct.unpack_from('<I', data, optional + 56)[0],
                stackReserveBytes=struct.unpack_from('<Q', data, optional + 72)[0],
                stackCommitBytes=struct.unpack_from('<Q', data, optional + 80)[0])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=ROOT / 'PCGameRuntime/Fixtures/jit-free-wine-window')
    parser.add_argument('--core-report', type=Path,
                        default=ROOT / 'Reports/local/wine-interpreter-x64-20261004/build.json')
    parser.add_argument('--window-report', type=Path,
                        default=ROOT / 'Reports/local/wine-window-core-20261005/build.json')
    args = parser.parse_args()
    source = ROOT / 'Tests/Fixtures/JitFreeWineWindowProcess.c'
    tools = ROOT / 'ThirdParty/downloads/llvm-mingw-20260421-ucrt-macos-universal/bin'
    compiler = tools / 'x86_64-w64-mingw32-clang'
    wine_source = ROOT / 'ThirdParty/build/wine-interpreter-x64-src'
    wine_build = ROOT / 'ThirdParty/build/wine-interpreter-x64'

    binaries, reports = {}, []
    for report_path in (args.core_report.resolve(), args.window_report.resolve()):
        report = json.loads(report_path.read_text())
        if report.get('status') != 'PE_CORE_BUILT_NOT_EXECUTED' or report.get('sourceCommit') != PIN:
            raise RuntimeError('Review the changed Wine build provenance: ' + str(report_path))
        reports.append(dict(path=str(report_path), sha256=digest(report_path),
                            sourceCommit=report['sourceCommit'],
                            sourcePatchSHA256=report['sourcePatchSHA256'],
                            madeiraConfigSHA256=report['madeiraConfigSHA256'],
                            loaderHelperSHA256=report['loaderHelperSHA256']))
        for binary in report['binaries']:
            name = Path(binary['path']).stem
            if name in binaries and binaries[name]['sha256'] != binary['sha256']:
                raise RuntimeError('Conflicting Wine DLL provenance: ' + name)
            binaries[name] = binary
    if reports[0]['sourcePatchSHA256'] != reports[1]['sourcePatchSHA256']:
        raise RuntimeError('Core and windowing Wine source patches differ')
    dlls = []
    for name in MODULES:
        binary = binaries.get(name)
        if not binary:
            raise RuntimeError('Build original Wine module before staging: ' + name)
        path = ROOT / binary['path']
        if digest(path) != binary['sha256'] or path.stat().st_size != binary['bytes']:
            raise RuntimeError('Original Wine DLL differs from its build report: ' + name)
        dlls.append((name, path, amd64_header(path)))

    schema_source = ROOT / 'ThirdParty/downloads/madeira/app/Madeira/arm64ec-windows/apisetschema.dll'
    data = schema_source.read_bytes()
    if hashlib.sha256(data).hexdigest() != SCHEMA_PIN:
        raise RuntimeError('Original data-only API-set namespace source changed')
    pe = struct.unpack_from('<I', data, 60)[0]
    count = struct.unpack_from('<H', data, pe + 6)[0]
    optional_size = struct.unpack_from('<H', data, pe + 20)[0]
    schema = None
    for index in range(count):
        offset = pe + 24 + optional_size + index * 40
        if data[offset:offset + 8].rstrip(b'\0') != b'.apiset':
            continue
        virtual_size, _, raw_size, raw_offset = struct.unpack_from('<IIII', data, offset + 8)
        payload = data[raw_offset:raw_offset + min(virtual_size, raw_size)]
        if len(payload) < 28:
            raise RuntimeError('Truncated original API-set section')
        size = struct.unpack_from('<I', payload, 4)[0]
        if size < 28 or size > len(payload) or schema is not None:
            raise RuntimeError('Invalid original API-set namespace')
        schema = payload[:size]
    if schema is None:
        raise RuntimeError('Original API-set namespace missing')

    build = ROOT / 'ThirdParty/build/wine-window-fixture'
    build.mkdir(parents=True, exist_ok=True)
    executable = build / 'window-main.exe'
    gdi_executable = build / 'window-gdi.exe'
    command = [str(compiler), '-O2', '-Wall', '-Wextra', '-Werror', '-nostdlib',
               '-I' + str(wine_source / 'include'), '-Wl,--subsystem,windows',
               '-Wl,--entry,WindowProcessMain', '-Wl,--image-base,0x140000000',
               '-Wl,--no-insert-timestamp', str(source), '-lkernel32', '-luser32', '-lgdi32',
               '-o', str(executable)]
    subprocess.run(command, check=True)
    gdi_command = [('-Wl,--entry,WindowProcessGdiMain' if value == '-Wl,--entry,WindowProcessMain' else
                    str(gdi_executable) if value == str(executable) else value) for value in command]
    subprocess.run(gdi_command, check=True)
    executable_header = amd64_header(executable)
    gdi_executable_header = amd64_header(gdi_executable)
    folder = args.output.resolve()
    system = folder / 'windows/system32'
    system.mkdir(parents=True, exist_ok=True)
    shutil.copy2(executable, folder / executable.name)
    shutil.copy2(gdi_executable, folder / gdi_executable.name)
    for name, path, _ in dlls:
        shutil.copy2(path, system / (name + '.dll'))
    (folder / 'apiset.bin').write_bytes(schema)
    shutil.copy2(wine_source / 'COPYING.LIB', folder / 'WINE-COPYING.LIB')
    staged = [folder / executable.name, folder / gdi_executable.name,
              folder / 'apiset.bin', folder / 'WINE-COPYING.LIB',
              *(system / (name + '.dll') for name in MODULES)]
    report = dict(
        scope='Ordinary AMD64 USER lifecycle and queue conformance; original Wine owns loading and callbacks',
        executable=executable.name, entryPoint='WindowProcessMain',
        source=dict(path=str(source.relative_to(ROOT)), sha256=digest(source)),
        scriptSHA256=digest(Path(__file__)), compileCommand=command, compileCommands=[command, gdi_command],
        compiler=dict(path=str(compiler.relative_to(ROOT)), sha256=digest(compiler),
                      version=subprocess.check_output([str(compiler), '--version'], text=True).strip()),
        executableHeader=executable_header, gdiExecutableHeader=gdi_executable_header, wineBuildReports=reports,
        wineModules=[dict(name=name + '.dll', source=str(path.relative_to(ROOT)),
                          sha256=digest(path), header=header) for name, path, header in dlls],
        sha256={str(path.relative_to(folder)): digest(path) for path in staged},
        apiSetDataSource=dict(path=str(schema_source.relative_to(ROOT)), sha256=SCHEMA_PIN, dataOnly=True),
        abi=dict(architecture='AMD64', pointerBytes=8, DWORDBytes=4, LONGBytes=4, LRESULTBytes=8,
                 entrySignature='DWORD WINAPI WindowProcessMain(void *peb)',
                 callbackSignature='LRESULT CALLBACK(HWND, UINT, WPARAM, LPARAM)',
                 usesOriginalDLLImports=True, substitutesWindowsAPIs=False),
        success=dict(returnValue=0, WindowProcessChecks=511, WindowProcessStage=10,
                     WindowProcessCallbackMask=31, WindowProcessCallbackErrors=0,
                     WindowProcessError=0, WindowProcessConformanceChecks=2047,
                     WindowProcessConformanceStage=12, WindowProcessLifecycleCallbackMask=31,
                     WindowProcessNCCreateVetoCount=1, WindowProcessCreateVetoCount=1,
                     WindowProcessVetoDestroyCount=0, WindowProcessVetoNCDestroyCount=2,
                     WindowProcessSelfDestroyCount=1, WindowProcessStaleHandleChecks=3,
                     WindowProcessPointerChecks=2, WindowProcessAtomicChecks=4,
                     WindowProcessQueueChecks=6, WindowProcessConformanceMessages=1,
                     WindowProcessMessageResult=0xf123456789ab2345,
                     screenDimensionsPositive=True, clientDimensionsPositive=True),
        stages={'1': 'entry and original PEB', '2': 'GetSystemMetrics', '3': 'RegisterClassW',
                '4': 'CreateWindowExW and creation callbacks', '5': 'SendMessageW callback',
                '6': 'GetClientRect', '7': 'ShowWindow, UpdateWindow and message pump',
                '8': 'DestroyWindow and destruction callbacks', '9': 'UnregisterClassW', '10': 'complete'},
        conformanceStages={'1': 'new class registration rejects the retired atom',
                           '2': 'WM_NCCREATE veto sends only WM_NCDESTROY',
                           '3': 'WM_CREATE veto sends only WM_NCDESTROY',
                           '4': 'DestroyWindow inside WM_NCCREATE prevents further creation',
                           '5': 'window handle generation and retired handle rejection',
                           '6': '64-bit nested callback result through original win32u',
                           '7': 'invalid RECT destinations preserve writable boundary bytes',
                           '8': 'dual GetClassInfoEx outputs commit only after complete validation',
                           '9': 'invalid message dispatch destination does not invoke WNDPROC',
                           '10': 'filtered queue peeks, invalid output and dispatch preserve ownership',
                           '11': 'free guarded memory, destroy replacement, unregister class',
                           '12': 'complete'},
        conformanceFailureEncoding='WindowProcessErrorStage = 100 + WindowProcessConformanceStage',
        geometryQualification=dict(headless=True, actualDisplay=False, gdiPainting=False,
                                   desktopComposition=False, input=False, crossThreadSend=False),
        gdiDiagnostic=dict(executable=gdi_executable.name, entryPoint='WindowProcessGdiMain',
                           diagnosticOnly=True, qualified=False, successClaim=False,
                           calls=['GetDC', 'PatBlt', 'ReleaseDC'],
                           stages={'1': 'entry and registration', '2': 'create window',
                                   '3': 'GetDC', '4': 'PatBlt', '5': 'ReleaseDC',
                                   '6': 'unqualified: no displayed pixel witness'},
                           missingBackendMustRemainVisible=True),
        physicalIPhoneTested=False, windowsExecuted=False, gtaVTested=False)
    (folder / 'expected.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
