#!/usr/bin/env python3
"""Independent guest/native Metal surface ABI and ownership regression."""
import argparse, hashlib, json, subprocess
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
p = argparse.ArgumentParser(description=__doc__)
p.add_argument('--output', type=Path, required=True)
p.add_argument('--presentation',action='store_true')
p.add_argument('--bridge',action='store_true',help='Original Metal bridge and queue boundary suite.')
args=p.parse_args();out = args.output.resolve()
if args.presentation and args.bridge:p.error('Choose one suite')
out.mkdir(parents=True, exist_ok=False)
sources = [ROOT / 'RuntimeDeviceProbe/JitFreeMetalBridge.c', ROOT / ('Tests/JitFreeMetalBridgeTests.c' if args.bridge else 'Tests/JitFreeMetalPresentationTests.c' if args.presentation else 'Tests/JitFreeMetalSurfaceTests.c')]
command = ['xcrun', 'clang', '-std=c11', '-Wall', '-Wextra', '-Werror', '-O1', '-g',
           '-fsanitize=address,undefined', '-fno-omit-frame-pointer', '-I'+str(ROOT / 'RuntimeDeviceProbe'),
           *map(str, sources), '-o', str(out / 'surface-tests')]
(out / 'command.json').write_text(json.dumps(command, indent=2)+'\n')
with (out / 'build.log').open('w') as log:
    subprocess.run(command, check=True, stdout=log, stderr=subprocess.STDOUT)
r = subprocess.run([str(out / 'surface-tests')], capture_output=True, text=True, timeout=30)
(out / 'execution.log').write_text(r.stdout+r.stderr)
if r.returncode:
    raise SystemExit(r.stdout+r.stderr)
report = json.loads(r.stdout)
tracked = sources + [ROOT / 'RuntimeDeviceProbe/JitFreeMetalSurfaces.inc', ROOT / 'RuntimeDeviceProbe/JitFreeMetalBridge.h', Path(__file__)]
tracked += [ROOT/'RuntimeDeviceProbe/JitFreeMetalPresentation.inc',ROOT/'Tests/JitFreeMetalSurfaceTests.c']
report.update(addressSanitizer=True, undefinedBehaviorSanitizer=True,
              sourceSHA256={str(s.relative_to(ROOT)): hashlib.sha256(s.read_bytes()).hexdigest() for s in tracked})
(out / 'result.json').write_text(json.dumps(report, indent=2)+'\n')
print(json.dumps({k: report[k] for k in ('passed', 'checks', 'tests', 'scope') if k in report}))
