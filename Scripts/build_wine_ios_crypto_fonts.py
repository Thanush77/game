#!/usr/bin/env python3
"""Build real crypto/font Unix bindings with pinned iOS dependencies."""
from pathlib import Path
from datetime import datetime, timezone
import concurrent.futures
import hashlib
import json
import re
import subprocess

ROOT = Path(__file__).resolve().parents[1]
MADEIRA = ROOT / 'ThirdParty/downloads/madeira'
WINE = MADEIRA / 'wine'
BRIDGE = MADEIRA / 'build/ntdll-unix'
CRYPTO = MADEIRA / 'build/crypto-unix'
CONFIG = WINE / 'build-arm64ec/include'
FREETYPE = ROOT / 'ThirdParty/downloads/freetype'
FTBUILD = ROOT / 'ThirdParty/build/freetype-ios'
OUT = ROOT / 'ThirdParty/build/wine-ios-crypto-fonts'
REPORT = ROOT / 'Reports/wine-ios-crypto-fonts-build.json'
OUT.mkdir(parents=True, exist_ok=True)

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def capture(command):
    return subprocess.check_output(command, text=True).strip()

for repo, pin in [(MADEIRA, '8c050d03f4d89096e1e2e2c8bb44479fffd86619'),
                  (WINE, '723d1bf5132768276cea9bc35ab59c83557bb5fb'),
                  (FREETYPE, '42608f77f20749dd6ddc9e0536788eaad70ea4b5')]:
    if capture(['git', '-C', str(repo), 'rev-parse', 'HEAD']) != pin:
        raise SystemExit('Unexpected source version: ' + str(repo))
for repo, scope in [(MADEIRA, ['build/crypto-unix', 'build/ntdll-unix/dwrite_freetype_ios.c']),
                    (WINE, ['dlls/bcrypt', 'dlls/crypt32', 'dlls/secur32', 'dlls/dwrite']),
                    (FREETYPE, [])]:
    if capture(['git', '-C', str(repo), 'diff', 'HEAD', '--', *scope]):
        raise SystemExit('Unrecorded dependency edits: ' + str(repo))
crypto = json.loads((ROOT / 'Reports/wine-crypto-dependencies.json').read_text())
for entry in crypto['libraries']:
    if digest(ROOT / entry['path']) != entry['sha256']:
        raise SystemExit('Crypto archive changed since audit.')
for name, expected in crypto['headers'].items():
    if digest(ROOT / name) != expected:
        raise SystemExit('Crypto header changed since audit.')
sdk = capture(['xcrun', '--sdk', 'iphoneos', '--show-sdk-path'])
clang = capture(['xcrun', '--sdk', 'iphoneos', '--find', 'clang'])
cmake = str(ROOT / '.venv/bin/cmake')
configure = [cmake, '-S', str(FREETYPE), '-B', str(FTBUILD), '-G', 'Unix Makefiles',
             '-DCMAKE_SYSTEM_NAME=iOS', '-DCMAKE_OSX_ARCHITECTURES=arm64',
             '-DCMAKE_OSX_DEPLOYMENT_TARGET=17.0', '-DCMAKE_OSX_SYSROOT=iphoneos',
             '-DCMAKE_BUILD_TYPE=Release', '-DBUILD_SHARED_LIBS=OFF']
configure += ['-DFT_DISABLE_' + dep + '=ON' for dep in ['ZLIB', 'BZIP2', 'PNG', 'HARFBUZZ', 'BROTLI']]
for command, name in [(configure, 'freetype-configure.log'),
                      ([cmake, '--build', str(FTBUILD), '--parallel', '2'], 'freetype-build.log')]:
    with (ROOT / 'Reports/local' / name).open('w') as log:
        subprocess.run(command, stdout=log, stderr=subprocess.STDOUT, check=True)
# Wine's IDL headers are shared by dwrite and Win32u. Generate absent public
# headers through the pinned WIDL tool rather than copying SDK declarations.
wine_build = WINE / 'build-arm64ec'
header_targets = sorted(set(re.findall(r'^(include/[A-Za-z0-9_.-]+\.h):',
                                       (wine_build / 'Makefile').read_text(), re.M)))
missing = [name for name in header_targets if not (wine_build / name).exists()]
if missing:
    with (ROOT / 'Reports/local/wine-public-headers.log').open('w') as log:
        subprocess.run(['make', '-j2', *missing], cwd=wine_build,
                       stdout=log, stderr=subprocess.STDOUT, check=True)
