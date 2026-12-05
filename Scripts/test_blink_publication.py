#!/usr/bin/env python3
"""Compare full backing semantics with conservative idle-boundary skipping."""
import argparse
import hashlib
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
p = argparse.ArgumentParser(description=__doc__)
p.add_argument('--output', type=Path, required=True)
p.add_argument('--block-dispatch', action='store_true')
a = p.parse_args()
out = a.output.resolve()
if out.exists():
    raise RuntimeError('Use a fresh evidence folder')
out.mkdir(parents=True)
binary = out/'publication-host'
sources = [ROOT/'Tests/BlinkAPIBackingTests.c', ROOT/'Tests/BlinkUnicornAdapter.c']
core = ROOT/'ThirdParty/downloads/blink-interpreter'
command = ['xcrun','clang','-target','x86_64-apple-macos14.8','-std=c11','-Wall','-Wextra','-Werror','-O1','-g',
    '-fsanitize=address,undefined','-fno-omit-frame-pointer',
    *(['-DPC_BLINK_BLOCK_DISPATCH=1'] if a.block_dispatch else []),
    '-I'+str(ROOT/'Tests'),
    '-I'+str(ROOT/'ThirdParty/downloads/unicorn-tci-current/unicorn-engine-sys-tci/include'),
    '-iquote',str(core),*map(str,sources),str(core/'o/opt/blink/blink.a'),'-pthread','-lm','-o',str(binary)]
(out/'command.json').write_text(json.dumps(command,indent=2)+'\n')
with (out/'build.log').open('w') as log:
    subprocess.run(command,check=True,stdout=log,stderr=subprocess.STDOUT)
r = subprocess.run([str(binary)],capture_output=True,text=True,timeout=60)
(out/'execution.log').write_text(r.stdout+r.stderr)
if r.returncode:
    raise SystemExit(r.stdout+r.stderr)
j=json.loads(r.stdout)
tracked = sources+[ROOT/'Tests/BlinkUnicornAdapter.h',ROOT/'Tests/BlinkFloat80.h',
    ROOT/'Tests/BlinkFrameCopy.inc',ROOT/'Tests/BlinkMemorySearch.inc',Path(__file__)]
j.update(addressSanitizer=True,undefinedBehaviorSanitizer=True,
    decodedBlockDispatchEnabled=a.block_dispatch,engineArchiveInstrumented=False,physicalIPhoneTested=False,
    sourceSHA256={str(f.relative_to(ROOT)):hashlib.sha256(f.read_bytes()).hexdigest() for f in tracked})
(out/'result.json').write_text(json.dumps(j,indent=2)+'\n')
print(r.stdout.strip())
