#!/usr/bin/env python3
import argparse,hashlib,json,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
p=argparse.ArgumentParser();p.add_argument('--output',required=True,type=Path)
a=p.parse_args();out=a.output.resolve();out.mkdir(parents=True,exist_ok=False)
sources=[ROOT/'RuntimeDeviceProbe/JitFreeMetalBridge.c',ROOT/'Tests/JitFreeMetalTextureTests.c']
command=['xcrun','clang','-std=c11','-Wall','-Wextra','-Werror','-O1','-g','-fsanitize=address,undefined',
'-fno-omit-frame-pointer','-DPC_JF_METAL_GAME_TEXTURES=1','-I'+str(ROOT/'RuntimeDeviceProbe'),*map(str,sources),'-o',str(out/'texture-test')]
(out/'command.json').write_text(json.dumps(command,indent=2)+'\n')
with (out/'build.log').open('w') as log:subprocess.run(command,check=True,stdout=log,stderr=subprocess.STDOUT)
r=subprocess.run([str(out/'texture-test')],capture_output=True,text=True,timeout=60)
(out/'execution.log').write_text(r.stdout+r.stderr)
if r.returncode:raise SystemExit(r.stdout+r.stderr)
report=json.loads(r.stdout);report.update(addressSanitizer=True,undefinedBehaviorSanitizer=True,
 sourceSHA256={str(s.relative_to(ROOT)):hashlib.sha256(s.read_bytes()).hexdigest() for s in sources})
(out/'result.json').write_text(json.dumps(report,indent=2)+'\n');print(r.stdout.strip())