flags = ['-target', 'arm64-apple-ios17.0', '-isysroot', sdk, '-O2', '-fPIC',
         '-fvisibility=hidden', '-fno-strict-aliasing', '-ferror-limit=8',
         '-include', str(CONFIG / 'config.h'),
         '-D__WINESRC__', '-D_NTSYSTEM_', '-D_ACRTIMP=', '-DWINBASEAPI=',
         '-DWINE_UNIX_LIB', '-DWINE_IOS=1', '-I', str(CONFIG), '-I', str(WINE / 'include')]
crypto_flags = ['-DHAVE_GNUTLS_CIPHER_INIT=1', '-DSONAME_LIBGNUTLS="libgnutls.a"',
                '-I', str(ROOT / 'ThirdParty/build/wine-crypto-headers/include'),
                '-include', str(CRYPTO / 'ios_gnutls_shim.h')]
sources = [
    ('bcrypt', WINE / 'dlls/bcrypt/gnutls.c', crypto_flags + ['-I', str(WINE / 'dlls/bcrypt')]),
    ('secur32', WINE / 'dlls/secur32/schannel_gnutls.c', crypto_flags + ['-I', str(WINE / 'dlls/secur32')]),
    ('crypt32', CRYPTO / 'crypt32_unixlib_ios.c', crypto_flags + ['-I', str(WINE / 'dlls/crypt32')]),
    ('dwrite', BRIDGE / 'dwrite_freetype_ios.c', ['-I', str(WINE / 'dlls/dwrite'),
                                             '-I', str(FREETYPE / 'include'), '-I', str(FTBUILD / 'include')]),
    ('gnutls_symtab', CRYPTO / 'gnutls_symtab_ios.c', []),
]
# Fail before compilation if the committed static resolver misses a required
# symbol. Optional Wine imports may legitimately be absent.
resolver = (CRYPTO / 'gnutls_symtab_ios.c').read_text()
resolved = set(re.findall(r'\{ "(gnutls_[\w]+)"', resolver))
required = set()
for _, source, _ in sources[:3]:
    required.update(re.findall(r'LOAD_FUNCPTR\(\s*(gnutls_\w+)\s*\)', source.read_text()))
available_text = capture(['xcrun', 'nm', '-gU', str(ROOT / crypto['libraries'][0]['path'])])
available = set(re.findall(r'\b_(gnutls_\w+)\b', available_text))
if required - resolved or resolved - available:
    raise SystemExit('Static GnuTLS resolver mismatch: ' + str(sorted((required - resolved) | (resolved - available))))

def compile_one(item):
    name, source, extra = item
    obj, dep = OUT / (name + '.o'), OUT / (name + '.d')
    obj.unlink(missing_ok=True)
    command = [clang, *flags, *extra,
               '-D__wine_unix_call_funcs=' + name + '_unix_call_funcs',
               '-D__wine_unix_call_wow64_funcs=' + name + '_unix_call_wow64_funcs',
               '-MMD', '-MF', str(dep), '-c', str(source), '-o', str(obj)]
    result = subprocess.run(command, capture_output=True, text=True, timeout=120)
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
              scope='Real crypto and font bindings, not executed',
              gnutlsEnabled=True, requiredGnuTLSImports=len(required), staticGnuTLSExports=len(resolved),
              freetypeCommit='42608f77f20749dd6ddc9e0536788eaad70ea4b5',
              libraries=crypto['libraries'] + [dict(path=str((FTBUILD / 'libfreetype.a').relative_to(ROOT)),
                                                   sha256=digest(FTBUILD / 'libfreetype.a'), locallyBuilt=True)],
              compilerErrorsSuppressed=False, deployed=False, executed=False)
REPORT.write_text(json.dumps(record, indent=2) + '\n')
with concurrent.futures.ThreadPoolExecutor(max_workers=2) as executor:
    results = list(executor.map(compile_one, sources))
record.update(status='COMPILED_NOT_LINKED' if all(r['compiled'] for r in results) else 'COMPILE_BLOCKED', sources=results)
REPORT.write_text(json.dumps(record, indent=2) + '\n')
for entry in results:
    print(Path(entry['source']).name, 'COMPILED' if entry['compiled'] else 'FAILED')
    for line in entry['errors'][:3]: print(line)
if record['status'] != 'COMPILED_NOT_LINKED': raise SystemExit(1)
