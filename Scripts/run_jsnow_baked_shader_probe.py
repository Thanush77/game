#!/usr/bin/env python3
"""Install/launch only the existing HALLOW Test lane; bind real device readback."""
import argparse
from datetime import datetime,timezone
import hashlib,json,subprocess,time,uuid
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1];DEVICE='BAF81B3E-0311-477E-A0E2-057C31D013BA';BUNDLE='local.HaloCubeNode'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--build',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
 build=a.build.resolve();b=json.loads((build/'receipt.json').read_text());app=Path(b['app'])
 if b['status']!='SIGNED_BAKED_METAL_DEPENDENCY_PROOF_NOT_INSTALLED' or b['bundleIdentifier']!=BUNDLE:raise ValueError('Verified isolated lane required')
 if sha(app/'BakedShaderProof')!=b['executableSHA256']:raise ValueError('App executable changed')
 for name,h in b['sourceSHA256'].items():
  if sha(ROOT/name)!=h:raise ValueError('Build input changed: '+name)
 subprocess.run(['codesign','--verify','--deep','--strict',str(app)],check=True)
 out=a.output.resolve();out.mkdir(parents=True,exist_ok=False);run_id=uuid.uuid4().hex
 receipt={'status':'INCOMPLETE','startedUTC':datetime.now(timezone.utc).isoformat(),'runID':run_id,'buildReceiptSHA256':sha(build/'receipt.json'),'commands':[],
  'device':DEVICE,'bundleIdentifier':BUNDLE,'mainHALLOWInstallationChanged':False,'gameExecuted':False,'fps120Qualified':False,'phone10PercentQualified':False,'fiveHourHeatQualified':False}
 def run(args,label,timeout=30,required=True):
  cmd=['xcrun','devicectl','--timeout',str(timeout),'--json-output',str(out/(label+'.json')),*map(str,args)];receipt['commands'].append(cmd)
  r=subprocess.run(cmd,capture_output=True,text=True,timeout=timeout+5)
  (out/(label+'.stdout')).write_text(r.stdout);(out/(label+'.stderr')).write_text(r.stderr)
  if required and r.returncode:raise RuntimeError(label+' failed; see retained logs')
  return r
 try:
  lock=run(['device','info','lockState','--device',DEVICE],'lock',10)
  obj=json.loads((out/'lock.json').read_text())
  state=obj.get('result',{})
  # The observed SDK schema reports these two booleans. No unlock or passcode entry.
  if state.get('passcodeRequired') is not False:raise ValueError('Device must be unlocked for the authorized test')
  run(['device','install','app','--device',DEVICE,app],'install',60)
  run(['device','process','launch','--device',DEVICE,'--terminate-existing',BUNDLE,'--','--run-id',run_id],'launch',20)
  found=None
  for i in range(12):
   destination=out/('device-proof-'+str(i)+'.json')
   r=run(['device','copy','from','--device',DEVICE,'--domain-type','appDataContainer','--domain-identifier',BUNDLE,'--source','Documents/jsnow-baked-shader-proof.json','--destination',destination],'copy-'+str(i),10,False)
   if r.returncode==0 and destination.is_file():
    data=json.loads(destination.read_text())
    if data.get('runID')==run_id and data.get('buildID')==b['buildID']:found=data;break
   time.sleep(1)
  if found is None:raise RuntimeError('No fresh matching device report; retained partial evidence')
  receipt['deviceReport']=found
  if found.get('bakedLibrarySHA256')!=b['bakedLibrarySHA256']:raise ValueError('Phone shader bytes differ from Mac baker outputs')
  if found.get('platform')!='iOS' or found.get('applicationShaderTranslationUsed') is not False:raise ValueError('Unexpected device execution path')
  if found.get('passed') is not True or found.get('exitCode')!=0:raise RuntimeError('Actual GPU pixel check needs investigation')
  receipt['status']='ACTUAL_IPHONE_GPU_PIXELS_FROM_MAC_BAKED_DXBC_LIBRARIES_VERIFIED_NOT_GAMEPLAY'
 except BaseException as e:
  receipt['failure']=type(e).__name__+': '+str(e);raise
 finally:
  receipt['finishedUTC']=datetime.now(timezone.utc).isoformat();receipt['sourceSHA256']={str(Path(__file__).resolve().relative_to(ROOT)):sha(Path(__file__).resolve())}
  (out/'receipt.json').write_text(json.dumps(receipt,indent=2)+'\n')
 print(json.dumps({'status':receipt['status'],'report':str(out/'receipt.json')}))

if __name__=='__main__':main()
