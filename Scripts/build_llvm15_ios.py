#!/usr/bin/env python3
"""Cross-build the LLVM 15.0.7 static libraries DXMT's airconv links, for iOS ARM64.

Follows the pinned Madeira DXMT recipe: a host llvm-tblgen, then iOS libraries
generated with it. No LLVM tools, utilities or code-generation targets are
built for iOS and nothing is copied into an app. Only static archives are
produced, so the recipe's AddLLVM.cmake dead-strip edit (which affects linked
executables/dylibs) is not applied and the LLVM source tree stays unmodified.
"""
from pathlib import Path
from datetime import datetime, timezone
import hashlib
import json
import os
import re
import subprocess

ROOT = Path(__file__).resolve().parents[1]
DOWNLOADS = ROOT / 'ThirdParty/downloads'
SRC = DOWNLOADS / 'llvm-15.0.7.src'
HOST = ROOT / 'ThirdParty/build/llvm15-host'
IOS = ROOT / 'ThirdParty/build/llvm15-ios'
REPORT = ROOT / 'Reports/llvm15-ios-build.json'
LOGS = ROOT / 'Reports/local'
JOBS = os.environ.get('PCG_BUILD_JOBS', '2')
DEPLOYMENT_TARGET = '17.0'
ARCHIVES = {
    'llvm-15.0.7.src.tar.xz': '4ad8b2cc8003c86d0078d15d987d84e3a739f24aae9033865c027abae93ee7a4',
    'cmake-15.0.7.src.tar.xz': '8986f29b634fdaa9862eedda78513969fe9788301c9f2d938f4c10a3e7a3e7ea',
}
# DXMT src/airconv/meson.build: `llvm-config --libs bitwriter passes`.
LIBRARIES = [
    'LLVMPasses', 'LLVMTarget', 'LLVMObjCARCOpts', 'LLVMCoroutines', 'LLVMipo',
    'LLVMInstrumentation', 'LLVMVectorize', 'LLVMLinker', 'LLVMIRReader', 'LLVMAsmParser',
    'LLVMFrontendOpenMP', 'LLVMScalarOpts', 'LLVMInstCombine', 'LLVMAggressiveInstCombine',
    'LLVMTransformUtils', 'LLVMBitWriter', 'LLVMAnalysis', 'LLVMProfileData', 'LLVMSymbolize',
    'LLVMDebugInfoPDB', 'LLVMDebugInfoMSF', 'LLVMDebugInfoDWARF', 'LLVMObject', 'LLVMTextAPI',
    'LLVMMCParser', 'LLVMMC', 'LLVMDebugInfoCodeView', 'LLVMBitReader', 'LLVMCore',
    'LLVMRemarks', 'LLVMBitstreamReader', 'LLVMBinaryFormat', 'LLVMSupport', 'LLVMDemangle',
]
COMMON = ['-DCMAKE_BUILD_TYPE=Release', '-DLLVM_TARGETS_TO_BUILD=', '-DLLVM_ENABLE_PROJECTS=',
          '-DLLVM_INCLUDE_TESTS=OFF', '-DLLVM_INCLUDE_BENCHMARKS=OFF',
          '-DLLVM_INCLUDE_EXAMPLES=OFF']

def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()

def capture(command):
    return subprocess.check_output(command, text=True).strip()

record = dict(status='RUNNING', checkedAtUTC=datetime.now(timezone.utc).isoformat(),
              scope='LLVM 15.0.7 iOS ARM64 static libraries for DXMT airconv; no tools, no app deployment',
              jobs=int(JOBS), deploymentTarget=DEPLOYMENT_TARGET, sourceModified=False,
              deployed=False, executed=False)

def save():
    REPORT.write_text(json.dumps(record, indent=2) + '\n')

def run(command, log_name, stage):
    log = LOGS / log_name
    with log.open('w') as out:
        result = subprocess.run(command, stdout=out, stderr=subprocess.STDOUT)
    record[stage] = dict(command=[str(c).replace(str(ROOT) + '/', '') for c in command],
                         exitCode=result.returncode, log=str(log.relative_to(ROOT)))
    if result.returncode:
        record['status'] = stage.upper() + '_FAILED'
        save()
        raise SystemExit(f'{stage} failed; see {log}')

for name, expected in ARCHIVES.items():
    if digest(DOWNLOADS / name) != expected:
        raise SystemExit('Source archive does not match the recorded hash: ' + name)
