#!/usr/bin/env python3
import argparse,hashlib,json,subprocess,re
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
p=argparse.ArgumentParser();p.add_argument('--output',required=True,type=Path);a=p.parse_args()
out=a.output.resolve();out.mkdir(parents=True,exist_ok=False)
pinned=ROOT/'ThirdParty/downloads/madeira/research/dxmt/src/winemetal/winemetal_thunks.c'
text=pinned.read_text()
for function,index in [('MTLCommandBuffer_encodeWaitForEvent',102),('MTLSharedEvent_waitUntilSignaledValue',126)]:
 body=re.search(r'\b'+function+r'\([^{}]+\)\s*\{([^}]+)\}',text)
 assert body and f'UNIX_CALL({index}, &params)' in body[1], function

source=ROOT/'Tests/JitFreeMetalBlitTests.c'
command=['xcrun','clang','-std=c11','-Wall','-Wextra','-Werror','-O1','-g','-fsanitize=address,undefined',
'-fno-omit-frame-pointer','-I'+str(ROOT/'RuntimeDeviceProbe'),str(source),'-o',str(out/'blit-test')]
(out/'command.json').write_text(json.dumps(command,indent=2)+'\n')
with (out/'build.log').open('w') as log:subprocess.run(command,check=True,stdout=log,stderr=subprocess.STDOUT)
r=subprocess.run([str(out/'blit-test')],capture_output=True,text=True,timeout=60);(out/'execution.log').write_text(r.stdout+r.stderr)
if r.returncode:raise SystemExit(r.stdout+r.stderr)
report=json.loads(r.stdout);report.update(addressSanitizer=True,undefinedBehaviorSanitizer=True,
 pinnedThunkSHA256=hashlib.sha256(pinned.read_bytes()).hexdigest(),sourceSHA256={str(s.relative_to(ROOT)):hashlib.sha256(s.read_bytes()).hexdigest() for s in [source,ROOT/'RuntimeDeviceProbe/JitFreeMetalRender.inc',ROOT/'RuntimeDeviceProbe/JitFreeMetalBlit.inc',ROOT/'RuntimeDeviceProbe/JitFreeMetalBridge.c',ROOT/'RuntimeDeviceProbe/JitFreeMetalBridge.h',Path(__file__)]})
(out/'result.json').write_text(json.dumps(report,indent=2)+'\n');print(r.stdout.strip())
