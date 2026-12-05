#!/usr/bin/env python3
"""Check that original Android ART accepts a completed Winlator AOT artifact.

This is a bounded Mac build-tool VM. Loading an original application class and
observing its OAT executable mapping does not establish an Android UI or game.
"""
import argparse
import json
from pathlib import Path
import shlex
import shutil
import subprocess
import time
import zipfile

from build_android_system_probe_ios import ROOT, sha
from prepare_android_app_aot import SYSTEM_SHA, KERNEL_SHA, oat_value


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--compiled', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    p.add_argument('--timeout-seconds', type=int, default=180)
    a = p.parse_args()
    if not 30 <= a.timeout_seconds <= 300:
        raise ValueError('Bounded loader verification required')
    compiled, out = a.compiled.resolve(), a.output.resolve()
    if out.exists():
        raise ValueError('Fresh output required')
    if shutil.disk_usage(ROOT).free < 256 * 1024 * 1024:
        raise ValueError('Insufficient verification storage')
    receipt = json.loads((compiled/'result.json').read_text())
    if not receipt['passed'] or receipt['installed'] or receipt['compilerControlOnly']:
        raise ValueError('A complete, uninstalled original APK compilation is required')
    if receipt['systemSHA256'] != SYSTEM_SHA or receipt['kernelSHA256'] != KERNEL_SHA:
        raise ValueError('Pinned compiler environment required')
    if set(receipt['apps']) != {'HallowWinlator'}:
        raise ValueError('This loader check qualifies only the original Winlator APK')
    for name, digest in receipt['sourceSHA256'].items():
        if sha(ROOT/name) != digest:
            raise ValueError('Compiler source changed after qualification: '+name)
    item = receipt['apps']['HallowWinlator']
    if item['path'] != '/system/app/HallowWinlator/HallowWinlator.apk':
        raise ValueError('Original package location required')
    if item['sha256'] != 'ea5c81bf0e5b90a6b9ccb8007121ab6738c8646a5a60b341ce0ac2b33f1d100a':
        raise ValueError('Original Winlator APK required')
    source = compiled/'compiler-output'
    odex = source/'HallowWinlator.odex'
    if sha(odex) != receipt['artifacts']['HallowWinlator']['sha256']:
        raise ValueError('Compiled artifact changed')
    if sha(source/'HallowWinlator.vdex') != receipt['artifacts']['HallowWinlator'].get('vdexSHA256'):
        raise ValueError('A sealed, unchanged companion VDEX is required')
    bootclasspath = oat_value(odex.read_bytes(), 'bootclasspath')
    if oat_value(odex.read_bytes(), 'classpath') != 'PCL[]':
        raise ValueError('Expected original app class-loader context')
    args = json.loads((compiled/'arguments.json').read_text())
    kernel = Path(args[args.index('-kernel')+1])
    system = Path(next(arg.split('file=', 1)[1] for arg in args if 'id=source,format=raw' in arg))
    if sha(kernel) != KERNEL_SHA or sha(system) != SYSTEM_SHA:
        raise ValueError('Source kernel/system changed')
    out.mkdir(parents=True)
    share = out/'compiler-output'
    share.mkdir()
    for name in ['apex-info-list.xml', 'apex-mounts.txt', 'ld.config.txt',
                 'HallowWinlator.odex', 'HallowWinlator.vdex']:
        shutil.copyfile(source/name, share/name)
    shutil.copyfile(compiled/'initramfs.cpio', out/'initramfs.cpio')
    build = out/'fixture-build'
    build.mkdir()
    fixture = ROOT/'Tests/Fixtures/HallowAppAotLoadFixture.java'
    jdk = Path('/Library/Java/JavaVirtualMachines/jdk-17.jdk/Contents/Home')
    subprocess.run([str(jdk/'bin/javac'), '-J-Xmx128m', '-J-XX:ActiveProcessorCount=1',
                    '--release', '8', '-d', str(build), str(fixture)], check=True)
    d8 = Path.home()/'Library/Android/sdk/build-tools/35.0.0/lib/d8.jar'
    subprocess.run([str(jdk/'bin/java'), '-Xmx128m', '-XX:ActiveProcessorCount=1',
                    '-cp', str(d8), 'com.android.tools.r8.D8', '--min-api', '26',
                    '--output', str(build), str(build/'HallowAppAotLoadFixture.class')], check=True)
    with zipfile.ZipFile(share/'load-fixture.jar', 'w', compression=zipfile.ZIP_STORED) as z:
        z.write(build/'classes.dex', 'classes.dex')
    cache = 'system@app@HallowWinlator@HallowWinlator.apk@classes'
    (share/'compile.sh').write_text('\n'.join([
        '#!/system/bin/sh', 'set -eu', 'mkdir -p /data/dalvik-cache/arm64',
        'cp /hallow/HallowWinlator.odex /data/dalvik-cache/arm64/'+cache+'.dex',
        'cp /hallow/HallowWinlator.vdex /data/dalvik-cache/arm64/'+cache+'.vdex',
        '/system/bin/strace -f -tt -s 4096 -e trace=writev,exit_group '
        '-o /hallow/loader-syscalls.log /apex/com.android.art/bin/dalvikvm64 '
        '-Xusejit:false -Ximage:/system/framework/boot.art:/system/framework/boot-framework.art '
        '-Xbootclasspath:'+shlex.quote(bootclasspath)+' -cp /hallow/load-fixture.jar '
        'HallowAppAotLoadFixture '+shlex.quote(item['path'])+' com.winlator.MainActivity '+cache+'.dex '
        '> /hallow/load-result.log 2>&1',
        'grep -qx "HALLOW_APP_OAT_LOAD_PASS class=com.winlator.MainActivity" /hallow/load-result.log',
        'sha256sum /data/dalvik-cache/arm64/'+cache+'.dex '
        '/data/dalvik-cache/arm64/'+cache+'.vdex > /hallow/loaded-cache-sha256.txt',
        'echo HALLOW_APP_OAT_LOADER_VERIFIED', ''
    ]))
    original_args = args
    args = [arg.replace(str(compiled), str(out)) for arg in original_args]
    (out/'arguments.json').write_text(json.dumps(args, indent=2)+'\n')
    seals = {str(fixture.relative_to(ROOT)): sha(fixture),
             str(Path(__file__).resolve().relative_to(ROOT)): sha(Path(__file__))}
    (out/'inputs.json').write_text(json.dumps({'compilerResultSHA256': sha(compiled/'result.json'),
        'oatSHA256': sha(odex), 'vdexSHA256': sha(source/'HallowWinlator.vdex'),
        'sourceSHA256': seals}, indent=2)+'\n')
    start = time.monotonic()
    deadline = storage_abort = False
    with (out/'runner-out.log').open('w') as stdout, (out/'runner-err.log').open('w') as stderr:
        proc = subprocess.Popen(args, stdout=stdout, stderr=stderr)
        try:
            while proc.poll() is None:
                deadline = time.monotonic()-start >= a.timeout_seconds
                storage_abort = shutil.disk_usage(ROOT).free < 128 * 1024 * 1024
                if deadline or storage_abort:
                    proc.terminate()
                    break
                time.sleep(1)
            try:
                proc.wait(timeout=8)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait()
    serial = (out/'serial.log').read_text(errors='replace')
    log = (share/'load-result.log').read_text(errors='replace') if (share/'load-result.log').exists() else ''
    cache_hashes = (share/'loaded-cache-sha256.txt').read_text().splitlines() if (share/'loaded-cache-sha256.txt').exists() else []
    # A normal runtime fallback must not silently replace the prepared OAT and
    # turn this into a check of a different, newly compiled cache artifact.
    loaded_cache_unchanged = (len(cache_hashes) == 2 and
                             cache_hashes[0].split()[0] == sha(odex) and
                             cache_hashes[1].split()[0] == sha(source/'HallowWinlator.vdex'))
    unchanged = (sha(system) == SYSTEM_SHA and sha(kernel) == KERNEL_SHA and
                 all(sha(ROOT/n) == digest for n, digest in seals.items()) and
                 sha(odex) == receipt['artifacts']['HallowWinlator']['sha256'])
    passed = (proc.returncode == 0 and not deadline and not storage_abort and unchanged and loaded_cache_unchanged and
              'HALLOW_APP_OAT_LOADER_VERIFIED' in serial and 'HALLOW_APP_OAT_MAPPING ' in log)
    result = {'scope': 'Mac-only original APK class/OAT loading, not Android UI or gameplay',
              'passed': passed, 'elapsedSeconds': time.monotonic()-start,
              'returnCode': proc.returncode, 'deadlineReached': deadline, 'storageAbort': storage_abort,
              'sourceUnchanged': unchanged, 'guestJITEnabled': False,
              'loadedCacheUnchanged': loaded_cache_unchanged,
              'individualCompiledMethodsExecuted': False, 'installed': False,
              'androidActivityQualified': False, 'gtaGameplayQualified': False,
              'fpsQualified': False, 'log': log}
    (out/'result.json').write_text(json.dumps(result, indent=2)+'\n')
    print(json.dumps(result))
    if not passed:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
