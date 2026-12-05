#!/usr/bin/env python3
"""Check buffer/event ownership, independent ABI and guest capabilities."""
import argparse,hashlib,json,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True)
a=p.parse_args();out=a.output.resolve()
if out.exists():raise RuntimeError('Use a fresh evidence folder')
out.mkdir(parents=True);binary=out/'resources-host'
sources=[ROOT/'RuntimeDeviceProbe/JitFreeMetalBridge.c',ROOT/'Tests/JitFreeMetalResourceTests.c']
command=['xcrun','clang','-std=c11','-Wall','-Wextra','-Werror','-O1','-g','-fsanitize=address,undefined',
         '-fno-omit-frame-pointer','-I'+str(ROOT/'RuntimeDeviceProbe'),*map(str,sources),'-o',str(binary)]
(out/'command.json').write_text(json.dumps(command,indent=2)+'\n')
with (out/'build.log').open('w') as log:subprocess.run(command,check=True,stdout=log,stderr=subprocess.STDOUT)
r=subprocess.run([str(binary)],capture_output=True,text=True,timeout=30);(out/'execution.log').write_text(r.stdout+r.stderr)
if r.returncode:raise SystemExit(r.stdout+r.stderr)
report=json.loads(r.stdout);report.update(addressSanitizer=True,undefinedBehaviorSanitizer=True,physicalIPhoneTested=False,
 sourceSHA256={str(s.relative_to(ROOT)):hashlib.sha256(s.read_bytes()).hexdigest() for s in sources+[ROOT/'RuntimeDeviceProbe/JitFreeMetalBridge.h',Path(__file__)]})
(out/'result.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({k:report[k] for k in ['passed','checks','scope']}))
