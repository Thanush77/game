#!/usr/bin/env python3
"""Combine verified native objects and check real unresolved dependencies.

No placeholder definitions or dynamic-lookup linker suppression. A successful
relocatable link is not a loadable runtime. The final strict dylib link must
resolve every import before this script can call it linked.
"""
from pathlib import Path
from datetime import datetime, timezone
import hashlib
import json
import re
import subprocess

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'ThirdParty/build/wine-ios-native-link'
OUT.mkdir(parents=True, exist_ok=True)
# DXMT emits iOS 18.0 Metal libraries and calls iOS 18 Metal APIs.
IOS_MINIMUM = '18.0'
core = json.loads((ROOT / 'Reports/wine-ios-bridge-check-public-vm-full-core.json').read_text())
server = json.loads((ROOT / 'Reports/wineserver-ios-build.json').read_text())
support = json.loads((ROOT / 'Reports/wine-ios-support-build.json').read_text())
crypto_fonts = json.loads((ROOT / 'Reports/wine-ios-crypto-fonts-build.json').read_text())
win32u = json.loads((ROOT / 'Reports/win32u-ios-build.json').read_text())
lifecycle = json.loads((ROOT / 'Reports/wine-ios-lifecycle-build.json').read_text())
uikit = json.loads((ROOT / 'Reports/wine-ios-uikit-build.json').read_text())
dxmt = json.loads((ROOT / 'Reports/dxmt-ios-build.json').read_text())
llvm = json.loads((ROOT / 'Reports/llvm15-ios-build.json').read_text())
if (core['result'] != 'COMPILED_NOT_LINKED' or server['status'] != 'ARCHIVE_BUILT_NOT_LINKED'
        or support['status'] != 'COMPILED_NOT_LINKED'
        or crypto_fonts['status'] != 'COMPILED_NOT_LINKED'
        or win32u['status'] != 'COMPILED_NOT_LINKED'
        or lifecycle['status'] != 'HOST_TESTS_AND_IOS_COMPILE_PASSED'
        or uikit['status'] != 'COMPILED_NOT_LINKED'
        or dxmt['status'] != 'COMPILED_NOT_LINKED'
        or llvm['status'] != 'BUILT_NOT_LINKED'):
    raise SystemExit('All native inputs must build before linking.')

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

core_dir = ROOT / 'ThirdParty/build/wine-ios-bridge-check/public-vm/full-core'
if digest(ROOT / 'ThirdParty/Compat/WineIOSPageRange.h') != core.get('pageRangeAdapterSHA256'):
    raise SystemExit('Page-range helper changed since the native build.')
if digest(ROOT / 'ThirdParty/Compat/GTANullWriteExperiment.h') != core.get('gtaNullWriteExperimentSHA256'):
    raise SystemExit('GTA experiment guard changed since the native build.')
for report in (core, server):
    if digest(ROOT / 'ThirdParty/Compat/WineIOSContextAddress.h') != report.get('contextAddressAdapterSHA256'):
        raise SystemExit('Context address helper changed since the native build.')
core_objects = []
for entry in core['sources']:
    source = ROOT / entry['source']
    obj = core_dir / (source.stem + '.o')
    if digest(source) != entry['sourceSHA256'] or digest(obj) != entry['objectSHA256']:
        raise SystemExit('Core source/object no longer matches the build report: ' + str(source))
    core_objects.append(obj)
server_objects = []
for entry in server['sources']:
    source, obj = ROOT / entry['source'], ROOT / entry['object']
    if digest(source) != entry['sourceSHA256'] or digest(obj) != entry['objectSHA256']:
        raise SystemExit('Server source/object no longer matches the build report: ' + str(source))
    server_objects.append(obj)
support_objects = []
for entry in support['sources']:
    source, obj = ROOT / entry['source'], ROOT / entry['object']
    if digest(source) != entry['sourceSHA256'] or digest(obj) != entry['objectSHA256']:
        raise SystemExit('Support source/object no longer matches the build report: ' + str(source))
    for name, expected in entry['dependencies'].items():
        if digest(ROOT / name) != expected:
            raise SystemExit('Support header no longer matches the build report: ' + name)
    support_objects.append(obj)
extension_objects = []
# UIKit and DXMT objects use hidden-visibility Wine symbols, so they must join
# the relocatable link below rather than the final dylib link.
for entry in (crypto_fonts['sources'] + win32u['sources'] + [lifecycle] + uikit['sources']
              + dxmt['sources']):
    source, obj = ROOT / entry['source'], ROOT / entry['object']
    if digest(source) != entry['sourceSHA256'] or digest(obj) != entry['objectSHA256']:
        raise SystemExit('Extension source/object changed: ' + str(source))
    for name, expected in entry['dependencies'].items():
        if digest(ROOT / name) != expected:
            raise SystemExit('Extension header changed: ' + name)
    extension_objects.append(obj)
libraries = []
for entry in crypto_fonts['libraries']:
    path = ROOT / entry['path']
    if digest(path) != entry['sha256']:
        raise SystemExit('Dependency archive changed since validation: ' + str(path))
    libraries.append(path)
crypto_font_library_count = len(libraries)
for entry in llvm['archives']:
    path = ROOT / entry['path']
    if digest(path) != entry['sha256']:
        raise SystemExit('LLVM archive changed since its build report: ' + str(path))
    libraries.append(path)
