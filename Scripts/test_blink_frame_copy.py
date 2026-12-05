#!/usr/bin/env python3
"""Verify signed copy-loop specialization against the original interpreter."""
import argparse,json,hashlib,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True)
a=p.parse_args();out=a.output.resolve()
if out.exists():raise RuntimeError('Use a fresh evidence folder')
out.mkdir(parents=True);binary=out/'copy-host'
sources=[ROOT/'Tests/BlinkFrameCopyTests.c',ROOT/'Tests/BlinkUnicornAdapter.c']
command=['xcrun','clang','-target','x86_64-apple-macos14.8','-std=c11','-Wall','-Wextra','-Werror','-O1','-g',
 '-fsanitize=address,undefined','-fno-omit-frame-pointer','-I'+str(ROOT/'Tests'),
 '-I'+str(ROOT/'ThirdParty/downloads/unicorn-tci-current/unicorn-engine-sys-tci/include'),
 '-iquote',str(ROOT/'ThirdParty/downloads/blink-interpreter'),*map(str,sources),
 str(ROOT/'ThirdParty/downloads/blink-interpreter/o/opt/blink/blink.a'),'-pthread','-lm','-o',str(binary)]
(out/'command.json').write_text(json.dumps(command,indent=2)+'\n')
with (out/'build.log').open('w') as log:subprocess.run(command,check=True,stdout=log,stderr=subprocess.STDOUT)
r=subprocess.run([str(binary)],capture_output=True,text=True,timeout=60);(out/'execution.log').write_text(r.stdout+r.stderr)
if r.returncode:raise SystemExit(r.stdout+r.stderr)
j=json.loads(r.stdout);j.update(addressSanitizer=True,undefinedBehaviorSanitizer=True,
 sourceSHA256={str(f.relative_to(ROOT)):hashlib.sha256(f.read_bytes()).hexdigest() for f in sources+[ROOT/'Tests/BlinkFrameCopy.inc',ROOT/'Tests/BlinkUnicornAdapter.h',Path(__file__)]})
(out/'result.json').write_text(json.dumps(j,indent=2)+'\n');print(r.stdout.strip())
