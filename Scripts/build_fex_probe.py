#!/usr/bin/env python3
"""Compile the bounded FEX probe using the verified native archive flags."""
import json
import hashlib
from pathlib import Path
import shlex
import subprocess

ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / 'ThirdParty/downloads/madeira/FEX/build-ios'
OUT = ROOT / 'ThirdParty/build/fex-probe-ios'
OUT.mkdir(parents=True, exist_ok=True)
provenance = json.loads((ROOT / 'Reports/fex-ios-build.json').read_text())
if provenance['sourceCommit'] != '0f8edf8f6383ae8085e0ffac511c789cdae97514':
    raise SystemExit('Unexpected FEX source provenance.')
for library in provenance['libraries']:
    if hashlib.sha256((ROOT / library['path']).read_bytes()).hexdigest() != library['sha256']:
        raise SystemExit('Candidate archive differs from verified build: ' + library['path'])
entries = json.loads((BUILD / 'compile_commands.json').read_text())
entry = next(e for e in entries if e['file'].endswith('/Interface/Context/Context.cpp'))
command = entry.get('arguments') or shlex.split(entry['command'])
flags = command[1:]
flags.pop(flags.index('-o') + 1)
flags.remove('-o'); flags.remove('-c'); flags.remove(entry['file'])
objects = []
for source in ['RuntimeDeviceProbe/FEXProbe.cpp', 'ThirdParty/Compat/FEXAppleCache.cpp']:
    obj = OUT / (Path(source).stem + '.o')
    subprocess.run([command[0], *flags, '-c', str(ROOT / source), '-o', str(obj)], cwd=entry['directory'], check=True)
    objects.append(obj)
libraries = [BUILD / p for p in [
    'FEXCore/Source/libFEXCore.a', 'FEXCore/Source/libFEXCore_Base.a',
    'FEXCore/Source/libJemallocLibs.a', 'External/fmt/libfmt.a',
    'External/cephes/libcephes_128bit.a', 'External/xxhash/cmake_unofficial/libxxhash.a',
    'External/SoftFloat-3e/libsoftfloat_3e.a',
]]
subprocess.run(['xcrun', 'libtool', '-static', '-o', str(OUT / 'libFEXProbe.a'),
                *map(str, objects + libraries)], check=True)
print('Built bounded FEX probe archive; execution not implied.')
