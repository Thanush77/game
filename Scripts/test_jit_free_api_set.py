#!/usr/bin/env python3
"""Validate original Wine API-set data and malformed namespaces under sanitizers."""
import argparse,hashlib,json,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--output',type=Path,default=ROOT/'Reports/local/wine-fresh-20261005/regressions')
args=parser.parse_args();out=args.output.resolve();out.mkdir(parents=True,exist_ok=True)
sources=[ROOT/'RuntimeDeviceProbe/JitFreeProcessEnvironment.c',ROOT/'Tests/JitFreeApiSetTests.c']
schema=ROOT/'PCGameRuntime/Fixtures/jit-free-wine-fresh/apiset.bin'
expected=json.loads((schema.parent/'expected.json').read_text())['sha256']['apiset.bin']
if hashlib.sha256(schema.read_bytes()).hexdigest()!=expected:raise RuntimeError('Original schema hash differs')
binary=out/'api-set-host-tests'
with (out/'api-set-build.log').open('w') as log:
    subprocess.run(['xcrun','clang','-target','x86_64-apple-macos14.8','-std=c11','-Wall','-Wextra','-Werror',
        '-g','-O1','-fsanitize=address,undefined','-fno-omit-frame-pointer',
        '-I'+str(ROOT/'RuntimeDeviceProbe'),
        '-I'+str(ROOT/'ThirdParty/downloads/unicorn-tci-current/unicorn-engine-sys-tci/include'),
        *map(str,sources),str(ROOT/'ThirdParty/build/unicorn-tci-current-mac/libunicorn.a'),
        '-lpthread','-o',str(binary)],check=True,stdout=log,stderr=subprocess.STDOUT)
result=subprocess.run([str(binary),str(schema)],capture_output=True,text=True,timeout=30)
if result.returncode:raise SystemExit(result.stdout+result.stderr)
report=json.loads(result.stdout)
report.update(addressSanitizer=True,undefinedBehaviorSanitizer=True,apiSetSHA256=expected,
    sourceSHA256={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in sources},
    physicalIPhoneTested=False,gtaVTested=False)
(out/'api-set-host-tests.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(report,indent=2))
