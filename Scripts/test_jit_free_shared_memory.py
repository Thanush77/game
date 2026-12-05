#!/usr/bin/env python3
"""Execute shared data loads/stores using the real Blink or TCI interpreter."""
import argparse, hashlib, json, subprocess
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
p = argparse.ArgumentParser(description=__doc__)
p.add_argument('--output', type=Path, required=True)
p.add_argument('--blink', action='store_true')
a = p.parse_args(); out = a.output.resolve()
if out.exists(): raise RuntimeError('Use a fresh evidence folder')
out.mkdir(parents=True)
sources = [ROOT/'RuntimeDeviceProbe/JitFreeGuestMemory.c', ROOT/'Tests/JitFreeSharedMemoryTests.c']
flags = []
if a.blink:
    core = ROOT/'ThirdParty/downloads/blink-interpreter'
    sources += [ROOT/'Tests/BlinkUnicornAdapter.c']
    flags = ['-DPC_BLINK_DIRECT_BACKING=1', '-iquote', str(core)]
    archive = core/'o/opt/blink/blink.a'
else:
    archive = ROOT/'ThirdParty/build/unicorn-tci-current-mac/libunicorn.a'
binary = out/'shared-memory-host'
command = ['xcrun','clang','-std=c11','-Wall','-Wextra','-Werror','-O1','-g',
    '-fsanitize=address,undefined','-fno-omit-frame-pointer', *flags,
    '-I'+str(ROOT/'RuntimeDeviceProbe'), '-I'+str(ROOT/'Tests'),
    '-I'+str(ROOT/'ThirdParty/downloads/unicorn-tci-current/unicorn-engine-sys-tci/include'),
    *map(str,sources),str(archive),'-pthread','-lm','-o',str(binary)]
(out/'command.json').write_text(json.dumps(command,indent=2)+'\n')
with (out/'build.log').open('w') as log: subprocess.run(command,check=True,stdout=log,stderr=subprocess.STDOUT)
r = subprocess.run([str(binary)],capture_output=True,text=True,timeout=60)
(out/'execution.log').write_text(r.stdout+r.stderr)
if r.returncode: raise SystemExit(r.stdout+r.stderr)
report = json.loads(r.stdout)
report.update(engine='Blink' if a.blink else 'TCI', addressSanitizer=True, undefinedBehaviorSanitizer=True,
    engineArchiveInstrumented=False, physicalIPhoneTested=False,
    sourceSHA256={str(s.relative_to(ROOT)):hashlib.sha256(s.read_bytes()).hexdigest() for s in sources})
(out/'result.json').write_text(json.dumps(report,indent=2)+'\n')
print(r.stdout.strip())
