#!/usr/bin/env python3
"""Compile DXMT's native Metal side, airconv and DXBCParser for iOS ARM64.

Mirrors the pinned Madeira build/dxmt-ios/build.sh object list with the
recorded local patch: iOS 18.0 shader-library target, public iOS APIs only,
D3D11 only (no proprietary D3D12 converter) and local rendering only.
Nothing is linked, deployed or executed here.
"""
from pathlib import Path
from datetime import datetime, timezone
import concurrent.futures
import hashlib
import json
import os
import argparse
import subprocess

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'ThirdParty/downloads/madeira'
DXMT = BASE / 'research/dxmt'
SRC = DXMT / 'src'
DIRECTX = DXMT / 'include/native/directx'
LLVM_SRC = ROOT / 'ThirdParty/downloads/llvm-15.0.7.src'
LLVM_IOS = ROOT / 'ThirdParty/build/llvm15-ios'
OUT = ROOT / 'ThirdParty/build/dxmt-ios'
SHADERS = OUT / 'shader-headers'
PATCH = ROOT / 'ThirdParty/patches/dxmt-ios-local-d3d11.patch'
REPORT = ROOT / 'Reports/dxmt-ios-build.json'
LLVM_REPORT = ROOT / 'Reports/llvm15-ios-build.json'
JOBS = int(os.environ.get('PCG_BUILD_JOBS', '2'))
TARGET = 'arm64-apple-ios18.0'
PINS = {BASE: '8c050d03f4d89096e1e2e2c8bb44479fffd86619',
        DXMT: 'ca8a2516d819e7e1f366981825ad1f0d26f80fdd',
        DIRECTX: '9df86f2341616ef1888ae59919feaa6d4fad693d'}
DEFINES = ['-DPCG_IOS_SHADER_TARGET=1', '-DPCG_PUBLIC_IOS_API_ONLY=1', '-DPCG_D3D11_ONLY=1',
           '-DPCG_LOCAL_RENDERING_ONLY=1']
AIRCONV_DEFINES = ['-D_FILE_OFFSET_BITS=64', '-D__STDC_CONSTANT_MACROS', '-D__STDC_FORMAT_MACROS',
                   '-D__STDC_LIMIT_MACROS']
INCLUDES = ['-I', DXMT / 'include', '-I', DXMT / 'libs', '-I', SRC / 'winemetal', '-I', SRC / 'airconv',
            '-I', ROOT / 'ThirdParty/Compat']
CXX_INCLUDES = INCLUDES + ['-I', DIRECTX, '-I', DXMT / 'include/native/windows', '-I', SHADERS,
                           '-I', LLVM_IOS / 'include', '-I', LLVM_SRC / 'include']
AIRCONV = ['airconv_context.cpp', 'air_type.cpp', 'air_signature.cpp', 'air_operations.cpp',
           'dxbc_converter.cpp', 'dxbc_converter_gs.cpp', 'dxbc_converter_ts.cpp',
           'dxbc_converter_basicblock.cpp', 'dxbc_converter_cfg.cpp', 'dxbc_instructions.cpp',
           'dxbc_signature.cpp', 'metallib_writer.cpp', 'nt/air_builder.cpp',
           'nt/dxbc_converter_base.cpp', 'transforms/lower_16bit_texread.cpp']
PRIVATE_IMPORTS = {'_bootstrap_register2', '_csops'}
PRIVATE_SELECTORS = [b'initWithMachPort:', b'createMachPort', b'newSharedEventWithMachPort:']

def capture(command):
    return subprocess.check_output([str(c) for c in command], text=True).strip()

def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def rel(path):
    return str(Path(path).resolve().relative_to(ROOT))

for repo, pin in PINS.items():
    if capture(['git', '-C', repo, 'rev-parse', 'HEAD']) != pin:
        raise SystemExit('Unexpected source pin: ' + rel(repo))
if capture(['git', '-C', BASE, 'ls-tree', 'HEAD', 'research/dxmt']).split()[2] != PINS[DXMT]:
    raise SystemExit('DXMT checkout is not the commit Madeira pins.')
if subprocess.check_output(['git', '-C', str(DXMT), 'diff', 'HEAD']) != PATCH.read_bytes():
    raise SystemExit('DXMT source edits differ from the recorded patch.')
llvm = json.loads(LLVM_REPORT.read_text())
if llvm['status'] != 'BUILT_NOT_LINKED':
    raise SystemExit('LLVM 15 iOS libraries must be built first.')
for entry in llvm['archives']:
    if digest(ROOT / entry['path']) != entry['sha256']:
        raise SystemExit('LLVM archive changed since its build report: ' + entry['path'])

sdk = capture(['xcrun', '--sdk', 'iphoneos', '--show-sdk-path'])
clang = capture(['xcrun', '--sdk', 'iphoneos', '--find', 'clang'])
COMMON = ['-target', TARGET, '-isysroot', sdk, '-O2', '-fPIC', '-fblocks', '-ferror-limit=8', *DEFINES]
OUT.mkdir(parents=True, exist_ok=True)
SHADERS.mkdir(parents=True, exist_ok=True)
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--incremental', action='store_true', help='Reuse only objects and shaders whose recorded inputs still match.')
args = parser.parse_args()
previous = json.loads(REPORT.read_text()) if args.incremental and REPORT.exists() else {}
if previous.get('target') != TARGET or previous.get('defines') != DEFINES:
    previous = {}
