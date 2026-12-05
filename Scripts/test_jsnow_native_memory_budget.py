#!/usr/bin/env python3
"""Check the native-only memory profile without committing gigabytes of RAM."""
import argparse, hashlib, json, subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',required=True,type=Path)
a=p.parse_args();out=a.output.resolve();out.relative_to(ROOT/'Reports/local');out.mkdir(parents=True,exist_ok=False)
sources=[ROOT/n for n in ('Tests/JsnowNativeMemoryBudgetTests.c','RuntimeDeviceProbe/JitFreeGuestMemory.c','Tests/BlinkUnicornAdapter.c')]
tracked=sources+[ROOT/'RuntimeDeviceProbe/JitFreeGuestMemory.h',ROOT/'RuntimeDeviceProbe/JitFreeWineBridge.h',Path(__file__).resolve()]
tracked+=sorted((ROOT/'Tests').glob('Blink*.inc'))+sorted((ROOT/'Tests').glob('Blink*.h'))
sha=lambda x:hashlib.sha256(x.read_bytes()).hexdigest()
inputs={str(x.relative_to(ROOT)):sha(x) for x in tracked}
command=['xcrun','clang','-std=c11','-O1','-g','-Wall','-Wextra','-Werror','-fsanitize=address,undefined',
 '-fno-omit-frame-pointer','-DPC_BLINK_DIRECT_BACKING=1','-DPC_JSNOW_NATIVE_MEMORY_PROFILE=1',
 '-I'+str(ROOT/'RuntimeDeviceProbe'),'-I'+str(ROOT/'Tests'),
 '-I'+str(ROOT/'ThirdParty/downloads/unicorn-tci-current/unicorn-engine-sys-tci/include'),
 '-iquote',str(ROOT/'ThirdParty/downloads/blink-interpreter'),*map(str,sources),
 str(ROOT/'ThirdParty/downloads/blink-interpreter/o/opt/blink/blink.a'),'-pthread','-lm','-o',str(out/'memory-budget')]
(out/'command.json').write_text(json.dumps(command,indent=2)+'\n')
built=subprocess.run(command,capture_output=True,text=True,timeout=180)
(out/'build.log').write_text(built.stdout+built.stderr);built.check_returncode()
r=subprocess.run([str(out/'memory-budget')],capture_output=True,text=True,timeout=120)
(out/'execution.log').write_text(r.stdout+r.stderr);r.check_returncode()
report=json.loads(r.stdout);report.update(scope=__doc__,sourcesSHA256=inputs,addressSanitizer=True,undefinedBehaviorSanitizer=True,physicalIPhoneTested=False)
report['changedInputs']=[n for n,h in inputs.items() if sha(ROOT/n)!=h];report['passed'] &= not report['changedInputs']
(out/'result.json').write_text(json.dumps(report,indent=2)+'\n');print(r.stdout.strip())
if not report['passed']:raise SystemExit(1)
