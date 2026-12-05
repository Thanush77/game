#!/usr/bin/env python3
"""Build the recorded NSI fallback and stage it beside the corrected NTDLL."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
from build_wine_ntdll_callback import verify_source, SOURCE, PIN, TC, ROOT, inspect_binary

PATCH = ROOT / 'ThirdParty/patches/wine-nsi-ios-fallback.patch'
verify_source()
observed = subprocess.check_output(['git','-C',str(SOURCE),'diff','--binary','HEAD','--','dlls/nsi/nsi.c'])
if observed != PATCH.read_bytes():
    raise SystemExit('Unexpected NSI source changes')
callback = json.loads((ROOT / 'Reports/wine-ntdll-callback-build.json').read_text())
ntdll = ROOT / callback['binary']['path']
if hashlib.sha256(ntdll.read_bytes()).hexdigest() != callback['binary']['sha256']:
    raise SystemExit('Corrected NTDLL binary changed')
environment = os.environ.copy()
environment['PATH'] = os.pathsep.join([str(TC),str(ROOT / 'ThirdParty/build/bison/bin'),environment['PATH']])
command = ['make','-j2','dlls/nsi/arm64ec-windows/nsi.dll']
with (ROOT / 'Reports/local/network-nsi-pe-build.log').open('w') as log:
    subprocess.run(command,cwd=SOURCE / 'build-arm64ec',env=environment,
                   stdout=log,stderr=subprocess.STDOUT,check=True,timeout=900)
staged = ROOT / 'ThirdParty/build/wine-network-runtime/arm64ec-windows'
staged.mkdir(parents=True,exist_ok=True)
for module in ntdll.parent.iterdir():
    if not module.is_file(): raise RuntimeError('Unexpected module directory entry')
    shutil.copy2(module,staged / module.name)
output = staged / 'nsi.dll'
shutil.copy2(SOURCE / 'build-arm64ec/dlls/nsi/arm64ec-windows/nsi.dll',output)
subprocess.run([str(TC / 'arm64ec-w64-mingw32-strip'),'--strip-debug',str(output)],check=True)
binary = inspect_binary(output,{'NsiEnumerateObjectsAllParametersEx','NsiGetAllParametersEx','NsiGetParameterEx'})
record = {'status':'COMPILED_NOT_EXECUTED','sourceCommit':PIN,'binary':binary,
          'patchSHA256':hashlib.sha256(PATCH.read_bytes()).hexdigest(),
          'sourceSHA256':hashlib.sha256((SOURCE / 'dlls/nsi/nsi.c').read_bytes()).hexdigest(),
          'ntdllSHA256':callback['binary']['sha256'],'command':command,'gameplayVerified':False}
(ROOT / 'Reports/wine-nsi-build.json').write_text(json.dumps(record,indent=2)+'\n')
print('NSI ARM64EC fallback built and audited; corrected NTDLL preserved; not executed')
