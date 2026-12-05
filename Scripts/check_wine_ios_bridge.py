#!/usr/bin/env python3
"""Compile selected existing Wine iOS bridge sources; never execute/deploy.

Diagnostic build with the existing generated Darwin config. This is not an
iOS feature-configuration validation or a successful complete Wine link.
Compiler/API availability errors remain errors.
"""
import concurrent.futures
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parents[1]
MADEIRA = ROOT / 'ThirdParty/downloads/madeira'
WINE = MADEIRA / 'wine'
CONFIG = WINE / 'build-arm64ec/include'
BRIDGE = MADEIRA / 'build/ntdll-unix'
OUT = ROOT / 'ThirdParty/build/wine-ios-bridge-check'
parser = argparse.ArgumentParser()
mode = parser.add_mutually_exclusive_group()
mode.add_argument('--public-memory-read', action='store_true', help='Use tested public SDK adapter for in-process diagnostic reads.')
mode.add_argument('--public-vm', action='store_true', help='Use recorded native-source fixes and public SDK virtual-memory adapters.')
parser.add_argument('--full-core', action='store_true', help='Compile all 22 native NTDLL core sources, not just the six bridge files; requires --public-vm.')
args = parser.parse_args()
if args.full_core and not args.public_vm:
    parser.error('--full-core requires --public-vm')
OUT = OUT / ('public-vm' if args.public_vm else ('public-memory' if args.public_memory_read else 'baseline'))
if args.full_core:
    OUT = OUT / 'full-core'
OUT.mkdir(parents=True, exist_ok=True)

def capture(command):
    return subprocess.check_output(command, text=True).strip()

assert capture(['git', '-C', str(WINE), 'rev-parse', 'HEAD']) == '723d1bf5132768276cea9bc35ab59c83557bb5fb'
assert capture(['git', '-C', str(MADEIRA), 'rev-parse', 'HEAD']) == '8c050d03f4d89096e1e2e2c8bb44479fffd86619'
patch_path = ROOT / 'ThirdParty/patches/wine-ios-native-bridge.patch'
bridge_diff = subprocess.check_output(['git', '-C', str(MADEIRA), 'diff', '--', 'build/ntdll-unix'])
if args.public_vm:
    if bridge_diff != patch_path.read_bytes():
        raise SystemExit('Native bridge edits differ from the recorded patch.')
elif bridge_diff:
    raise SystemExit('Baseline modes require pristine native sources; use --public-vm for the recorded patched checkout.')
system_patch = ROOT / 'ThirdParty/patches/wine-ios-system-platform.patch'
if args.full_core:
    system_diff = subprocess.check_output(['git', '-C', str(WINE), 'diff', 'HEAD', '--', 'dlls/ntdll/unix/system.c'])
    if system_diff != system_patch.read_bytes():
        raise SystemExit('System platform guards differ from the recorded patch.')
sdk = capture(['xcrun', '--sdk', 'iphoneos', '--show-sdk-path'])
clang = capture(['xcrun', '--sdk', 'iphoneos', '--find', 'clang'])
flags = ['-target', 'arm64-apple-ios17.0', '-isysroot', sdk, '-O2', '-fPIC',
         '-fvisibility=hidden', '-fno-strict-aliasing',
         '-include', str(CONFIG / 'config.h'),
         '-include', str(ROOT / 'ThirdParty/Compat/WineIOSConfig.h'),
         '-include', str(BRIDGE / 'shims/wine_ios_exit.h')]
if args.public_memory_read:
    flags += ['-include', str(ROOT / 'ThirdParty/Compat/WineIOSMemoryRead.h')]
if args.public_vm:
    flags += ['-include', str(ROOT / 'ThirdParty/Compat/WineIOSVirtualMemory.h')]
for path in [BRIDGE / 'shims', MADEIRA / 'build/madsync',
             ROOT / 'ThirdParty/Compat',
             WINE / 'build-arm64ec/dlls/ntdll', WINE / 'dlls/ntdll',
             WINE / 'dlls/ntdll/unix', CONFIG, WINE / 'include']:
    flags += ['-I', str(path)]
flags += ['-DHAVE_LINUX_NTSYNC_H=1', '-D__WINESRC__', '-DLTC_NO_PROTOTYPES',
          '-DLTC_SOURCE', '-D_NTSYSTEM_', '-D_ACRTIMP=', '-DWINBASEAPI=',
          '-DBINDIR="/usr/local/bin"', '-DLIBDIR="/usr/local/lib"',
          '-DDATADIR="/usr/local/share"', '-DSYSTEMDLLPATH=""',
          '-DWINE_UNIX_LIB', '-DWINE_IOS=1',
          '-Dget_thread_context=ntdll_get_thread_context',
          '-Dset_thread_context=ntdll_set_thread_context', '-ferror-limit=12']

sources = [BRIDGE / name for name in ['loader_ios.c', 'virtual_ios.c',
           'thread_ios.c', 'signal_arm64_ios.c', 'server_ios.c', 'process_ios.c']]
