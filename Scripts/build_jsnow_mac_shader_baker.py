#!/usr/bin/env python3
"""Build isolated offline Mac DXBC candidate compilers for iOS and Mac targets."""
import argparse
from datetime import datetime,timezone
import hashlib,json,os
from pathlib import Path
import subprocess

ROOT=Path(__file__).resolve().parents[1]
AIR=['airconv_context.cpp','air_type.cpp','air_signature.cpp','air_operations.cpp','dxbc_converter.cpp','dxbc_converter_gs.cpp','dxbc_converter_ts.cpp','dxbc_converter_basicblock.cpp','dxbc_converter_cfg.cpp','dxbc_instructions.cpp','dxbc_signature.cpp','metallib_writer.cpp','nt/air_builder.cpp','nt/dxbc_converter_base.cpp','transforms/lower_16bit_texread.cpp']

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--llvm',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
 if any(Path(x.strip()).name in {'make','cmake','clang','clang++','swiftc','swift-frontend','xcodebuild','ld'} for x in subprocess.check_output(['ps','-Ao','comm'],text=True).splitlines()):raise ValueError('Build lane occupied')
 llvm=a.llvm.resolve();provenance=json.loads((llvm/'provenance.json').read_text())
 for n,h in provenance['filesSHA256'].items():
  if sha(llvm/'prefix'/n)!=h:raise ValueError('LLVM private input changed: '+n)
 out=a.output.resolve();out.mkdir(parents=True,exist_ok=False)
 dxmt=ROOT/'ThirdParty/downloads/madeira/research/dxmt';src=dxmt/'src/airconv';lib=llvm/'prefix/lib'
 pin=subprocess.check_output(['git','-C',str(dxmt),'rev-parse','HEAD'],text=True).strip()
 if pin!='ca8a2516d819e7e1f366981825ad1f0d26f80fdd':raise ValueError('DXMT pin mismatch')
 if subprocess.check_output(['git','-C',str(dxmt),'diff','HEAD'])!=(ROOT/'ThirdParty/patches/dxmt-ios-local-d3d11.patch').read_bytes():raise ValueError('DXMT patch mismatch')
 record={'status':'INCOMPLETE','startedUTC':datetime.now(timezone.utc).isoformat(),'commands':[],'sourceSHA256':{},'phoneUsed':False,'gameExecuted':False,'backendRevision':pin,'llvmProvenanceSHA256':sha(llvm/'provenance.json')}
 lane=ROOT/'Reports/local/wine-pipeline.log'
 with lane.open('a') as f:f.write('\nJSNOW MAC SHADER BAKER sole sequential clang lane '+out.name+'\n')
 def run(cmd,name,timeout=180):
  cmd=list(map(str,cmd));record['commands'].append(cmd);record['stage']=name
  (out/'progress.json').write_text(json.dumps({'stage':name,'commands':len(record['commands'])}))
  with (out/(name+'.stdout')).open('w') as so,(out/(name+'.stderr')).open('w') as se:subprocess.run(cmd,cwd=ROOT,stdout=so,stderr=se,timeout=timeout,check=True)
 try:
  common=['xcrun','clang++','-std=c++20','-target','x86_64-apple-macos14.0','-O2','-fno-rtti','-fPIC','-fblocks','-Wno-extern-c-compat','-D_FILE_OFFSET_BITS=64','-D__STDC_CONSTANT_MACROS','-D__STDC_FORMAT_MACROS','-D__STDC_LIMIT_MACROS',
   '-I',dxmt/'include','-I',dxmt/'libs','-I',dxmt/'include/native/directx','-I',dxmt/'include/native/windows','-I',src,'-I',llvm/'prefix/include']
  objects=[];special={};dependencies=[]
  for target in ('ios','macos'):
   headers=out/('headers-'+target);headers.mkdir()
   for shader in sorted((src/'shaders').glob('*.metal')):
    air=headers/(shader.stem+'.air');header=headers/(shader.stem+'.h');sdk='iphoneos' if target=='ios' else 'macosx'
    triple='air64-apple-ios18.0' if target=='ios' else 'air64-apple-macos14.0'
    run(['xcrun','--sdk',sdk,'metal','-std=metal3.1','--target='+triple,'-c',shader,'-o',air],target+'-'+shader.stem+'-metal')
    run(['xxd','-n',shader.stem,'-i',air,header],target+'-'+shader.stem+'-header')
    record['sourceSHA256'][str(shader.relative_to(ROOT))]=sha(shader)
  for name in AIR:
   special_source=name in ('airconv_context.cpp','metallib_writer.cpp')
   for target in (('ios','macos') if special_source else ('ios',)):
    source=src/name;stem=source.stem+'-'+target;obj=out/(stem+'.o');dep=out/(stem+'.d');dependencies.append(dep)
    flags=['-I',out/('headers-'+target)] + (['-DPCG_IOS_SHADER_TARGET=1'] if target=='ios' else [])
    run([*common,*flags,'-fno-exceptions','-MMD','-MF',dep,'-c',source,'-o',obj],stem)
    (special.setdefault(target,[]) if special_source else objects).append(obj)
  for name in ('BlobContainer.cpp','DXBCUtils.cpp','ShaderBinary.cpp'):
   source=dxmt/'libs/DXBCParser'/name;obj=out/(source.stem+'.o');dep=out/(source.stem+'.d');dependencies.append(dep)
   run([*common,'-MMD','-MF',dep,'-c',source,'-o',obj],source.stem);objects.append(obj)
  libraries=[lib/('lib'+n+'.a') for n in __import__('install_jsnow_llvm15_host').LIBRARIES]
  for target in ('ios','macos'):
   obj=out/('wrapper-'+target+'.o');source=ROOT/'jsnow/Bakery/ShaderBake.cpp';dep=out/('wrapper-'+target+'.d');dependencies.append(dep)
   flags=['-DPCG_IOS_SHADER_TARGET=1'] if target=='ios' else []
   run([*common,*flags,'-Wall','-Wextra','-Werror','-MMD','-MF',dep,'-c',source,'-o',obj],'wrapper-'+target)
   run(['xcrun','clang++','-target','x86_64-apple-macos14.0',obj,*objects,*special[target],*libraries,'-L/usr/local/lib','-lzstd','-lz','-lxml2','-lcurses','-framework','CoreFoundation','-o',out/('shader-bake-'+target)],'link-'+target)
  for dep in dependencies:
   for n in dep.read_text().replace('\\\n',' ').split(':',1)[1].split():
    path=Path(n).resolve()
    if path.is_relative_to(ROOT):record['sourceSHA256'][str(path.relative_to(ROOT))]=sha(path)
  for path in [Path(__file__).resolve(),ROOT/'Scripts/install_jsnow_llvm15_host.py',ROOT/'ThirdParty/patches/dxmt-ios-local-d3d11.patch',llvm/'provenance.json',dxmt/'COPYING.GPL-3.0']:
   record['sourceSHA256'][str(path.relative_to(ROOT))]=sha(path)
  record['binarySHA256']={n:sha(out/n) for n in ('shader-bake-ios','shader-bake-macos')}
  record['status']='MAC_OFFLINE_DXBC_CANDIDATE_COMPILERS_BUILT_NOT_GAMEPLAY'
 except BaseException as e:
  record['failure']=type(e).__name__+': '+str(e);raise
 finally:
  record['finishedUTC']=datetime.now(timezone.utc).isoformat();(out/'receipt.json').write_text(json.dumps(record,indent=2)+'\n')
  with lane.open('a') as f:f.write('JSNOW MAC SHADER BAKER DONE '+record['status']+' lane released\n')
 print(json.dumps({'status':record['status'],'output':str(out)}))

if __name__=='__main__':main()
