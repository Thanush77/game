#!/usr/bin/env python3
"""Check borrowed command-log leases with real Foundation and checked bridge."""
import argparse,hashlib,json,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',required=True,type=Path)
    a=p.parse_args();out=a.output.resolve();out.relative_to(ROOT/'Reports/local');out.mkdir(parents=True,exist_ok=False)
    provider=ROOT/'RuntimeDeviceProbe/JitFreeMetalProvider.m'
    tests=ROOT/'Tests/JitFreeMetalProviderLifetimeTests.m'
    tracked=[provider,tests,ROOT/'Tests/JitFreeMetalLogTests.c',ROOT/'RuntimeDeviceProbe/JitFreeMetalBridge.c',ROOT/'RuntimeDeviceProbe/JitFreeMetalBridge.h',ROOT/'RuntimeDeviceProbe/JitFreeMetalPresentation.inc',Path(__file__).resolve()]
    inputs={str(p.relative_to(ROOT)):sha(p) for p in tracked};commands=[]
    def run(cmd,name,timeout=120):
        commands.append(list(map(str,cmd)))
        r=subprocess.run(cmd,capture_output=True,text=True,timeout=timeout)
        (out/(name+'.log')).write_text(r.stdout+r.stderr);r.check_returncode();return r.stdout
    flags=['xcrun','clang','-O1','-g','-Wall','-Wextra','-Werror','-I'+str(ROOT/'RuntimeDeviceProbe')]
    boundaries=[]
    for name,defs in [('default',[]),('large',['-DPC_JF_METAL_LARGE_HANDLES=1'])]:
        run(flags+['-std=c11','-fsanitize=address,undefined','-fno-omit-frame-pointer',*defs,
            str(ROOT/'Tests/JitFreeMetalLogTests.c'),'-o',str(out/name)],name+'-build')
        boundaries.append(json.loads(run([str(out/name)],name+'-run')))
    negative=out/'negative-provider.m'
    source=provider.read_text().replace(' || code==90','')
    negative.write_text(source)
    run(flags+['-fno-objc-arc','-c',str(tests),'-o',str(out/'tests.o')],'objc-tests-build')
    records=[]
    for name,src in [('negative',negative),('fixed',provider)]:
        run(flags+['-fobjc-arc','-DPC_JF_PROVIDER_LIFETIME_TEST=1','-c',str(src),'-o',str(out/(name+'.o'))],name+'-provider-build')
        run(['xcrun','clang',str(out/'tests.o'),str(out/(name+'.o')),'-framework','Foundation','-framework','Metal','-o',str(out/(name+'-lifetime'))],name+'-link')
        r=subprocess.run([str(out/(name+'-lifetime'))],capture_output=True,text=True,timeout=30)
        (out/(name+'-lifetime.log')).write_text(r.stdout+r.stderr)
        rows=[json.loads(line) for line in r.stdout.splitlines() if line.startswith('{')]
        summary=next(row for row in rows if row.get('summary'))
        records.append(dict(summary,returncode=r.returncode,variant=name))
    passed=records[0]['returncode']==1 and records[0]['failures']==1 and records[1]['returncode']==0 and records[1]['failures']==0
    changed=[n for n,h in inputs.items() if sha(ROOT/n)!=h]
    result={'passed':passed and not changed,'scope':__doc__,'boundaries':boundaries,'foundationLifetime':records,
        'sourcesSHA256':inputs,'changedInputs':changed,'commands':commands,'gameplayQualified':False,'fpsQualified':False,'phoneUsed':False}
    (out/'result.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps({'passed':result['passed'],'bridgeChecks':sum(r['checks'] for r in boundaries),'foundationLifetime':records}))
    if not result['passed']:raise SystemExit(1)
if __name__=='__main__':main()
