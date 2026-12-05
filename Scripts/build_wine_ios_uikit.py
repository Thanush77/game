#!/usr/bin/env python3
"""Compile the real UIKit compositor, Metal-layer and controller bridges."""
from pathlib import Path
from datetime import datetime, timezone
import concurrent.futures
import hashlib
import json
import subprocess

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'ThirdParty/downloads/madeira'
APP = BASE / 'app/Madeira'
OUT = ROOT / 'ThirdParty/build/wine-ios-uikit'
REPORT = ROOT / 'Reports/wine-ios-uikit-build.json'
PATCH = ROOT / 'ThirdParty/patches/wine-ios-uikit.patch'
OUT.mkdir(parents=True, exist_ok=True)

def capture(command):
    return subprocess.check_output(command, text=True).strip()

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

if capture(['git', '-C', str(BASE), 'rev-parse', 'HEAD']) != '8c050d03f4d89096e1e2e2c8bb44479fffd86619':
    raise SystemExit('Unexpected source pin.')
diff = subprocess.check_output(['git', '-C', str(BASE), 'diff', 'HEAD', '--',
                                'app/Madeira/Winios', 'app/Madeira/IOSDisplayShim.m'])
if diff != PATCH.read_bytes(): raise SystemExit('UIKit source edits differ from recorded patch.')
sdk = capture(['xcrun', '--sdk', 'iphoneos', '--show-sdk-path'])
clang = capture(['xcrun', '--sdk', 'iphoneos', '--find', 'clang'])
sources = [APP / 'Winios/Winios.m', APP / 'Winios/WiniosGamepad.c', APP / 'IOSDisplayShim.m',
           ROOT / 'ThirdParty/Compat/WineIOSRenderGate.m']

def compile_one(source):
    obj, dep = OUT / (source.stem + '.o'), OUT / (source.stem + '.d')
    obj.unlink(missing_ok=True)
    command = [clang, '-target', 'arm64-apple-ios17.0', '-isysroot', sdk, '-O2',
               '-fPIC', '-fblocks', '-ferror-limit=8', '-I', str(APP), '-I', str(ROOT / 'ThirdParty/Compat'),
               '-MMD', '-MF', str(dep), '-c', str(source), '-o', str(obj)]
    result = subprocess.run(command, capture_output=True, text=True, timeout=180)
    log = OUT / (source.stem + '.log')
    log.write_text(result.stdout + result.stderr)
    deps = {}
    if result.returncode == 0:
        for name in dep.read_text().replace('\\\n', ' ').split(':', 1)[1].split():
            p = Path(name).resolve()
            deps[str(p.relative_to(ROOT))] = digest(p)
        symbols = capture(['xcrun', 'nm', '-u', str(obj)]).splitlines()
        if any(s.strip() == '_csops' for s in symbols): raise RuntimeError('Private csops import remains')
    return dict(source=str(source.relative_to(ROOT)), sourceSHA256=digest(source),
                object=str(obj.relative_to(ROOT)), compiled=result.returncode == 0,
                objectSHA256=digest(obj) if result.returncode == 0 else None,
                dependencies=deps, log=str(log.relative_to(ROOT)),
                errors=[s.replace(str(ROOT) + '/', '') for s in result.stderr.splitlines() if 'error:' in s])

record = dict(status='RUNNING', checkedAtUTC=datetime.now(timezone.utc).isoformat(),
              scope='UIKit/Metal-layer/controller bridges; no display/input execution yet',
              patchSHA256=digest(PATCH), compilerErrorsSuppressed=False, deployed=False, executed=False)
REPORT.write_text(json.dumps(record, indent=2) + '\n')
with concurrent.futures.ThreadPoolExecutor(max_workers=2) as executor:
    results = list(executor.map(compile_one, sources))
record.update(status='COMPILED_NOT_LINKED' if all(r['compiled'] for r in results) else 'COMPILE_BLOCKED', sources=results)
REPORT.write_text(json.dumps(record, indent=2) + '\n')
for entry in results:
    print(Path(entry['source']).name, 'COMPILED' if entry['compiled'] else 'FAILED')
    for line in entry['errors'][:3]: print(line)
if record['status'] != 'COMPILED_NOT_LINKED': raise SystemExit(1)
