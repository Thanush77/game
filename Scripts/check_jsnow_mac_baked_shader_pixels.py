#!/usr/bin/env python3
"""Try the baked Mac libraries in a normal AppKit launch context; retain raw result."""
import argparse
from datetime import datetime, timezone
import hashlib,json,plistlib,subprocess,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--smoke',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
 if any(Path(s.strip()).name in {'clang','clang++','swiftc','swift-frontend','xcodebuild','make','cmake','ld'} for s in subprocess.check_output(['ps','-Ao','comm'],text=True).splitlines()):raise ValueError('Build lane occupied')
 smoke=a.smoke.resolve();out=a.output.resolve();out.mkdir(parents=True,exist_ok=False);app=out/'MacShaderProof.app';app.mkdir()
 sources=[ROOT/'jsnow/Bakery/ShaderPixelProof.mm',ROOT/'jsnow/Bakery/ShaderPixelProof.h',ROOT/'jsnow/Bakery/MacShaderProofHost.mm',Path(__file__).resolve()]
 inputs=[smoke/'vertex-macos.metallib',smoke/'pixel-macos.metallib',smoke/'pixel-macos.stdout']
 r={'status':'INCOMPLETE','startedUTC':datetime.now(timezone.utc).isoformat(),
    'sourceSHA256':{str(p.relative_to(ROOT)):sha(p) for p in sources},
    'inputSHA256':{str(p.relative_to(ROOT)):sha(p) for p in inputs},
    'commands':[],'phoneUsed':False,'gameExecuted':False,'fpsQualified':False}
 lane=ROOT/'Reports/local/wine-pipeline.log'
 with lane.open('a') as f:f.write('\nJSNOW MAC BAKED PIXELS sole sequential build '+out.name+'\n')
 def run(cmd,name):
  cmd=list(map(str,cmd));r['commands'].append(cmd);proc=subprocess.run(cmd,capture_output=True,text=True,timeout=60)
  (out/(name+'.stdout')).write_text(proc.stdout);(out/(name+'.stderr')).write_text(proc.stderr);proc.check_returncode()
 try:
  run(['xcrun','clang++','-std=c++20','-target','x86_64-apple-macos14.0','-O2','-fobjc-arc','-fblocks','-Dmain=jsnow_shader_proof_cli','-c',sources[0],'-o',out/'pixels.o'],'pixels-build')
  run(['xcrun','clang++','-std=c++20','-target','x86_64-apple-macos14.0','-O2','-fobjc-arc','-fblocks',sources[2],out/'pixels.o','-framework','AppKit','-framework','Metal','-framework','Foundation','-o',app/'MacShaderProof'],'host-build')
  (app/'Info.plist').write_bytes(plistlib.dumps({'CFBundleIdentifier':'local.JsnowShaderMacProof','CFBundleExecutable':'MacShaderProof','CFBundleName':'JSNOW Shader Proof','CFBundlePackageType':'APPL','CFBundleVersion':'1','CFBundleShortVersionString':'1.0','LSMinimumSystemVersion':'14.0','LSUIElement':True}))
  run(['codesign','--force','--sign','-','--timestamp=none',app],'sign')
  r['executableSHA256']=sha(app/'MacShaderProof')
  destination=out/'gpu-pixels.json'
  run(['open','-n',app,'--args','--vertex',smoke/'vertex-macos.metallib','--pixel',smoke/'pixel-macos.metallib','--metadata',smoke/'pixel-macos.stdout','--output',destination],'launch')
  deadline=time.monotonic()+15
  while not destination.exists() and time.monotonic()<deadline:time.sleep(0.25)
  if not destination.exists():raise ValueError('No Mac host report; logs retained')
  r['gpuReport']=json.loads(destination.read_text())
  r['status']='ACTUAL_MAC_BAKED_SHADER_GPU_PIXELS_VERIFIED_NOT_GAMEPLAY' if r['gpuReport'].get('passed') is True else 'MAC_BAKED_SHADER_GPU_CHECK_UNQUALIFIED'
  for field in ('sourceSHA256','inputSHA256'):
   for n,h in r[field].items():
    if sha(ROOT/n)!=h:raise ValueError('Source or shader input changed')
  r['gpuReportSHA256']=sha(destination)
 except BaseException as e:
  r['status']='MAC_BAKED_SHADER_GPU_CHECK_UNQUALIFIED';r['failure']=type(e).__name__+': '+str(e);raise
 finally:
  r['finishedUTC']=datetime.now(timezone.utc).isoformat()
  (out/'receipt.json').write_text(json.dumps(r,indent=2)+'\n')
  with lane.open('a') as f:f.write('JSNOW MAC BAKED PIXELS DONE '+r['status']+' lane released\n')
 print(json.dumps({'status':r['status'],'gpu':r.get('gpuReport')}))
if __name__=='__main__':main()