if (DOWNLOADS / 'cmake').resolve() != (DOWNLOADS / 'cmake-15.0.7.src').resolve():
    raise SystemExit('LLVM expects ../cmake to be the matching cmake-15.0.7.src tree.')
record['sourceArchives'] = ARCHIVES
save()

cmake = capture(['which', 'cmake'])
record['cmakeVersion'] = capture([cmake, '--version']).splitlines()[0]
if not (HOST / 'CMakeCache.txt').exists():
    run([cmake, '-S', SRC, '-B', HOST, *COMMON], 'llvm15-host-configure.log', 'hostConfigure')
run([cmake, '--build', HOST, '--target', 'llvm-tblgen', '--', f'-j{JOBS}'],
    'llvm15-host-build.log', 'hostBuild')
tblgen = HOST / 'bin/llvm-tblgen'
record['hostTblgenVersion'] = re.search(r'LLVM version (\S+)', capture([str(tblgen), '--version'])).group(1)
if record['hostTblgenVersion'] != '15.0.7':
    raise SystemExit('Host llvm-tblgen is not LLVM 15.0.7.')
record['hostTblgenSHA256'] = digest(tblgen)

sdk = capture(['xcrun', '--sdk', 'iphoneos', '--show-sdk-path'])
record['sdkVersion'] = capture(['xcrun', '--sdk', 'iphoneos', '--show-sdk-version'])
run([cmake, '-S', SRC, '-B', IOS, *COMMON,
     '-DCMAKE_SYSTEM_NAME=iOS', f'-DCMAKE_OSX_SYSROOT={sdk}', '-DCMAKE_OSX_ARCHITECTURES=arm64',
     f'-DCMAKE_OSX_DEPLOYMENT_TARGET={DEPLOYMENT_TARGET}',
     f'-DLLVM_HOST_TRIPLE=arm64-apple-ios{DEPLOYMENT_TARGET}', f'-DLLVM_TABLEGEN={tblgen}',
     '-DLLVM_BUILD_UTILS=OFF', '-DLLVM_BUILD_TOOLS=OFF', '-DLLVM_INCLUDE_TOOLS=OFF',
     '-DLLVM_INCLUDE_UTILS=OFF', '-DLLVM_INCLUDE_RUNTIMES=OFF', '-DLLVM_INCLUDE_DOCS=OFF',
     '-DLLVM_ENABLE_ZLIB=OFF', '-DLLVM_ENABLE_ZSTD=OFF', '-DLLVM_ENABLE_TERMINFO=OFF',
     '-DLLVM_ENABLE_LIBXML2=OFF', '-DLLVM_ENABLE_LIBEDIT=OFF', '-DLLVM_ENABLE_LIBPFM=OFF',
     '-DLLVM_ENABLE_PLUGINS=OFF'], 'llvm15-ios-configure.log', 'iosConfigure')
save()
run([cmake, '--build', IOS, '--target', *LIBRARIES, '--', f'-j{JOBS}'],
    'llvm15-ios-build.log', 'iosBuild')

archives = []
for name in LIBRARIES:
    path = IOS / 'lib' / f'lib{name}.a'
    load_commands = capture(['xcrun', 'otool', '-l', str(path)])
    platforms = set(re.findall(r'^\s*platform (\d+)$', load_commands, re.M))
    minimums = set(re.findall(r'^\s*minos (\S+)$', load_commands, re.M))
    architectures = capture(['xcrun', 'lipo', '-archs', str(path)])
    if platforms != {'2'} or minimums != {DEPLOYMENT_TARGET} or architectures != 'arm64':
        record['status'] = 'UNEXPECTED_ARCHIVE_PLATFORM'
        record['unexpectedArchive'] = dict(path=str(path.relative_to(ROOT)), platforms=sorted(platforms),
                                           minimums=sorted(minimums), architectures=architectures)
        save()
        raise SystemExit('Unexpected platform in ' + str(path))
    archives.append(dict(path=str(path.relative_to(ROOT)), sha256=digest(path), bytes=path.stat().st_size))
record.update(status='BUILT_NOT_LINKED', platform='iOS (2)', architecture='arm64', archives=archives,
              generatedIncludeDir=str((IOS / 'include').relative_to(ROOT)),
              sourceIncludeDir=str((SRC / 'include').relative_to(ROOT)))
save()
print(f'Built {len(archives)} LLVM 15.0.7 iOS arm64 archives.')