record = dict(status='RUNNING', checkedAtUTC=datetime.now(timezone.utc).isoformat(),
              scope='DXMT native Metal side + airconv + DXBCParser iOS objects; not linked or executed',
              target=TARGET, defines=DEFINES, patchSHA256=digest(PATCH),
              pins={rel(k): v for k, v in PINS.items()},
              llvmBuildReportSHA256=digest(LLVM_REPORT), compilerErrorsSuppressed=False,
              deployed=False, executed=False)

def save():
    REPORT.write_text(json.dumps(record, indent=2) + '\n')

save()
shaders = []
for source in sorted((SRC / 'airconv/shaders').glob('*.metal')):
    air, header = SHADERS / (source.stem + '.air'), SHADERS / (source.stem + '.h')
    old = next((s for s in previous.get('shaders', []) if s['source'] == rel(source)), None)
    if old and all(p.exists() and digest(p) == old[k] for p, k in
                   [(source, 'sourceSHA256'), (air, 'airSHA256'), (header, 'headerSHA256')]):
        shaders.append(old)
        continue
    subprocess.run(['xcrun', '-sdk', 'iphoneos', 'metal', '-std=metal3.1', '--target=air64-apple-ios18.0',
                    '-c', str(source), '-o', str(air)], check=True, capture_output=True, text=True)
    subprocess.run(['xxd', '-n', source.stem, '-i', str(air), str(header)], check=True)
    shaders.append(dict(source=rel(source), sourceSHA256=digest(source), air=rel(air),
                        airSHA256=digest(air), header=rel(header), headerSHA256=digest(header)))
record['shaders'] = shaders

def dependencies(dep_file):
    deps = {}
    for name in dep_file.read_text().replace('\\\n', ' ').split(':', 1)[1].split():
        path = Path(name).resolve()
        # Unmodified LLVM headers are covered by the verified source archive hash.
        if path.is_relative_to(LLVM_SRC.resolve()):
            continue
        deps[rel(path)] = digest(path)
    return deps

def compile_one(job):
    source, name, flags = job
    obj, dep, log = OUT / (name + '.o'), OUT / (name + '.d'), OUT / (name + '.log')
    old = next((s for s in previous.get('sources', []) if s['source'] == rel(source)), None)
    if (old and old.get('compiled') and obj.exists() and digest(source) == old['sourceSHA256']
            and digest(obj) == old['objectSHA256']
            and all((ROOT / p).exists() and digest(ROOT / p) == sha for p, sha in old['dependencies'].items())):
        return dict(old, reusedVerifiedObject=True)
    obj.unlink(missing_ok=True)
    driver = clang if source.suffix == '.c' else clang + '++'
    command = [driver, *COMMON, *flags, '-MMD', '-MF', dep, '-c', source, '-o', obj]
    result = subprocess.run([str(c) for c in command], capture_output=True, text=True, timeout=1800)
    log.write_text(result.stdout + result.stderr)
    entry = dict(source=rel(source), sourceSHA256=digest(source), object=rel(obj),
                 compiled=result.returncode == 0, log=rel(log),
                 warningCount=result.stderr.count('warning:'),
                 errors=[s.replace(str(ROOT) + '/', '') for s in result.stderr.splitlines() if 'error:' in s])
    if result.returncode == 0:
        entry.update(objectSHA256=digest(obj), dependencies=dependencies(dep))
        imports = set(capture(['xcrun', 'nm', '-u', obj]).split())
        entry['privateImports'] = sorted(imports & PRIVATE_IMPORTS)
        # Only the selector table counts; function names may mention these words.
        selectors = set(capture(['xcrun', 'otool', '-v', '-s', '__TEXT', '__objc_methname', obj]).split())
        entry['privateSelectors'] = [s.decode() for s in PRIVATE_SELECTORS if s.decode() in selectors]
    return entry

objc = ['-x', 'objective-c', *INCLUDES]
cxx = ['-std=c++20', '-fno-rtti', *CXX_INCLUDES, *AIRCONV_DEFINES]
jobs = [(SRC / 'winemetal/unix/winemetal_unix.c', 'winemetal_unix', objc),
        (SRC / 'winemetal/unix/cache.c', 'cache', objc)]
jobs += [(SRC / 'airconv' / name, Path(name).stem, [*cxx, '-fno-exceptions']) for name in AIRCONV]
# ShaderBinary.cpp throws, so DXBCParser keeps C++ exceptions enabled.
jobs += [(DXMT / 'libs/DXBCParser' / name, 'dxbc_' + Path(name).stem, cxx)
         for name in ['BlobContainer.cpp', 'DXBCUtils.cpp', 'ShaderBinary.cpp']]
with concurrent.futures.ThreadPoolExecutor(max_workers=JOBS) as executor:
    results = list(executor.map(compile_one, jobs))
record['sources'] = results
compiled = all(r['compiled'] for r in results)
private = [r['source'] for r in results if r.get('privateImports') or r.get('privateSelectors')]
record['privateAPIReferences'] = private
record['status'] = ('COMPILED_NOT_LINKED' if compiled and not private
                    else 'PRIVATE_API_REFERENCED' if compiled else 'COMPILE_BLOCKED')
save()
for entry in results:
    print(Path(entry['source']).name, 'COMPILED' if entry['compiled'] else 'FAILED')
    for line in entry['errors'][:3]:
        print(line)
print(record['status'])
if record['status'] != 'COMPILED_NOT_LINKED':
    raise SystemExit(1)
