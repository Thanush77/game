#!/usr/bin/env python3
"""Build pinned synchronization/network/audio sources for the native Wine link audit.

No installation, runtime claim, prebuilt libraries, or suppressed compiler
errors. The Darwin feature configuration is still a diagnostic input.
"""
from pathlib import Path
from datetime import datetime, timezone
import concurrent.futures
import hashlib
import json
import subprocess

ROOT = Path(__file__).resolve().parents[1]
MADEIRA = ROOT / 'ThirdParty/downloads/madeira'
WINE = MADEIRA / 'wine'
BRIDGE = MADEIRA / 'build/ntdll-unix'
CONFIG = WINE / 'build-arm64ec/include'
OUT = ROOT / 'ThirdParty/build/wine-ios-support'
REPORT = ROOT / 'Reports/wine-ios-support-build.json'
OUT.mkdir(parents=True, exist_ok=True)


def capture(command):
    return subprocess.check_output(command, text=True).strip()


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


pins = [(MADEIRA, '8c050d03f4d89096e1e2e2c8bb44479fffd86619'),
        (WINE, '723d1bf5132768276cea9bc35ab59c83557bb5fb')]
for repo, pin in pins:
    if capture(['git', '-C', str(repo), 'rev-parse', 'HEAD']) != pin:
        raise SystemExit('Unexpected source pin: ' + str(repo))
for repo, paths in [(MADEIRA, ['build/madsync', 'build/madeira_cfg.h',
                             'build/ntdll-unix/audio_null_ios.c']),
                    (WINE, ['dlls/ws2_32'])]:
    if capture(['git', '-C', str(repo), 'diff', 'HEAD', '--', *paths]):
        raise SystemExit('Unrecorded support source edits; refusing to build.')
network_patch = ROOT / 'ThirdParty/patches/wine-ios-nsi-bridge.patch'
network_diff = subprocess.check_output(['git', '-C', str(MADEIRA), 'diff', '--binary', 'HEAD',
                                       '--', 'build/ntdll-unix/nsi_unixlib_ios.c'])
if network_diff != network_patch.read_bytes():
    raise SystemExit('NSI bridge differs from its recorded patch.')

sdk = capture(['xcrun', '--sdk', 'iphoneos', '--show-sdk-path'])
clang = capture(['xcrun', '--sdk', 'iphoneos', '--find', 'clang'])
flags = ['-target', 'arm64-apple-ios17.0', '-isysroot', sdk, '-O2', '-fPIC',
         '-fvisibility=hidden', '-fno-strict-aliasing', '-ferror-limit=8',
         '-include', str(CONFIG / 'config.h'),
         '-include', str(BRIDGE / 'shims/wine_ios_exit.h'),
         '-DHAVE_LINUX_NTSYNC_H=1', '-D__WINESRC__', '-D_NTSYSTEM_',
         '-D_ACRTIMP=', '-DWINBASEAPI=', '-DWINE_UNIX_LIB', '-DWINE_IOS=1']
for path in [BRIDGE / 'shims', MADEIRA / 'build/madsync', CONFIG, WINE / 'include']:
    flags += ['-I', str(path)]
sources = [
    ('madsync', MADEIRA / 'build/madsync/madsync.c', []),
    ('nsi_unixlib_ios', BRIDGE / 'nsi_unixlib_ios.c', []),
    ('nsi_network_ios', ROOT / 'ThirdParty/Compat/WineIOSNetwork.c', ['-fblocks']),
    ('cooperative_context_ios', ROOT / 'ThirdParty/Compat/WineIOSCooperativeContext.c', []),
    ('audio_null_ios', BRIDGE / 'audio_null_ios.c', [
        '-include', str(ROOT / 'ThirdParty/Compat/WineIOSAudioNTDeclarations.h')]),
    ('ws2_32_unixlib', WINE / 'dlls/ws2_32/unixlib.c', [
        '-I', str(WINE / 'dlls/ws2_32'),
        '-D__wine_unix_call_funcs=ws2_32_unix_call_funcs',
        '-D__wine_unix_call_wow64_funcs=ws2_32_unix_call_wow64_funcs']),
]


