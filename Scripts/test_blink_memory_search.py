#!/usr/bin/env python3
"""Differential tests for signed comparison-loop batching; no executable memory."""
import argparse
import hashlib
import json
import subprocess
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--output', type=Path, required=True)
args = parser.parse_args()
out = args.output.resolve()
if out.exists():
    raise RuntimeError('Use fresh evidence folder')
out.mkdir(parents=True)
binary = out/'search-host'
sources = [ROOT/'Tests/BlinkMemorySearchTests.c', ROOT/'Tests/BlinkUnicornAdapter.c']
command = ['xcrun', 'clang', '-target', 'x86_64-apple-macos14.8', '-std=c11', '-Wall', '-Wextra', '-Werror',
    '-O1', '-g', '-fsanitize=address,undefined', '-fno-omit-frame-pointer', '-I'+str(ROOT/'Tests'),
    '-I'+str(ROOT/'ThirdParty/downloads/unicorn-tci-current/unicorn-engine-sys-tci/include'),
    '-iquote', str(ROOT/'ThirdParty/downloads/blink-interpreter'), *map(str, sources),
    str(ROOT/'ThirdParty/downloads/blink-interpreter/o/opt/blink/blink.a'), '-pthread', '-lm', '-o', str(binary)]
(out/'command.json').write_text(json.dumps(command, indent=2)+'\n')
with (out/'build.log').open('w') as log:
    subprocess.run(command, check=True, stdout=log, stderr=subprocess.STDOUT)
result = subprocess.run([str(binary)], capture_output=True, text=True, timeout=60)
(out/'execution.log').write_text(result.stdout+result.stderr)
if result.returncode:
    raise SystemExit(result.stdout+result.stderr)
report = json.loads(result.stdout)
tracked = sources + [ROOT/'Tests/BlinkUnicornAdapter.h', ROOT/'Tests/BlinkMemorySearch.inc',
    ROOT/'Tests/BlinkFrameCopy.inc', Path(__file__)]
report.update(addressSanitizer=True, undefinedBehaviorSanitizer=True, engineLibraryInstrumented=False,
    sourceSHA256={str(f.relative_to(ROOT)): hashlib.sha256(f.read_bytes()).hexdigest() for f in tracked})
(out/'result.json').write_text(json.dumps(report, indent=2)+'\n')
print(result.stdout.strip())
