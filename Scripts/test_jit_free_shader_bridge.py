#!/usr/bin/env python3
"""Check pinned SM50 ABI, pointer marshalling and lifetime using ASan/UBSan."""
import argparse, hashlib, json, subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',required=True,type=Path)
p.add_argument('--object-limit',type=int,default=1024)
a=p.parse_args();out=a.output.resolve();out.mkdir(parents=True,exist_ok=False)
if not 1024<=a.object_limit<=16384:raise RuntimeError('Shader object capacity out of range')
sources=[ROOT/'RuntimeDeviceProbe/JitFreeShaderBridge.c',ROOT/'Tests/JitFreeShaderBridgeTests.c']
base=ROOT/'ThirdParty/downloads/madeira/research/dxmt/src'
command=['xcrun','clang','-std=c11','-Wall','-Wextra','-Werror','-O1','-g',
'-fsanitize=address,undefined','-fno-omit-frame-pointer','-I'+str(ROOT/'RuntimeDeviceProbe'),
'-DPC_JF_SHADER_OBJECT_LIMIT='+str(a.object_limit),
'-I'+str(base/'airconv'),'-I'+str(base/'winemetal'),*map(str,sources),'-o',str(out/'shader-test')]
(out/'command.json').write_text(json.dumps(command,indent=2)+'\n')
with (out/'build.log').open('w') as log:subprocess.run(command,check=True,stdout=log,stderr=subprocess.STDOUT)
r=subprocess.run([str(out/'shader-test')],capture_output=True,text=True,timeout=60)
(out/'execution.log').write_text(r.stdout+r.stderr)
if r.returncode:raise SystemExit(r.stdout+r.stderr)
report=json.loads(r.stdout);report.update(addressSanitizer=True,undefinedBehaviorSanitizer=True,
 objectCapacity=a.object_limit,
 sourceSHA256={str(s.relative_to(ROOT)):hashlib.sha256(s.read_bytes()).hexdigest() for s in sources+[ROOT/'RuntimeDeviceProbe/JitFreeShaderBridge.h',Path(__file__)]})
(out/'result.json').write_text(json.dumps(report,indent=2)+'\n');print(r.stdout.strip())
