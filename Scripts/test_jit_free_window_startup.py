#!/usr/bin/env python3
import argparse,hashlib,json,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
p=argparse.ArgumentParser();p.add_argument('--output',required=True,type=Path);a=p.parse_args()
out=a.output.resolve();out.mkdir(parents=True,exist_ok=False)
sources=[ROOT/'RuntimeDeviceProbe'/n for n in ['JitFreeMetalBridge.c','JitFreeGuestMemory.c','JitFreeProcessEnvironment.c','JitFreeFileSystem.c','JitFreePEImage.c']]+[ROOT/'Tests/JitFreeWindowStartupTests.c']
command=['xcrun','clang','-std=c11','-Wall','-Wextra','-Werror','-O1','-g','-fsanitize=address,undefined',
'-fno-omit-frame-pointer','-I'+str(ROOT/'RuntimeDeviceProbe'),'-I'+str(ROOT/'ThirdParty/downloads/unicorn-tci-current/unicorn-engine-sys-tci/include'),
*map(str,sources),str(ROOT/'ThirdParty/build/unicorn-tci-current-mac/libunicorn.a'),'-lpthread','-o',str(out/'window-test')]
(out/'command.json').write_text(json.dumps(command,indent=2)+'\n')
with (out/'build.log').open('w') as log:subprocess.run(command,check=True,stdout=log,stderr=subprocess.STDOUT)
r=subprocess.run([str(out/'window-test')],capture_output=True,text=True,timeout=60);(out/'execution.log').write_text(r.stdout+r.stderr)
if r.returncode:raise SystemExit(r.stdout+r.stderr)
report=json.loads(r.stdout);report.update(addressSanitizer=True,undefinedBehaviorSanitizer=True,engineArchiveInstrumented=False,
 sourceSHA256={str(s.relative_to(ROOT)):hashlib.sha256(s.read_bytes()).hexdigest() for s in sources+[ROOT/'RuntimeDeviceProbe/JitFreeWin32Kernel.inc',ROOT/'RuntimeDeviceProbe/JitFreeModuleBridge.c']})
(out/'result.json').write_text(json.dumps(report,indent=2)+'\n');print(r.stdout.strip())
