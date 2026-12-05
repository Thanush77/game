#!/usr/bin/env python3
"""Build the pinned in-process wineserver from sources, without a base archive.

Preserves the candidate's source replacements and post-compile symbol
namespaces. Compiler errors are not suppressed. Never installs or executes.
The reused Darwin config still requires a separate iOS configuration audit.
"""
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
BRIDGE = MADEIRA / 'build/wineserver'
SHIMS = MADEIRA / 'build/ntdll-unix/shims'
CONFIG = WINE / 'build-arm64ec/include'
OUT = ROOT / 'ThirdParty/build/wineserver-ios'
OUT.mkdir(parents=True, exist_ok=True)
REPORT = ROOT / 'Reports/wineserver-ios-build.json'

def capture(command):
    return subprocess.check_output(command, text=True).strip()

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

if capture(['git', '-C', str(MADEIRA), 'rev-parse', 'HEAD']) != '8c050d03f4d89096e1e2e2c8bb44479fffd86619':
    raise SystemExit('Unexpected candidate pin.')
if capture(['git', '-C', str(WINE), 'rev-parse', 'HEAD']) != '723d1bf5132768276cea9bc35ab59c83557bb5fb':
    raise SystemExit('Unexpected Wine pin.')
server_patch = ROOT / 'ThirdParty/patches/wineserver-ios-source-build.patch'
server_diff = subprocess.check_output(['git', '-C', str(MADEIRA), 'diff', '--', 'build/wineserver'])
if not server_patch.is_file() or server_diff != server_patch.read_bytes():
    raise SystemExit('Wineserver sources differ from the recorded source-build patch.')
if capture(['git', '-C', str(WINE), 'diff', '--', 'server']):
    raise SystemExit('Unrecorded Wine server source edits; refusing to build.')
sdk = capture(['xcrun', '--sdk', 'iphoneos', '--show-sdk-path'])
clang = capture(['xcrun', '--sdk', 'iphoneos', '--find', 'clang'])
script = (BRIDGE / 'build.sh').read_text()
source_block = (WINE / 'server/Makefile.in').read_text().split('SOURCES =', 1)[1].split('UNIX_CFLAGS', 1)[0]
sources = {name: WINE / 'server' / name for name in re.findall(r'\b[\w]+\.c\b', source_block)}
patch_block = script.split('PATCHED_FILES=(', 1)[1].split('\n)', 1)[0]
for _, path, old_object in re.findall(r'^\s*"([^:]+):([^:]+):([^"\n]+)"', patch_block, re.M):
    path = path.replace('$WINE_SRC', str(WINE)).replace('$BUILD_DIR', str(BRIDGE))
    source = Path(path)
    sources[Path(old_object).stem + '.c'] = source if source.is_absolute() else BRIDGE / source
sources['wineserver_ios_kill.c'] = BRIDGE / 'wineserver_ios_kill.c'
flags = ['-target', 'arm64-apple-ios17.0', '-isysroot', sdk, '-O2', '-fPIC',
         '-DHAVE_LINUX_NTSYNC_H=1', '-D__WINESRC__', '-DWINE_IOS=1', '-Dmain=wineserver_main',
         '-DBINDIR="/usr/local/bin"', '-DDATADIR="/usr/local/share"', '-ferror-limit=8',
         '-include', str(BRIDGE / 'config_ios.h'), '-include', 'stdarg.h',
         '-include', str(BRIDGE / 'unicode_fix.h'),
         '-iquote', str(WINE / 'server')]
for path in [WINE / 'include', WINE / 'include/wine', CONFIG, WINE / 'build-arm64ec/server',
             BRIDGE, WINE / 'server', SHIMS, MADEIRA / 'build/madsync']:
    flags += ['-I', str(path)]
flags += ['-I', str(ROOT / 'ThirdParty/Compat')]

