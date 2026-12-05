#!/usr/bin/env python3
"""Bounded, debugger-free PC Games performance observation; preserves game files."""
import argparse, hashlib, json, subprocess, time
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
p=argparse.ArgumentParser(description=__doc__)
p.add_argument('--build',type=Path,required=True)
p.add_argument('--output',type=Path,required=True)
p.add_argument('--profile',action='store_true')
a=p.parse_args();build=a.build.resolve();out=a.output.resolve()
out.mkdir(parents=True,exist_ok=False)
manifest=json.loads((build/'manifest.json').read_text())
for file,digest in manifest['sourceSHA256'].items():
    if hashlib.sha256((ROOT/file).read_bytes()).hexdigest()!=digest:raise RuntimeError('Source changed: '+file)
device='BAF81B3E-0311-477E-A0E2-057C31D013BA'
bundle='local.PCGameRuntime';app=build/'PCGames.app';rows=[]
subprocess.run(['codesign','--verify','--deep','--strict',str(app)],check=True)
if hashlib.sha256((app/'PCGames').read_bytes()).hexdigest()!=manifest['executableSHA256']:raise RuntimeError('App changed')
def run(args,name,timeout=30):
    (out/(name+'-command.json')).write_text(json.dumps(args,indent=2)+'\n')
    with (out/(name+'.log')).open('w') as log:
        return subprocess.run(args,stdout=log,stderr=subprocess.STDOUT,timeout=timeout,check=True)
def copy(source,target):
    args=['xcrun','devicectl','device','copy','from','--device',device,'--domain-type','appDataContainer',
          '--domain-identifier',bundle,'--source','Documents/'+source,'--destination',str(out/target)]
    for attempt in range(2):
        try:
            run(args,target+'-copy'+('-retry' if attempt else ''))
            return
        except (subprocess.CalledProcessError,subprocess.TimeoutExpired):
            if attempt:raise
            # Read-only device copies can lose their socket while the engine
            # is busy. Preserve both logs; never retry install or launch here.
            time.sleep(1)
def snapshot(number):
    copy('pc-games-launch.json',f'{number}-launch.json');copy('gta-startup-runtime.json',f'{number}-runtime.json')
    launch=json.loads((out/f'{number}-launch.json').read_text());report=json.loads((out/f'{number}-runtime.json').read_text())
    if launch['buildID']!=manifest['diagnosticBuildID']:raise RuntimeError('No matching new run: test may have been blocked by thermal pressure')
    if 'engineEndedSeconds' in launch:raise RuntimeError('Engine ended before observation completed')
    game=max((g for g in report['processes'] if g['imageName']=='GTA5.exe'),key=lambda g:g['retiredInstructions'])
    row={'seconds':report['totalDiagnosticMilliseconds']/1000,
         'cpuMicroseconds':report.get('nativeAppUserMicroseconds',0)+report.get('nativeAppSystemMicroseconds',0),
         'presents':game['metalPresentCalls'],'functions':game['metalFunctionsCreated'],
         'pipelines':game['metalRenderPipelinesCreated'],'instructions':game['retiredInstructions'],
         'repChunkCalls':game.get('repChunkCalls',0),'repChunkBytes':game.get('repChunkBytes',0),
         'thermal':launch.get('thermalState'),'firstFrame':launch.get('firstFrameSeconds'),
         'debuggerAttached':launch.get('debuggerAttached'),'engineError':game['engineError']}
    rows.append(row);(out/f'{number}-summary.json').write_text(json.dumps(row,indent=2)+'\n')
    print(json.dumps(row),flush=True)
    if row['thermal'] is not None and row['thermal']>=2:raise RuntimeError('Serious thermal pressure; stopping')
run(['xcrun','devicectl','device','install','app','--device',device,str(app),'--json-output',str(out/'install.json')],'install',60)
run(['xcrun','devicectl','device','process','launch','--device',device,'--terminate-existing','--json-output',str(out/'launch.json'),bundle,'--','--performance-test'],'launch')
pid=json.loads((out/'launch.json').read_text())['result']['process']['processIdentifier']
print('Automated performance run',manifest['diagnosticBuildID'],'PID',pid,flush=True)
try:
    for i in range(3):
        time.sleep(25);snapshot(i)
    if a.profile:
        run(['xcrun','xctrace','record','--template','Time Profiler','--device','00008150-0011394A0E61401C',
             '--attach',str(pid),'--time-limit','15s','--output',str(out/'cpu-profile.trace'),'--no-prompt'],'cpu-profile',60)
        snapshot(3)
    copy('gta-startup-runtime.json.nttrace','nttrace.log')
finally:
    run(['xcrun','devicectl','device','process','launch','--device',device,'--terminate-existing',bundle],'end-short-test')
    result={'buildID':manifest['diagnosticBuildID'],'snapshots':rows,
            'scope':'Submitted frame progress, whole-app CPU and thermal state. Not smooth gameplay qualification.'}
    (out/'result.json').write_text(json.dumps(result,indent=2)+'\n')
    print('Bounded test ended; library reopened for cooling',flush=True)
