#!/usr/bin/env python3
"""Build the recorded Wine callback fix; preserve all vendored PE binaries."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess

from build_wine_arm64ec import SOURCE, PIN, TC, ROOT, inspect_binary, REQUIRED_EXPORTS

PATCH = ROOT / 'ThirdParty/patches/wine-arm64ec-protect-callback.patch'
MODULES = ROOT / 'ThirdParty/downloads/madeira/app/Madeira/arm64ec-windows'
STAGED = ROOT / 'ThirdParty/build/wine-callback-runtime/arm64ec-windows'


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify_source():
    if subprocess.check_output(['git', '-C', str(SOURCE), 'rev-parse', 'HEAD'], text=True).strip() != PIN:
        raise RuntimeError('Unexpected Wine source pin')
    changed = set(subprocess.check_output(['git', '-C', str(SOURCE), 'diff', '--name-only', 'HEAD'], text=True).splitlines())
    allowed = {'dlls/ntdll/unix/sync.c', 'dlls/ntdll/unix/system.c', 'dlls/ntdll/signal_arm64ec.c'}
    if 'dlls/nsi/nsi.c' in changed:
        observed = subprocess.check_output(['git', '-C', str(SOURCE), 'diff', '--binary', 'HEAD', '--', 'dlls/nsi/nsi.c'])
        if observed != (ROOT / 'ThirdParty/patches/wine-nsi-ios-fallback.patch').read_bytes():
            raise RuntimeError('NSI fallback differs from its recorded patch')
        allowed.add('dlls/nsi/nsi.c')
    if changed - allowed:
        raise RuntimeError('Unexpected tracked Wine source changes')
    diff = subprocess.check_output(['git', '-C', str(SOURCE), 'diff', '--binary', 'HEAD', '--',
                                    'dlls/ntdll/signal_arm64ec.c'])
    if diff != PATCH.read_bytes():
        raise RuntimeError('Callback source differs from the recorded patch')


def main():
    verify_source()
    subprocess.run(['python3', str(ROOT / 'Scripts/test_wine_protect_callback.py')], check=True)
    subprocess.run(['python3', str(ROOT / 'Scripts/prepare_wine_probe_bundle.py')], check=True)
    environment = os.environ.copy()
    bison = ROOT / 'ThirdParty/build/bison/bin/bison'
    environment['PATH'] = os.pathsep.join([str(TC), str(bison.parent), environment['PATH']])
    environment['BISON'] = str(bison)
    build = SOURCE / 'build-arm64ec'
    command = ['make', '-j2', 'dlls/ntdll/arm64ec-windows/ntdll.dll']
    log = ROOT / 'Reports/local/protect-callback-pe-build.log'
    with log.open('w') as out:
        subprocess.run(command, cwd=build, env=environment, stdout=out,
                       stderr=subprocess.STDOUT, check=True, timeout=900)
    STAGED.mkdir(parents=True, exist_ok=True)
    for module in MODULES.iterdir():
        if not module.is_file():
            raise RuntimeError('Unexpected module directory entry: ' + str(module))
        shutil.copy2(module, STAGED / module.name)
    output = STAGED / 'ntdll.dll'
    shutil.copy2(build / 'dlls/ntdll/arm64ec-windows/ntdll.dll', output)
    subprocess.run([str(TC / 'arm64ec-w64-mingw32-strip'), '--strip-debug', str(output)], check=True)
    binary = inspect_binary(output, REQUIRED_EXPORTS['ntdll'] | {'NtProtectVirtualMemory', 'LdrInitializeThunk',
                            'p_ios_jit_translate_addr', 'p_ios_jit_reverse_translate_addr'})
    record = {'status': 'COMPILED_NOT_EXECUTED', 'sourceCommit': PIN, 'patchSHA256': digest(PATCH),
              'sourceSHA256': digest(SOURCE / 'dlls/ntdll/signal_arm64ec.c'), 'binary': binary,
              'vendoredModuleSHA256': digest(MODULES / 'ntdll.dll'), 'hostRegressionPassed': True,
              'command': command, 'physicalIPhoneTested': False, 'gameplayVerified': False}
    (ROOT / 'Reports/wine-ntdll-callback-build.json').write_text(json.dumps(record, indent=2) + '\n')
    print('Corrected ARM64EC ntdll staged; vendored modules preserved; not executed', flush=True)


if __name__ == '__main__':
    main()