def compile_one(item):
    name, source = item
    output = OUT / (Path(name).stem + '.o')
    output.unlink(missing_ok=True)
    extra = [] if name == 'wineserver_ios_kill.c' else ['-include', str(BRIDGE / 'wineserver_ios_kill.h')]
    # Do not inject Mach namespace/macros into unrelated Wine server sources.
    if 'mach_vm_' in source.read_text():
        extra += ['-include', str(ROOT / 'ThirdParty/Compat/WineIOSVirtualMemory.h')]
    if name == 'inproc_sync.c':
        # madsync includes Darwin ioctl/queue after Wine's list header. Include
        # the system header first so Wine owns its LIST_* macro definitions.
        extra += ['-include', 'sys/ioctl.h']
    result = subprocess.run([clang, *flags, *extra, '-c', str(source), '-o', str(output)],
                            capture_output=True, text=True, timeout=90)
    log = OUT / (Path(name).stem + '.log')
    log.write_text(result.stdout + result.stderr)
    return dict(source=str(source.relative_to(ROOT)), sourceSHA256=digest(source),
                object=str(output.relative_to(ROOT)), compiled=result.returncode == 0,
                errors=[s.replace(str(ROOT) + '/', '') for s in result.stderr.splitlines() if 'error:' in s],
                log=str(log.relative_to(ROOT)))

report = dict(checkedAtUTC=datetime.now(timezone.utc).isoformat(), status='RUNNING',
              scope='Native iOS wineserver source build; no app linkage/execution',
              sourceCommit='723d1bf5132768276cea9bc35ab59c83557bb5fb',
              candidateCommit='8c050d03f4d89096e1e2e2c8bb44479fffd86619',
              reusedConfig='Generated Darwin config; not a validated iOS feature configuration',
              configSHA256=digest(CONFIG / 'config.h'), usedPrebuiltBaseArchive=False,
              patchSHA256=digest(server_patch),
              contextAddressAdapterSHA256=digest(ROOT / 'ThirdParty/Compat/WineIOSContextAddress.h'),
              compilerErrorsSuppressed=False, deployed=False, executed=False)
REPORT.write_text(json.dumps(report, indent=2) + '\n')
with concurrent.futures.ThreadPoolExecutor(max_workers=2) as executor:
    results = list(executor.map(compile_one, sorted(sources.items())))
report.update(status='OBJECTS_COMPILED' if all(r['compiled'] for r in results) else 'COMPILE_BLOCKED', sources=results)
REPORT.write_text(json.dumps(report, indent=2) + '\n')
for result in results:
    print(Path(result['source']).name, 'COMPILED' if result['compiled'] else 'FAILED')
    for error in result['errors'][:2]: print(error)
if report['status'] != 'OBJECTS_COMPILED':
    raise SystemExit(1)

# Archive creation follows only after all sources compile and a verified
# symbol-renaming tool is available. No stale/prebuilt objects are imported.
collisions = script.split('COLLISIONS=(', 1)[1].split('\n)', 1)[0]
names = []
for line in collisions.splitlines():
    names.extend(line.split('#', 1)[0].split())
# The client receives these values from a server reply. They are distinct
# globals in desktop Wine's separate processes and must remain distinct here.
names += ['supported_machines_count', 'native_machine', 'server_start_time']
tools = sorted((ROOT / 'ThirdParty').glob('**/bin/llvm-objcopy'))
if not tools:
    report.update(status='OBJECTS_COMPILED_NAMESPACE_TOOL_MISSING')
    REPORT.write_text(json.dumps(report, indent=2) + '\n')
    raise SystemExit('Native objects compiled; llvm-objcopy is required for namespace isolation.')
objcopy = tools[0]
renames = [arg for name in names for arg in ['--redefine-sym', '_' + name + '=_ws_' + name]]
objects = [ROOT / r['object'] for r in results]
for obj in objects:
    subprocess.run([str(objcopy), *renames, str(obj)], check=True, capture_output=True)
archive = OUT / 'libwineserver_ios.a'
archive.unlink(missing_ok=True)
subprocess.run(['xcrun', 'libtool', '-static', '-o', str(archive), *map(str, objects)], check=True, capture_output=True)
report.update(status='ARCHIVE_BUILT_NOT_LINKED', archive=str(archive.relative_to(ROOT)),
              archiveSHA256=digest(archive), namespacedSymbols=names,
              objcopyToolSHA256=digest(objcopy))
for result, obj in zip(results, objects): result['objectSHA256'] = digest(obj)
REPORT.write_text(json.dumps(report, indent=2) + '\n')
print('Built native wineserver source archive; execution not established.')
