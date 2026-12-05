#!/usr/bin/env python3
"""Install private pinned LLVM15 headers/static libraries; never run package scripts."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tarfile
import zipfile

PACKAGE='llvmdev-15.0.7-h7001e86_1.conda'
URL='https://conda.anaconda.org/conda-forge/osx-64/'+PACKAGE
SHA='c409a29980a89955b9b4c14c473e372f16c280bee3678e7612baed493fbfe886'
LIBRARIES=['LLVMPasses','LLVMTarget','LLVMObjCARCOpts','LLVMCoroutines','LLVMipo','LLVMInstrumentation','LLVMVectorize','LLVMLinker','LLVMIRReader','LLVMAsmParser','LLVMFrontendOpenMP','LLVMScalarOpts','LLVMInstCombine','LLVMAggressiveInstCombine','LLVMTransformUtils','LLVMBitWriter','LLVMAnalysis','LLVMProfileData','LLVMSymbolize','LLVMDebugInfoPDB','LLVMDebugInfoMSF','LLVMDebugInfoDWARF','LLVMObject','LLVMTextAPI','LLVMMCParser','LLVMMC','LLVMDebugInfoCodeView','LLVMBitReader','LLVMCore','LLVMRemarks','LLVMBitstreamReader','LLVMBinaryFormat','LLVMSupport','LLVMDemangle']

def sha(path):
 h=hashlib.sha256()
 with path.open('rb') as f:
  for b in iter(lambda:f.read(1048576),b''):h.update(b)
 return h.hexdigest()

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
 out=a.output.resolve();out.mkdir(parents=True,exist_ok=True);package=out/PACKAGE
 if not package.exists():subprocess.run(['curl','--fail','--location','--silent','--show-error','--connect-timeout','15','--max-time','180',URL,'-o',str(package)],check=True)
 if sha(package)!=SHA:raise ValueError('LLVM package checksum mismatch')
 zstd=shutil.which('zstd')
 if not zstd:raise ValueError('Existing zstd tool required for pinned package')
 prefix=out/'prefix';prefix.mkdir(exist_ok=True)
 expected={'lib/lib'+n+'.a' for n in LIBRARIES};files={}
 env=os.environ.copy();env['LC_ALL']='C'
 with zipfile.ZipFile(package) as z:
  if set(z.namelist())!={'metadata.json','pkg-'+PACKAGE[:-6]+'.tar.zst','info-'+PACKAGE[:-6]+'.tar.zst'}:raise ValueError('Unexpected package members')
  for part in ('pkg-','info-'):
   name=part+PACKAGE[:-6]+'.tar.zst';archive=out/name
   if not archive.exists():archive.write_bytes(z.read(name))
   elif sha(archive)!=hashlib.sha256(z.read(name)).hexdigest():raise ValueError('Changed extracted payload')
   proc=subprocess.Popen([zstd,'-dc',str(archive)],stdout=subprocess.PIPE,stderr=subprocess.PIPE,env=env)
   try:
    with tarfile.open(fileobj=proc.stdout,mode='r|') as tar:
     for m in tar:
      wanted=m.name in expected or m.name.startswith(('include/llvm/','include/llvm-c/','info/licenses/')) or m.name in ('info/index.json','info/about.json','info/recipe/meta.yaml')
      if not wanted or m.isdir():continue
      if not m.isfile() or m.name.startswith('/') or any(x in ('','.','..') for x in m.name.split('/')) or m.size>100_000_000:raise ValueError('Unsupported package entry')
      target=prefix/m.name;target.parent.mkdir(parents=True,exist_ok=True)
      if target.is_symlink() or any(x.is_symlink() for x in target.parents if x!=prefix.parent):raise ValueError('Package destination symlink')
      data=tar.extractfile(m).read();h=hashlib.sha256(data).hexdigest()
      if len(data)!=m.size:raise ValueError('Short package entry')
      if target.exists():
       if sha(target)!=h:raise ValueError('Existing private LLVM file changed: '+m.name)
      else:target.write_bytes(data)
      files[m.name]=h
   finally:
    proc.stdout.close();err=proc.stderr.read();code=proc.wait(timeout=15)
    if code:raise ValueError('zstd extraction failed: '+err.decode(errors='replace'))
 if not expected.issubset(files) or not any(n.startswith('info/licenses/') for n in files):raise ValueError('Missing libraries/licenses')
 record={'version':'15.0.7','package':PACKAGE,'url':URL,'packageSHA256':SHA,'sourcePackageAPI':'https://api.anaconda.org/release/conda-forge/llvmdev/15.0.7','selectedLicense':'Apache-2.0 WITH LLVM-exception','scriptsExecuted':False,'filesSHA256':files,'zstdSHA256':sha(Path(zstd))}
 (out/'provenance.json').write_text(json.dumps(record,indent=2,sort_keys=True)+'\n')
 print(json.dumps({'privateFiles':len(files),'archives':len(expected),'version':record['version']}))

if __name__=='__main__':main()
