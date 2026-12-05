#!/usr/bin/env python3
"""Injected defects for the copied-data original Wine/Metal render integration."""
import argparse,hashlib,json,shutil,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
JS=[Path('PCGameRuntime/WebKitGuestEngine')/n for n in ['X64Wasm.js','WindowsRuntime.js','WindowsProcess.js','WindowsThreads.js','WindowsMetal.js','WineMetalStartup.js','WineMetalClear.js','WindowsRenderCommands.js']]
TEST=Path('Tests/WebKitWineMetalTests.js')
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--qualification',type=Path,required=True);a=p.parse_args();q=a.qualification.resolve()
 controls=[
  ('wrong-texture-secondary-output',JS[4],'address+36n,size:12','address+35n,size:12',None),
  ('ignored-texture-output-rights',JS[4],'this.memory.read(address+36n,12,E.WRITE)','this.memory.read(address+36n,12,E.READ)',None),
  ('short-render-snapshot',JS[4],'(op===21 || op===22)?48:664','(op===21 || op===22)?48:663',None),
  ('accepted-short-secondary-output',Path('PCGameRuntime/WebKitGuestEngine/MetalHost.m'),'size!=expected_size','size>expected_size','MetalHost'),
  ('wrong-native-clear-color',Path('Tests/WebKitMetalPublicProvider.m'),'MTLClearColorMake(v[0],v[1],v[2],v[3])','MTLClearColorMake(v[2],v[1],v[0],v[3])','WebKitMetalPublicProvider'),
  ('wrong-native-device-identity',Path('Tests/WebKitMetalPublicProvider.m'),'case 125:a[1]=[(id<MTLDevice>)(uintptr_t)a[0] registryID]',
   'case 125:a[1]=[(id<MTLDevice>)(uintptr_t)a[0] recommendedMaxWorkingSetSize]','WebKitMetalPublicProvider'),
  ('wrong-native-os-version',Path('PCGameRuntime/WebKitGuestEngine/MetalHost.m'),
   '(uint64_t)version.majorVersion,(uint64_t)version.minorVersion',
   '(uint64_t)version.majorVersion+1,(uint64_t)version.minorVersion','MetalHost'),
  ('wrong-native-pool-thread',Path('PCGameRuntime/WebKitGuestEngine/MetalHost.m'),
   'pc_jf_metal_set_thread(h->bridge,guest_thread);',
   'pc_jf_metal_set_thread(h->bridge,0);','MetalHost'),
  ('wrong-native-shared-event-value',Path('Tests/WebKitMetalPublicProvider.m'),
   'case 16:a[1]=[(id<MTLSharedEvent>)(uintptr_t)a[0] signaledValue];',
   'case 16:a[1]=[(id<MTLSharedEvent>)(uintptr_t)a[0] signaledValue]+1;','WebKitMetalPublicProvider'),
  # Keep Apple's required nonnil descriptor function intact. Discard the
  # valid +1 result before publication to inject an ordinary nil factory
  # result, with no retained NSError or leaked pipeline and no native abort.
  ('discarded-native-compute-pipeline',Path('Tests/WebKitMetalPublicProvider.m'),
   'a[2]=(uint64_t)(uintptr_t)[error retain];a[3]=(uint64_t)(uintptr_t)pipeline;',
   '[pipeline release];a[2]=0;a[3]=0;','WebKitMetalPublicProvider')]
 report=[]
 for name,source,before,after,native in controls:
  out=q/'graphics-negative-controls'/name;out.mkdir(parents=True)
  for path in [*JS,TEST,Path('PCGameRuntime/WebKitGuestEngine/WebKitRenderSnapshots.h'),Path('Tests/WebKitMetalCommands.inc')]:
   target=out/path;target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(ROOT/path,target)
  text=(ROOT/source).read_text()
  if text.count(before)!=1:raise RuntimeError('Exact injected-defect site missing: '+name)
  target=out/source;target.parent.mkdir(parents=True,exist_ok=True);target.write_text(text.replace(before,after))
  tool=q/'metal-host'
  if native:
   obj=out/(native+'.o')
   cmd=['xcrun','clang','-O1','-Wall','-Wextra','-Werror','-fsanitize=address,undefined','-DPC_JF_METAL_GAME_TEXTURES=1','-DPC_JF_METAL_GAME_RENDER=1','-I',str(ROOT/'RuntimeDeviceProbe'),'-I',str(ROOT/'PCGameRuntime/WebKitGuestEngine'),'-I',str(ROOT/'Tests'),'-c',str(target),'-o',str(obj)]
   r=subprocess.run(cmd,capture_output=True,text=True,timeout=60);(out/'compile.log').write_text(r.stdout+r.stderr);r.check_returncode()
   objects=[obj if n==native else q/(n+'.o') for n in ['MetalHost','JitFreeMetalBridge','WebKitMetalPublicProvider','WebKitRenderSnapshots']]
   tool=out/'metal-host';r=subprocess.run(['xcrun','clang','-O1','-Wall','-Wextra','-Werror','-fsanitize=address,undefined','-I',str(ROOT/'RuntimeDeviceProbe'),str(ROOT/'Tests/WebKitMetalHostTool.m'),*map(str,objects),'-framework','Foundation','-framework','Metal','-o',str(tool)],capture_output=True,text=True,timeout=60)
   (out/'link.log').write_text(r.stdout+r.stderr);r.check_returncode()
  r=subprocess.run(['node',str(out/TEST),str(q),str(tool),str(out/'result.json')],capture_output=True,text=True,timeout=60)
  (out/'execution.log').write_text(r.stdout+r.stderr);d=json.loads((out/'result.json').read_text())
  if r.returncode!=1 or d.get('passed') is not False or not d.get('error') or d.get('nativeSanitizerOutput'):
   raise RuntimeError('Render defect not correctly detected: '+name)
  report.append({'name':name,'detected':True,'source':str(source),'mutatedSourceSHA256':hashlib.sha256(target.read_bytes()).hexdigest(),'error':d['error']})
 (q/'graphics-negative-controls.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({'detected':len(report)}))
if __name__=='__main__':main()
