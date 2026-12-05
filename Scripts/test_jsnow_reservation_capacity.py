#!/usr/bin/env python3
"""Check4096 real reservation entries, overflow, reuse and unchanged byte budget."""
import argparse,hashlib,json,os,subprocess,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',required=True,type=Path)
    a=p.parse_args();out=a.output.resolve();out.relative_to(ROOT/'Reports/local');out.mkdir(parents=True,exist_ok=False)
    sources=[ROOT/n for n in ('Tests/JitFreeReservationCapacityTests.c','RuntimeDeviceProbe/JitFreeGuestMemory.c','Tests/BlinkUnicornAdapter.c')]
    tracked=sources+[ROOT/'RuntimeDeviceProbe/JitFreeGuestMemory.h',ROOT/'Tests/JitFreeAllocationPlacementTests.c',Path(__file__).resolve()]
    tracked+=sorted((ROOT/'Tests').glob('Blink*.inc'))+sorted((ROOT/'Tests').glob('Blink*.h'))
    inputs={str(n.relative_to(ROOT)):sha(n) for n in tracked}
    command=['xcrun','clang','-std=c11','-O1','-g','-Wall','-Wextra','-Werror','-fsanitize=address,undefined',
        '-fno-omit-frame-pointer','-DPC_JF_RESERVATION_LIMIT=4096','-DPC_BLINK_DIRECT_BACKING=1',
        '-I'+str(ROOT/'RuntimeDeviceProbe'),'-I'+str(ROOT/'Tests'),
        '-I'+str(ROOT/'ThirdParty/downloads/unicorn-tci-current/unicorn-engine-sys-tci/include'),
        '-iquote',str(ROOT/'ThirdParty/downloads/blink-interpreter'),*map(str,sources),
        str(ROOT/'ThirdParty/downloads/blink-interpreter/o/opt/blink/blink.a'),'-pthread','-lm','-o',str(out/'reservations')]
    (out/'command.json').write_text(json.dumps(command,indent=2)+'\n')
    r=subprocess.run(command,capture_output=True,text=True,timeout=120)
    (out/'build.log').write_text(r.stdout+r.stderr);r.check_returncode()
    began=time.monotonic()
    r=subprocess.run([str(out/'reservations'),'4096'],capture_output=True,text=True,timeout=120,
        env=dict(os.environ,ASAN_OPTIONS='halt_on_error=1',UBSAN_OPTIONS='halt_on_error=1'))
    (out/'execution.log').write_text(r.stdout+r.stderr);r.check_returncode()
    report=json.loads(r.stdout);report['reservationFixtureSeconds']=time.monotonic()-began
    placement=command.copy()
    placement[placement.index(str(sources[0]))]=str(ROOT/'Tests/JitFreeAllocationPlacementTests.c')
    placement.remove(str(sources[1]));placement[-1]=str(out/'placement')
    (out/'placement-command.json').write_text(json.dumps(placement,indent=2)+'\n')
    built=subprocess.run(placement,capture_output=True,text=True,timeout=120)
    (out/'placement-build.log').write_text(built.stdout+built.stderr);built.check_returncode()
    placed=subprocess.run([str(out/'placement')],capture_output=True,text=True,timeout=30)
    (out/'placement-execution.log').write_text(placed.stdout+placed.stderr);placed.check_returncode()
    report.update(json.loads(placed.stdout));report.update(scope=__doc__,sourcesSHA256=inputs,physicalIPhoneTested=False,
        addressSanitizer=True,undefinedBehaviorSanitizer=True,gameplayQualified=False,fpsQualified=False)
    report['changedInputs']=[n for n,h in inputs.items() if sha(ROOT/n)!=h]
    report['passed']=report['passed'] and not report['changedInputs']
    (out/'result.json').write_text(json.dumps(report,indent=2)+'\n');print(r.stdout.strip())
    if not report['passed']:raise SystemExit(1)
if __name__=='__main__':main()
