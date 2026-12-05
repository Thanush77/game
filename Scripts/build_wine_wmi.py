#!/usr/bin/env python3
"""Build pinned Wine WMI and its dynamically loaded ATL registrar."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
from build_wine_arm64ec import SOURCE, PIN, TC, inspect_binary

ROOT = Path(__file__).resolve().parents[1]
if subprocess.check_output(['git', '-C', str(SOURCE), 'rev-parse', 'HEAD'], text=True).strip() != PIN:
    raise SystemExit('Unexpected Wine source pin')
source_diff = subprocess.check_output(['git', '-C', str(SOURCE), 'diff', '--binary', 'HEAD'])
changed = subprocess.check_output(['git', '-C', str(SOURCE), 'diff', '--name-only', 'HEAD'], text=True).splitlines()
# Existing native iOS adaptations are outside this PE build. Require the
# Windows sources, headers and tools to remain exactly at the pinned commit.
if set(changed) - {'dlls/ntdll/unix/sync.c', 'dlls/ntdll/unix/system.c', 'dlls/ntdll/signal_arm64ec.c'}:
    raise SystemExit('Unexpected changes in Wine PE build inputs')
if 'dlls/ntdll/signal_arm64ec.c' in changed:
    from build_wine_ntdll_callback import verify_source
    verify_source()
env = os.environ.copy()
bison = ROOT / 'ThirdParty/build/bison/bin/bison'
env['PATH'] = os.pathsep.join([str(TC), str(bison.parent), env['PATH']])
env['BISON'] = str(bison)
build = SOURCE / 'build-arm64ec'
with (ROOT / 'Reports/local/services-startup/wbemprox-build.log').open('w') as log:
    # This local build names EC outputs arm64ec-windows, while pinned WIDL's
    # architecture-directory lookup uses aarch64-windows. Give the actual
    # built type-library directory explicitly, without altering Wine sources.
    subprocess.run(['make', '-j2', 'dlls/stdole2.tlb/arm64ec-windows/stdole2.tlb'], cwd=build,
                   env=env, stdout=log, stderr=subprocess.STDOUT, check=True, timeout=900)
    subprocess.run(['tools/widl/widl', '-o', 'dlls/atl100/arm64ec-windows/atl_lib_t.res',
                    '-b', 'arm64ec-windows', '--nostdinc',
                    '-Ldlls/stdole2.tlb/arm64ec-windows', '-Idlls/atl100', '-I../dlls/atl100',
                    '-I../dlls/atl', '-Iinclude', '-I../include', '-I../include/msvcrt',
                    '-D_UCRT', '-D__WINESRC__', '-D_ATL_VER=_ATL_VER_100', '../dlls/atl/atl_lib.idl'],
                   cwd=build, env=env, stdout=log, stderr=subprocess.STDOUT, check=True, timeout=120)
    subprocess.run(['make', '-j2', 'dlls/wbemprox/arm64ec-windows/wbemprox.dll',
                    'dlls/atl100/arm64ec-windows/atl100.dll'], cwd=build,
                   env=env, stdout=log, stderr=subprocess.STDOUT, check=True, timeout=900)
modules = ROOT / 'ThirdParty/downloads/madeira/app/Madeira/arm64ec-windows'
records = []
for name, exports in [('wbemprox', {'DllRegisterServer', 'DllUnregisterServer', 'DllGetClassObject'}),
                      ('atl100', {'AtlCreateRegistrar'})]:
    binary = build / f'dlls/{name}/arm64ec-windows/{name}.dll'
    record = inspect_binary(binary, exports)
    pe = json.loads(subprocess.check_output([str(ROOT / '.build/debug/runtime-tool'), 'inspect', str(binary)]))
    imports = sorted({entry['library'].lower() for entry in pe['imports']})
    missing = [module for module in imports if not module.startswith(('api-ms-', 'ext-ms-'))
               and not (modules / module).is_file()]
    if missing:
        raise SystemExit(name + ' dependencies missing: ' + ', '.join(missing))
    destination = ROOT / f'Reports/local/windows-fixtures/{name}.dll'
    shutil.copy2(binary, destination)
    record.update(imports=imports, bundledPath=str(destination.relative_to(ROOT)))
    records.append(record)
record = records[0]
record.update(status='COMPILED_NOT_EXECUTED', sourceCommit=PIN,
              nativeSourceDiffSHA256=hashlib.sha256(source_diff).hexdigest(),
              dynamicRegistrar=records[1],
              dynamicRegistrarRequiredBy='libs/winecrt0/register.c create_registrar',
              registrarTypeLibrarySHA256=hashlib.sha256(
                  (build / 'dlls/stdole2.tlb/arm64ec-windows/stdole2.tlb').read_bytes()).hexdigest(),
              gameplayVerified=False)
(ROOT / 'Reports/wine-wmi-build.json').write_text(json.dumps(record, indent=2) + '\n')
print('Wine wbemprox and ATL registrar built; dependencies present; not executed')