sdk = subprocess.check_output(['xcrun', '--sdk', 'iphoneos', '--show-sdk-path'], text=True).strip()
version = subprocess.check_output(['xcrun', '--sdk', 'iphoneos', '--show-sdk-version'], text=True).strip()
record = dict(checkedAtUTC=datetime.now(timezone.utc).isoformat(), status='RUNNING',
              scope='Native NTDLL core + wineserver + support, crypto/font, Win32u, lifecycle, UIKit and DXMT link check',
              iosMinimum=IOS_MINIMUM,
              coreObjectCount=len(core_objects), serverObjectCount=len(server_objects),
              supportObjectCount=len(support_objects),
              extensionObjectCount=len(extension_objects),
              cryptoFontLibraryCount=crypto_font_library_count,
              llvmArchiveCount=len(llvm['archives']),
              graphicsDriverExecuted=False,
              supportBuildReportSHA256=digest(ROOT / 'Reports/wine-ios-support-build.json'),
              dxmtBuildReportSHA256=digest(ROOT / 'Reports/dxmt-ios-build.json'),
              configCaveat=core['reusedConfig'], deployed=False, executed=False,
              undefinedSymbolsSuppressed=False, placeholderDefinitionsAdded=False,
              sourcesVerifiedAgainstBuildReports=True)
report = ROOT / 'Reports/wine-ios-native-link.json'

def save():
    report.write_text(json.dumps(record, indent=2) + '\n')

def run(command, name):
    result = subprocess.run(command, capture_output=True, text=True, timeout=900)
    log = ROOT / 'Reports/local' / name
    log.write_text(result.stdout + result.stderr)
    return result, str(log.relative_to(ROOT))

save()
archive = OUT / 'libntdll_core_ios.a'
archive.unlink(missing_ok=True)
result, log = run(['xcrun', 'libtool', '-static', '-o', str(archive), *map(str, core_objects)], 'wine-ntdll-core-archive.log')
if result.returncode:
    record.update(status='ARCHIVE_FAILED', log=log); save(); raise SystemExit(1)
record.update(coreArchive=str(archive.relative_to(ROOT)), coreArchiveSHA256=digest(archive))
combined = OUT / 'native-core-and-server.o'
combined.unlink(missing_ok=True)
result, log = run(['xcrun', 'ld', '-r', '-arch', 'arm64', '-platform_version', 'ios', IOS_MINIMUM, version,
                   '-syslibroot', sdk, '-o', str(combined),
                   *map(str, core_objects + server_objects + support_objects + extension_objects)],
                  'wine-ios-native-combine.log')
record.update(relocatableLinkPassed=result.returncode == 0, relocatableLog=log)
if result.returncode:
    record.update(status='RELOCATABLE_LINK_FAILED'); save(); raise SystemExit(1)
record['combinedSHA256'] = digest(combined)
symbols = subprocess.check_output(['xcrun', 'nm', '-u', str(combined)], text=True)
record['combinedUnresolvedImportCount'] = len(symbols.splitlines())
unexpected = [s.strip() for s in symbols.splitlines() if s.strip().startswith('_mach_vm_')]
record['unsupportedMachVMImports'] = unexpected
if unexpected:
    record.update(status='UNSUPPORTED_VM_IMPORTS'); save(); raise SystemExit(1)

system_flags = ['-framework', 'Foundation', '-framework', 'CoreFoundation', '-framework', 'Network',
                '-framework', 'Security', '-framework', 'SystemConfiguration', '-lresolv', '-liconv',
                '-framework', 'AudioToolbox', '-framework', 'CoreText', '-framework', 'CoreGraphics',
                '-framework', 'ImageIO', '-framework', 'QuartzCore', '-framework', 'Metal',
                '-framework', 'MetalFX', '-framework', 'UIKit', '-framework', 'GameController',
                '-lsqlite3', '-lc++']
# What an app target needs to link this runtime statically, in link order.
record.update(appLinkInputs=[str(p.relative_to(ROOT)) for p in [combined, *libraries]],
              appLinkFlags=system_flags)
library = OUT / 'libWineNativeCheck.dylib'
library.unlink(missing_ok=True)
result, log = run(['xcrun', '--sdk', 'iphoneos', 'clang', '-target', f'arm64-apple-ios{IOS_MINIMUM}',
                   '-isysroot', sdk, '-dynamiclib', '-Wl,-undefined,error',
                   str(combined), *map(str, libraries), *system_flags,
                   '-o', str(library)], 'wine-ios-native-strict-link.log')
record.update(strictLinkPassed=result.returncode == 0, strictLinkLog=log,
              status='LINKED_NOT_EXECUTED' if result.returncode == 0 else 'LINK_BLOCKED',
              missingSymbols=re.findall(r'^\s+"([^"\n]+)", referenced from:', result.stderr, re.M))
if result.returncode == 0:
    record['librarySHA256'] = digest(library)
save()
print('Core archive built; combined native objects:', len(core_objects) + len(server_objects) + len(support_objects) + len(extension_objects))
print(record['status'] + ': ' + str(len(record['missingSymbols'])) + ' unresolved symbols')
if result.returncode: raise SystemExit(1)