def compile_one(item):
    name, source, extra = item
    obj = OUT / (name + '.o')
    dep = OUT / (name + '.d')
    obj.unlink(missing_ok=True)
    dep.unlink(missing_ok=True)
    command = [clang, *flags, *extra, '-MMD', '-MF', str(dep),
               '-c', str(source), '-o', str(obj)]
    result = subprocess.run(command, capture_output=True, text=True, timeout=90)
    log = OUT / (name + '.log')
    log.write_text(result.stdout + result.stderr)
    dependencies = {}
    if result.returncode == 0:
        # Our checkout paths contain no spaces. Record all non-system headers
        # emitted by clang so the link check rejects stale support objects.
        for name in dep.read_text().replace('\\\n', ' ').split(':', 1)[1].split():
            path = Path(name).resolve()
            dependencies[str(path.relative_to(ROOT))] = digest(path)
    return dict(source=str(source.relative_to(ROOT)), sourceSHA256=digest(source),
                object=str(obj.relative_to(ROOT)), compiled=result.returncode == 0,
                objectSHA256=digest(obj) if result.returncode == 0 else None,
                dependencies=dependencies,
                command=[s.replace(str(ROOT) + '/', '') for s in command],
                errors=[s.replace(str(ROOT) + '/', '') for s in result.stderr.splitlines()
                        if 'error:' in s], log=str(log.relative_to(ROOT)))


record = dict(checkedAtUTC=datetime.now(timezone.utc).isoformat(), status='RUNNING',
              scope='iOS ARM64 synchronization, networking and audio objects; no execution',
              candidateCommit=pins[0][1], wineCommit=pins[1][1],
              reusedConfig='Generated Darwin config; not a validated iOS feature configuration',
              configSHA256=digest(CONFIG / 'config.h'), compilerErrorsSuppressed=False,
              sdkVersion=capture(['xcrun', '--sdk', 'iphoneos', '--show-sdk-version']),
              compilerVersion=capture([clang, '--version']).splitlines()[0],
              deployed=False, executed=False,
              audioCaveat='Upstream RemoteIO driver can fall back to silent output; neither path tested here')
REPORT.write_text(json.dumps(record, indent=2) + '\n')
# The source avoids Wine COM headers. Verify its two added native declarations
# against the real Wine prototypes before compiling any objects.
declarations = ROOT / 'ThirdParty/Compat/WineIOSAudioNTDeclarations.h'
abi_source = ('#include <stdarg.h>\n#include "windef.h"\n#include "winternl.h"\n'
              '#include "' + str(declarations) + '"\n')
abi_command = [clang, '-target', 'arm64-apple-ios17.0', '-isysroot', sdk,
               '-Werror', '-DWINE_UNIX_LIB', '-D__WINESRC__', '-D_NTSYSTEM_',
               '-I', str(CONFIG), '-I', str(WINE / 'include'),
               '-x', 'c', '-fsyntax-only', '-']
abi = subprocess.run(abi_command, input=abi_source, text=True, capture_output=True, timeout=90)
(ROOT / 'Reports/local/wine-audio-declarations.log').write_text(abi.stdout + abi.stderr)
record['audioDeclarationsMatchWineHeaders'] = abi.returncode == 0
if abi.returncode:
    record['status'] = 'AUDIO_DECLARATION_MISMATCH'
    REPORT.write_text(json.dumps(record, indent=2) + '\n')
    raise SystemExit('Audio declarations do not match the pinned Wine headers.')
with concurrent.futures.ThreadPoolExecutor(max_workers=2) as executor:
    results = list(executor.map(compile_one, sources))
record.update(status='COMPILED_NOT_LINKED' if all(r['compiled'] for r in results)
              else 'COMPILE_BLOCKED', sources=results)
REPORT.write_text(json.dumps(record, indent=2) + '\n')
for entry in results:
    print(Path(entry['source']).name, 'COMPILED' if entry['compiled'] else 'FAILED')
    for error in entry['errors'][:3]:
        print(error)
if record['status'] != 'COMPILED_NOT_LINKED':
    raise SystemExit(1)