if args.full_core:
    replacements = {name: BRIDGE / (name + '_ios.c') for name in
                    ['loader', 'process', 'server', 'env', 'virtual', 'signal_arm64', 'thread']}
    replacements['cdrom'] = BRIDGE / 'cdrom_stub.c'
    sources = [replacements.get(source.stem, source)
               for source in sorted((WINE / 'dlls/ntdll/unix').glob('*.c'))]
    if len(sources) != 22:
        raise SystemExit('Pinned native NTDLL source manifest changed.')

def compile_one(source):
    output = OUT / (source.stem + '.o')
    output.unlink(missing_ok=True)
    result = subprocess.run([clang, *flags, '-c', str(source), '-o', str(output)],
                            capture_output=True, text=True, timeout=90)
    log = OUT / (source.stem + '.log')
    log.write_text(result.stdout + result.stderr)
    undefined = capture(['xcrun', 'nm', '-u', str(output)]).splitlines() if result.returncode == 0 else []
    if (args.public_memory_read or args.public_vm) and result.returncode == 0 and any(line.strip() == '_mach_vm_read_overwrite' for line in undefined):
        raise RuntimeError('Unsupported memory-read symbol remains in ' + source.name)
    if args.public_vm and any(line.strip().startswith('_mach_vm_') for line in undefined):
        raise RuntimeError('Unsupported VM symbol remains in ' + source.name)
    return dict(source=str(source.relative_to(ROOT)),
                sourceSHA256=hashlib.sha256(source.read_bytes()).hexdigest(),
                compiled=result.returncode == 0, exitCode=result.returncode,
                errors=[line.replace(str(ROOT) + '/', '') for line in result.stderr.splitlines() if 'error:' in line],
                publicVMReadReferenced=any(line.strip() == '_vm_read_overwrite' for line in undefined),
                publicVMSymbols=[line.strip() for line in undefined if line.strip().startswith('_vm_')],
                objectSHA256=hashlib.sha256(output.read_bytes()).hexdigest() if result.returncode == 0 else None,
                log=str(log.relative_to(ROOT)))

with concurrent.futures.ThreadPoolExecutor(max_workers=2) as executor:
    results = list(executor.map(compile_one, sources))
report = dict(checkedAtUTC=datetime.now(timezone.utc).isoformat(),
              scope='Compile-only native iOS Wine bridge source check',
              reusedConfig='Existing generated Darwin config; not a validated iOS configuration',
              configSHA256=hashlib.sha256((CONFIG / 'config.h').read_bytes()).hexdigest(),
              iosConfigOverrideSHA256=hashlib.sha256((ROOT / 'ThirdParty/Compat/WineIOSConfig.h').read_bytes()).hexdigest(),
              result='COMPILED_NOT_LINKED' if all(r['compiled'] for r in results) else 'COMPILE_BLOCKED',
              deployed=False, executed=False, compilerErrorsSuppressed=False, sources=results)
report['publicMemoryReadAdapter'] = args.public_memory_read or args.public_vm
report['publicVirtualMemoryAdapter'] = args.public_vm
if args.public_vm:
    report['patchSHA256'] = hashlib.sha256(patch_path.read_bytes()).hexdigest()
    report['pageRangeAdapterSHA256'] = hashlib.sha256((ROOT / 'ThirdParty/Compat/WineIOSPageRange.h').read_bytes()).hexdigest()
    report['gtaNullWriteExperimentSHA256'] = hashlib.sha256((ROOT / 'ThirdParty/Compat/GTANullWriteExperiment.h').read_bytes()).hexdigest()
    report['contextAddressAdapterSHA256'] = hashlib.sha256((ROOT / 'ThirdParty/Compat/WineIOSContextAddress.h').read_bytes()).hexdigest()
    report['adapterSHA256'] = hashlib.sha256((ROOT / 'ThirdParty/Compat/WineIOSVirtualMemory.h').read_bytes()).hexdigest()
suffix = '-public-vm' if args.public_vm else ('-public-memory' if args.public_memory_read else '')
if args.full_core:
    suffix += '-full-core'
    report['systemPlatformPatchSHA256'] = hashlib.sha256(system_patch.read_bytes()).hexdigest()
    report['systemPlatformCaveat'] = 'iOS uses existing generic Wine firmware tables; battery query returns STATUS_NOT_IMPLEMENTED, no physical battery/firmware data promised'
    report['scope'] = 'All 22 NTDLL native core sources; optional crypto/font/audio/NSI and app/server linkage not included'
(ROOT / ('Reports/wine-ios-bridge-check' + suffix + '.json')).write_text(json.dumps(report, indent=2) + '\n')
for r in results:
    print(Path(r['source']).name, 'COMPILED' if r['compiled'] else 'FAILED')
    for error in r['errors'][:2]: print(error)
if not all(r['compiled'] for r in results):
    raise SystemExit(1)
