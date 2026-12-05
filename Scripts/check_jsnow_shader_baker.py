#!/usr/bin/env python3
"""Check the actual automatic DXBC candidate baker, failure isolation and reuse."""
import argparse
from copy import deepcopy
from datetime import datetime,timezone
import hashlib,json,subprocess,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'jsnow/Bakery'))
from auto_baker import bake,read_json,sha,identity
from shader_baker import library_valid

def h(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 p=argparse.ArgumentParser(description=__doc__)
 for name in ('upload','compiler-build','tool','output'):p.add_argument('--'+name,type=Path,required=True)
 a=p.parse_args();out=a.output.resolve();out.mkdir(parents=True,exist_ok=False)
 upload=a.upload.resolve();build=a.compiler_build.resolve();compiler=build/'shader-bake-ios'
 upstream=json.loads((upload/'receipt.json').read_text());built=json.loads((build/'receipt.json').read_text())
 if upstream['status']!='PASS_LOCAL_NATIVE_UPLOAD_ASAN' or built['status']!='MAC_OFFLINE_DXBC_CANDIDATE_COMPILERS_BUILT_NOT_GAMEPLAY':raise ValueError('Upstream qualification missing')
 for record in (upstream,built):
  for name,digest in record['sourceSHA256'].items():
   if h(ROOT/name)!=digest:raise ValueError('Current upstream source mismatch: '+name)
 for name,digest in built['binarySHA256'].items():
  if h(build/name)!=digest:raise ValueError('Compiler changed')
 sources=[Path(__file__).resolve(),ROOT/'jsnow/Bakery/auto_baker.py',ROOT/'jsnow/Bakery/shader_baker.py',ROOT/'jsnow/Bakery/dds_texture.py']
 receipt={'status':'INCOMPLETE','startedUTC':datetime.now(timezone.utc).isoformat(),
  'sourceSHA256':{str(p.relative_to(ROOT)):h(p) for p in sources},'uploadReceiptSHA256':h(upload/'receipt.json'),
  'compilerReceiptSHA256':h(build/'receipt.json'),'pdfSHA256':h(ROOT/'Experiments/JSNOW Engine — Invention Plan.pdf'),
  'liveTelegram':False,'phoneUsed':False,'gameExecuted':False,'wholeGamePrepared':False,'fps120Qualified':False,'phone10PercentQualified':False,'fiveHourHeatQualified':False,'commands':[]}
 controls=[]
 def check(ok,label):
  if not ok:raise AssertionError(label)
  controls.append(label)
 proof=upload/'bake-proof';index,index_bytes=read_json(proof/'index.json');source=proof/'source'
 jobs=[read_json(p)[0] for p in (proof/'inbox').glob('*.json')]
 shaders=[w for w in jobs if w['task']['format']=='directx-shader-container'];cache=out/'cache'
 def run(w,idx=index,raw=index_bytes,original=source,owner=42,root=cache,tool=compiler):
  return bake(w,idx,raw,original,root,a.tool,owner,shader_tool=tool)
 def rejected(w,label,**kw):
  try:run(w,**kw)
  except (OSError,ValueError):controls.append(label)
  else:raise AssertionError(label)
 try:
  initial=[];byname={}
  for w in shaders:
   result=run(w);initial.append(result);marker=Path(result['artifact']);record=json.loads(marker.read_text());byname[record['reflection']['stage']]=(w,marker)
   data=(marker.parent/'shader.metallib').read_bytes();library_valid(data)
   check(result['status']=='shader-candidate-prepared' and not result['reused'],'actual acknowledged '+w['path']+' compiles to an iOS Metal library')
   check(sha(data)==record['output']['sha256'] and record['reflection']['target']=='ios18.0-metal3.1','actual library hash/platform bound to '+w['path'])
   check(not record['runtimeBindingQualified'] and not result['canPlay'],'prepared shader candidate does not qualify a game '+w['path'])
  check(set(byname)=={'vertex','pixel'},'both real shader stages were classified by production upload intake')
  (out/'initial-results.json').write_text(json.dumps(initial,indent=2)+'\n')
  saved={}
  hidden=proof/'source-hidden';source.rename(hidden)
  try:
   for w in shaders:
    result=run(w);marker=Path(result['artifact']);saved[w['path']]=(marker.parent/'shader.metallib').read_bytes()
    check(result['reused'],'cached '+w['path']+' does not need original download')
  finally:hidden.rename(source)
  w,marker=byname['pixel'];target=marker.parent/'shader.metallib';data=target.read_bytes();target.write_bytes(data[:-1]+bytes([data[-1]^1]))
  check(not run(w)['reused'] and target.read_bytes()==saved[w['path']],'corrupt Metal output rebuilt byte-exactly')
  check(any(p.name.startswith(marker.parent.name+'.invalid-') for p in marker.parent.parent.iterdir()),'damaged shader cache preserved for diagnosis')
  record=json.loads(marker.read_text());record['reflection']['target']='macos14.4-metal3.1';marker.write_text(json.dumps(record))
  check(not run(w)['reused'],'forged cached target cannot reuse as iOS')
  record=json.loads(marker.read_text());record['version']=True;marker.write_text(json.dumps(record))
  check(not run(w)['reused'],'Boolean cannot impersonate cached shader schema')
  rejected(w,'foreign owner rejected before converter',owner=99)
  bad=deepcopy(w);bad['parts']=[];rejected(bad,'incomplete shader upload rejected')
  bad=deepcopy(w);bad['indexSHA256']='0'*64;rejected(bad,'shader cannot be rebound to a different index')
  bad=deepcopy(w);bad['task']['cacheKey']='0'*64;rejected(bad,'forged recipe/content key rejected')
  rejected(w,'Mac-target compiler cannot manufacture an iOS candidate',tool=build/'shader-bake-macos',root=out/'wrong-target')
  path=source/w['path'];original=path.read_bytes();path.write_bytes(original[:-1]+bytes([original[-1]^1]))
  try:rejected(w,'source mutation rejected before compilation',root=out/'changed-source')
  finally:path.write_bytes(original)
  moved=source/(w['path']+'.hidden');path.rename(moved);path.symlink_to(moved.name)
  try:rejected(w,'source symlink rejected',root=out/'symlink-source')
  finally:path.unlink();moved.rename(path)
  check(run(w)['reused'],'rejections preserve valid reusable artifact')
  def scenario(label,data):
   folder=out/('source-'+label);folder.mkdir();(folder/'shader.dxbc').write_bytes(data)
   part={'offset':0,'size':len(data),'sha256':sha(data)}
   file={'index':0,'path':'shader.dxbc','size':len(data),'sha256':sha(data),'parts':[part]}
   idx={'version':1,'owner':42,'upload':'a'*32,'game':'ShaderControl','files':[file]};raw=json.dumps(idx,sort_keys=True,separators=(',',':')).encode()
   source_id=identity(['jsnow-bake-source-v1','shader.dxbc',str(len(data)),sha(data)])
   task={'file':0,'format':'directx-shader-container','operation':'prepare-metal-shader','cacheKey':identity(['jsnow-bake-v1','ios-arm64-metal-v1',source_id,'shader.dxbc',sha(data),'directx-shader-container','prepare-metal-shader'])}
   job={'version':1,'owner':42,'upload':'a'*32,'indexSHA256':sha(raw),'sourceSHA256':source_id,'task':task,'path':'shader.dxbc','bytes':len(data),'sha256':sha(data),'parts':[dict(part,message=1048576)]}
   return job,idx,raw,folder
  malformed=bytearray(original);malformed[24]^=1
  job,idx,raw,folder=scenario('malformed',bytes(malformed))
  try:run(job,idx,raw,folder)
  except ValueError:controls.append('malformed native shader input rejects with no candidate publication')
  else:raise AssertionError('malformed accepted')
  check(any(cache.rglob('failure.json')),'native shader failure diagnostic retained without original source snapshot')
  # Change a structurally bounded opcode to an unimplemented profile operation.
  unsupported=bytearray(original);count=int.from_bytes(original[28:32],'little')
  for i in range(count):
   offset=int.from_bytes(original[32+4*i:36+4*i],'little')
   if original[offset:offset+4] in (b'SHDR',b'SHEX'):
    token=int.from_bytes(original[offset+16:offset+20],'little');unsupported[offset+16:offset+20]=(token&~2047).to_bytes(4,'little');break
  job,idx,raw,folder=scenario('unsupported',bytes(unsupported));r=run(job,idx,raw,folder)
  check(r['status']=='requires-format-or-game-recipe' and not r['canPlay'],'unknown shader operation stays explicit')
  check(Path(r['diagnostic']).joinpath('failure.json').is_file(),'unsupported shader keeps diagnostic')
  missing=bytearray(original)
  for i in range(count):
   offset=int.from_bytes(original[32+4*i:36+4*i],'little')
   if original[offset:offset+4] in (b'SHDR',b'SHEX'):missing[offset:offset+4]=b'DXIL';break
  job,idx,raw,folder=scenario('DXIL',bytes(missing));r=run(job,idx,raw,folder)
  check(r['status']=='requires-format-or-game-recipe','DXIL cannot silently pass through the DXBC profile')
  check(not any(cache.rglob('*.dxbc')),'cache and diagnostics do not retain second copies of source bytecode')
  inbox=out/'watch-inbox';inbox.mkdir();(inbox/'invalid.json').write_text('{"version":0}')
  cmd=[sys.executable,str(ROOT/'jsnow/Bakery/auto_baker.py'),'--watch','--poll-seconds','0.1','--inbox',str(inbox),'--index',str(proof/'index.json'),'--source',str(source),'--cache',str(cache),'--tool',str(a.tool.resolve()),'--shader-tool',str(compiler),'--owner','42'];receipt['commands'].append(cmd)
  with (out/'watch.stdout').open('w') as so,(out/'watch.stderr').open('w') as se:
   child=subprocess.Popen(cmd,stdout=so,stderr=se,cwd=ROOT)
   try:
    deadline=time.monotonic()+5
    while time.monotonic()<deadline and 'bake-job-rejected' not in (out/'watch.stdout').read_text():
     if child.poll() is not None:raise RuntimeError('watcher exited')
     time.sleep(0.05)
    check('bake-job-rejected' in (out/'watch.stdout').read_text(),'watcher reports a malformed work item')
    pending=inbox/'next.pending';pending.write_text(json.dumps(w));pending.rename(inbox/'shader.json')
    deadline=time.monotonic()+5
    while time.monotonic()<deadline and 'shader-candidate-prepared' not in (out/'watch.stdout').read_text():
     if child.poll() is not None:raise RuntimeError('watcher exited')
     time.sleep(0.05)
    check('shader-candidate-prepared' in (out/'watch.stdout').read_text(),'actual watched CLI accepts an arriving shader despite unrelated failed work')
   finally:child.terminate();child.wait(timeout=5)
  for name,digest in receipt['sourceSHA256'].items():
   if h(ROOT/name)!=digest:raise ValueError('Source changed during controls')
  receipt['status']='ACTUAL_UPLOAD_DXBC_TO_IOS_METAL_CANDIDATES_CACHE_AND_REJECTION_VERIFIED_NOT_GAMEPLAY'
 except BaseException as e:receipt['failure']=type(e).__name__+': '+str(e);raise
 finally:
  receipt['controls']=controls;receipt['finishedUTC']=datetime.now(timezone.utc).isoformat();receipt['artifactsSHA256']={str(p.relative_to(out)):h(p) for p in out.rglob('*') if p.is_file() and p.name!='receipt.json'}
  (out/'receipt.json').write_text(json.dumps(receipt,indent=2)+'\n')
 print(json.dumps({'status':receipt['status'],'controls':len(controls)}))

if __name__=='__main__':main()
