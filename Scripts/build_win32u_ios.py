#!/usr/bin/env python3
"""Compile the pinned Win32u/GDI Unix sources for iPhone with real FreeType."""
from pathlib import Path
from datetime import datetime, timezone
import argparse
import concurrent.futures
import hashlib
import json
import subprocess

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'ThirdParty/downloads/madeira'
WINE = BASE / 'wine'
BRIDGE = BASE / 'build/win32u-unix'
CONFIG = WINE / 'build-arm64ec/include'
OUT = ROOT / 'ThirdParty/build/win32u-ios'
REPORT = ROOT / 'Reports/win32u-ios-build.json'
PATCH = ROOT / 'ThirdParty/patches/wine-ios-win32u.patch'
OUT.mkdir(parents=True, exist_ok=True)
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--incremental', action='store_true',
                    help='Reuse only objects whose source, object and every recorded header hash still match.')
args = parser.parse_args()
previous = json.loads(REPORT.read_text()) if args.incremental and REPORT.exists() else {}
previous_sources = {entry['source']: entry for entry in previous.get('sources', [])}

def capture(command):
    return subprocess.check_output(command, text=True).strip()

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

for repo, pin, scopes in [(BASE, '8c050d03f4d89096e1e2e2c8bb44479fffd86619', ['build/win32u-unix']),
                          (WINE, '723d1bf5132768276cea9bc35ab59c83557bb5fb', ['dlls/win32u'])]:
    if capture(['git', '-C', str(repo), 'rev-parse', 'HEAD']) != pin:
        raise SystemExit('Unexpected source pin.')
    diff = subprocess.check_output(['git', '-C', str(repo), 'diff', 'HEAD', '--', *scopes])
    expected = PATCH.read_bytes() if repo == BASE else b''
    if diff != expected:
        raise SystemExit('Unrecorded Win32u changes.')
sdk = capture(['xcrun', '--sdk', 'iphoneos', '--show-sdk-path'])
clang = capture(['xcrun', '--sdk', 'iphoneos', '--find', 'clang'])
flags = ['-target', 'arm64-apple-ios17.0', '-isysroot', sdk, '-O2', '-fPIC',
         '-fvisibility=hidden', '-fno-strict-aliasing', '-ferror-limit=5',
         '-include', str(BRIDGE / 'config_ios.h'),
         '-include', str(BASE / 'build/ntdll-unix/shims/wine_ios_exit.h'),
         '-D__WINESRC__', '-D_WIN32U_', '-D_ACRTIMP=', '-DWINBASEAPI=',
         '-DSYSTEMDLLPATH=""', '-DWINE_UNIX_LIB', '-DWINE_IOS=1',
         '-D__wine_unix_lib_init=win32u_unix_lib_init']
for path in [BRIDGE, CONFIG, BASE / 'build/ntdll-unix/shims', WINE / 'build-arm64ec/dlls/win32u',
             WINE / 'dlls/win32u', WINE / 'include', ROOT / 'ThirdParty/build/freetype-ios/include',
             ROOT / 'ThirdParty/downloads/freetype/include']:
    flags += ['-I', str(path)]
compile_configuration = hashlib.sha256(json.dumps({
    'compiler': capture([clang, '--version']), 'sdk': sdk, 'flags': flags
}, sort_keys=True).encode()).hexdigest()
replacements = {'class', 'winstation', 'sysparams', 'defwnd', 'driver', 'message', 'freetype'}
sources = []
for source in sorted((WINE / 'dlls/win32u').glob('*.c')) + sorted((WINE / 'dlls/win32u/dibdrv').glob('*.c')):
    if source.name == 'main.c':
        continue
    name = ('dibdrv_' if source.parent.name == 'dibdrv' else '') + source.stem
    if name in replacements:
        source = BRIDGE / (name + '_ios.c')
    sources.append((name, source))

def compile_one(item):
    name, source = item
    obj, dep = OUT / (name + '.o'), OUT / (name + '.d')
    old = previous_sources.get(str(source.relative_to(ROOT)))
    if (previous.get('compileConfigurationSHA256') == compile_configuration and
            old and old.get('compiled') and old.get('dependencies') and obj.is_file()):
        try:
            reusable = (digest(source) == old['sourceSHA256'] and
                        digest(obj) == old['objectSHA256'] and
                        all(digest(ROOT / path) == sha for path, sha in old['dependencies'].items()))
        except (OSError, KeyError):
            reusable = False
        if reusable:
            return {**old, 'reusedVerifiedObject': True}
    obj.unlink(missing_ok=True)
    command = [clang, *flags, '-MMD', '-MF', str(dep), '-c', str(source), '-o', str(obj)]
    result = subprocess.run(command, capture_output=True, text=True, timeout=180)
    log = OUT / (name + '.log')
    log.write_text(result.stdout + result.stderr)
    deps = {}
    if result.returncode == 0:
        for name in dep.read_text().replace('\\\n', ' ').split(':', 1)[1].split():
            p = Path(name).resolve()
            deps[str(p.relative_to(ROOT))] = digest(p)
    return dict(source=str(source.relative_to(ROOT)), sourceSHA256=digest(source),
                object=str(obj.relative_to(ROOT)), compiled=result.returncode == 0,
                objectSHA256=digest(obj) if result.returncode == 0 else None,
                dependencies=deps, log=str(log.relative_to(ROOT)),
                errors=[s.replace(str(ROOT) + '/', '') for s in result.stderr.splitlines() if 'error:' in s])

record = dict(status='RUNNING', checkedAtUTC=datetime.now(timezone.utc).isoformat(),
              scope='Win32u/GDI native compile only; UIKit driver and guest graphics not validated',
              reusedConfig='Darwin configuration plus pinned iOS overrides',
              compilerErrorsSuppressed=False, deployed=False, executed=False)
record['patchSHA256'] = digest(PATCH)
record['compileConfigurationSHA256'] = compile_configuration
REPORT.write_text(json.dumps(record, indent=2) + '\n')
with concurrent.futures.ThreadPoolExecutor(max_workers=2) as executor:
    results = list(executor.map(compile_one, sources))
record.update(status='COMPILED_NOT_LINKED' if all(r['compiled'] for r in results) else 'COMPILE_BLOCKED', sources=results)
REPORT.write_text(json.dumps(record, indent=2) + '\n')
print(sum(r['compiled'] for r in results), 'of', len(results), 'Win32u sources compiled')
if args.incremental:
    print(sum(r.get('reusedVerifiedObject', False) for r in results), 'objects reused after hash checks')
for entry in results:
    if not entry['compiled']:
        print(Path(entry['source']).name, 'FAILED')
        for line in entry['errors'][:3]: print(line)
if record['status'] != 'COMPILED_NOT_LINKED': raise SystemExit(1)
