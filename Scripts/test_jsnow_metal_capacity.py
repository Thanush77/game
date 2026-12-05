#!/usr/bin/env python3
"""Check bounded graphics ownership, including the16384-slot game candidate.

Real bridge, authored guest/native providers, ASan/UBSan. This does not prove
native GPU allocation, game compatibility, iPhone memory use or performance.
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

ROOT=Path(__file__).resolve().parents[1]

def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output',type=Path,required=True)
    p.add_argument('--game-only',action='store_true',help='Only the changed16384-slot profile; no unchanged profile sweep.')
    args=p.parse_args()
    out=args.output.resolve()
    out.relative_to(ROOT/'Reports/local')
    out.mkdir(parents=True,exist_ok=False)
    sources=[ROOT/n for n in ('RuntimeDeviceProbe/JitFreeMetalBridge.c',
        'RuntimeDeviceProbe/JitFreeMetalBridge.h','Tests/JitFreeMetalBridgeTests.c')]
    inputs={str(s.relative_to(ROOT)):sha(s) for s in sources+[Path(__file__).resolve()]}
    results=[]
    variants=[('game',['-DPC_JF_METAL_GAME_HANDLES=1'])]if args.game_only else [
        ('default',[]),('extended',['-DPC_JF_METAL_EXTENDED_HANDLES=1']),
        ('large',['-DPC_JF_METAL_EXTENDED_HANDLES=1','-DPC_JF_METAL_LARGE_HANDLES=1']),
        ('game',['-DPC_JF_METAL_GAME_HANDLES=1'])]
    for name,defines in variants:
        binary=out/name
        command=['xcrun','clang','-std=c11','-O1','-g','-Wall','-Wextra','-Werror',
            '-fsanitize=address,undefined','-fno-omit-frame-pointer',
            '-I'+str(ROOT/'RuntimeDeviceProbe'),*defines,str(sources[0]),str(sources[2]),'-o',str(binary)]
        (out/(name+'-command.json')).write_text(json.dumps(command,indent=2)+'\n')
        r=subprocess.run(command,capture_output=True,text=True,timeout=120)
        (out/(name+'-build.log')).write_text(r.stdout+r.stderr)
        r.check_returncode()
        r=subprocess.run([str(binary)],capture_output=True,text=True,timeout=120)
        (out/(name+'-run.log')).write_text(r.stdout+r.stderr)
        r.check_returncode()
        results.append(dict(json.loads(r.stdout),variant=name))
    changed=[n for n,h in inputs.items() if sha(ROOT/n)!=h]
    report={'scope':__doc__,'passed':not changed and all(r['passed'] for r in results),
        'results':results,'sourcesSHA256':inputs,'changedInputs':changed,
        'physicalIPhoneTested':False,'gameplayQualified':False,'fpsQualified':False}
    (out/'result.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({'passed':report['passed'],'variants':len(results),'checks':sum(r['testCases'] for r in results)}))
    if not report['passed']:raise SystemExit(1)

if __name__=='__main__':main()
