#!/usr/bin/env python3
"""Audit the pinned Madeira Windows-side files bundled by the Wine probe.

The ARM64EC Windows DLLs (including FEX's xtajit64.dll), NLS tables and prefix
template are vendored binaries committed in the pinned Madeira tree, not built
here. Each must byte-match its Git blob, and every PE must be an x64/ARM64EC
image. Nothing is executed by this script.
"""
from pathlib import Path
from datetime import datetime, timezone
import hashlib
import json
import struct
import subprocess

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'ThirdParty/downloads/madeira'
PIN = '8c050d03f4d89096e1e2e2c8bb44479fffd86619'
APP = 'app/Madeira'
REPORT = ROOT / 'Reports/wine-probe-bundle.json'
FIXTURE = ROOT / 'PCGameRuntime/Fixtures/hello-x64.exe'
FIXTURE_SHA256 = 'b00f9cf21cfeb646000ad55e0e912a80f48bc615315b9f867942c10309403d1e'
REQUIRED = ['ntdll.dll', 'kernelbase.dll', 'kernel32.dll', 'xtajit64.dll', 'ucrtbase.dll']

def capture(*command):
    return subprocess.check_output(command, cwd=BASE)

def pe_machine(data):
    if data[:2] != b'MZ' or len(data) < 0x40:
        return None
    offset = struct.unpack_from('<I', data, 0x3C)[0]
    if data[offset:offset + 4] != b'PE\0\0':
        return None
    return struct.unpack_from('<H', data, offset + 4)[0]

if capture('git', 'rev-parse', 'HEAD').decode().strip() != PIN:
    raise SystemExit('Unexpected Madeira pin.')
tracked = capture('git', 'ls-files', '-z', f'{APP}/arm64ec-windows', f'{APP}/nls',
                  f'{APP}/prefix-template.tar.gz', f'{APP}/PrefixExtractor.c',
                  f'{APP}/PrefixExtractor.h').decode().split('\0')
tracked = [name for name in tracked if name]
present = {str(p.relative_to(BASE)) for folder in ['arm64ec-windows', 'nls']
           for p in (BASE / APP / folder).iterdir()}
untracked = sorted(present - set(tracked))
if untracked:
    raise SystemExit('Untracked files in the bundled folders: ' + ', '.join(untracked))
files = []
for name in sorted(tracked):
    data = (BASE / name).read_bytes()
    if data != capture('git', 'show', f'HEAD:{name}'):
        raise SystemExit('Vendored file differs from its pinned Git blob: ' + name)
    entry = dict(path=name, sha256=hashlib.sha256(data).hexdigest(), bytes=len(data))
    if name.lower().endswith(('.dll', '.exe', '.cpl', '.drv', '.sys', '.ocx')):
        machine = pe_machine(data)
        if machine != 0x8664:
            raise SystemExit(f'{name} is not an x64/ARM64EC PE image (machine {machine}).')
        entry['peMachine'] = '0x8664'
    files.append(entry)
names = {Path(e['path']).name.lower() for e in files if '/arm64ec-windows/' in e['path']}
missing = [n for n in REQUIRED if n not in names]
if missing:
    raise SystemExit('Required Windows modules missing: ' + ', '.join(missing))
fixture = FIXTURE.read_bytes()
if hashlib.sha256(fixture).hexdigest() != FIXTURE_SHA256:
    raise SystemExit('Original console fixture changed since its Mac conformance run.')
built = json.loads((ROOT / 'Reports/windows-fixture-build.json').read_text())
graphics = {}
for fixture_name in ['d3d11-triangle', 'd3d11-present']:
    entry = next(f for f in built['fixtures'] if f['name'] == fixture_name)
    if hashlib.sha256((ROOT / entry['output']).read_bytes()).hexdigest() != entry['outputSHA256']:
        raise SystemExit(f'Original {fixture_name} fixture changed since its recorded cross-compilation.')
    imports = {name.lower() for name in entry['imports']}
    missing_imports = sorted(n for n in imports if not n.startswith('api-ms-win-crt') and n not in names)
    if missing_imports:
        raise SystemExit(f'Bundle lacks {fixture_name} imports: ' + ', '.join(missing_imports))
    graphics[fixture_name] = (entry, imports)
d3d11, d3d11_imports = graphics['d3d11-triangle']
present, present_imports = graphics['d3d11-present']
record = dict(status='AUDITED_NOT_EXECUTED', checkedAtUTC=datetime.now(timezone.utc).isoformat(),
              scope='Vendored Madeira ARM64EC Windows modules, NLS tables and prefix template for the Wine probe',
              candidateCommit=PIN, locallyBuilt=False, matchesPinnedGitBlobs=True,
              arm64ecModuleCount=sum('/arm64ec-windows/' in e['path'] for e in files),
              nlsFileCount=sum('/nls/' in e['path'] for e in files),
              totalBytes=sum(e['bytes'] for e in files), requiredModules=REQUIRED,
              fixture=dict(path=str(FIXTURE.relative_to(ROOT)), sha256=FIXTURE_SHA256,
                           expectedStdout='PCGameRuntime x64 guest: 42\n', expectedExitCode=0),
              d3d11Fixture=dict(path=d3d11['output'], sha256=d3d11['outputSHA256'],
                                expectedStdoutContains='"pixelsVerified":true', expectedExitCode=0,
                                apiSetImportsResolvedByWine=sorted(n for n in d3d11_imports if n.startswith('api-ms-win-crt'))),
              presentFixture=dict(path=present['output'], sha256=present['outputSHA256'],
                                  expectedWorkload='d3d11-present', expectedFrames=300, expectedPresentFailures=0,
                                  expectedExitCode=0,
                                  apiSetImportsResolvedByWine=sorted(n for n in present_imports if n.startswith('api-ms-win-crt'))),
              files=files, executed=False)
REPORT.write_text(json.dumps(record, indent=2) + '\n')
print(f"Audited {len(files)} vendored files ({record['totalBytes'] / 1e6:.1f} MB); all match pin {PIN[:8]}.")
