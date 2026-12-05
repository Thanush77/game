#!/usr/bin/env python3
"""Precompile original Android APKs in a small, headless build-time VM.

The original Android system is read-only. Compiler outputs are isolated and
never installed automatically. This does not qualify Android/GTA performance.
"""
import argparse
import hashlib
import json
import re
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import time
import xml.etree.ElementTree as ET
import zipfile

from android_kernel_modules import load as load_modules
from build_android_system_probe_ios import ROOT, archive_entry, sha

SYSTEM_SHA = '933e93c33aa8d37cc877d31ca0b1f7b97b2ada0a4b113c768b1776aabe111e29'
KERNEL_SHA = '46618648b9028844a92d4a62c095c6c9bc9eb008b2feb80d9de80a02b9118081'
APPS = {
    'SystemUI': '/system_ext/priv-app/SystemUI/SystemUI.apk',
    'Launcher3QuickStep': '/system_ext/priv-app/Launcher3QuickStep/Launcher3QuickStep.apk',
    'HallowWinlator': '/system/app/HallowWinlator/HallowWinlator.apk',
}


def cache_stats(path):
    """Read-only QMP observation of this Mac build VM, never an iPhone JIT API."""
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as conn:
        conn.settimeout(1)
        conn.connect(str(path))
        with conn.makefile('rwb', buffering=0) as stream:
            greeting = json.loads(stream.readline(65536))
            if 'QMP' not in greeting:
                raise ValueError('QMP greeting missing')

            def command(name, arguments=None):
                request = {'execute': name, 'id': name}
                if arguments is not None:
                    request['arguments'] = arguments
                stream.write(json.dumps(request).encode()+b'\r\n')
                for _ in range(32):
                    reply = json.loads(stream.readline(65536))
                    if reply.get('id') == name:
                        if 'error' in reply:
                            raise ValueError(str(reply['error']))
                        return reply['return']
                raise ValueError('QMP response missing')

            command('qmp_capabilities')
            return {'status': command('query-status'),
                    'translation': command('human-monitor-command', {'command-line': 'info jit'})}


def oat_value(blob, key):
    # Require a complete dictionary key: "classpath" is also a suffix of
    # "bootclasspath", and must never retrieve the latter's value.
    marker = b'\0' + key.encode() + b'\0'
    start = blob.find(marker)
    if start < 0:
        raise ValueError('Missing OAT metadata: ' + key)
    return blob[start + len(marker):].split(b'\0', 1)[0].decode()


def busybox(initrd):
    raw = initrd.read_bytes()
    pos = 0
    while pos < len(raw):
        header = raw[pos:pos+110]
        if header[:6] != b'070701':
            raise ValueError('Generated newc archive required')
        values = [int(header[6+8*i:14+8*i], 16) for i in range(13)]
        name = raw[pos+110:pos+110+values[11]-1].decode()
        start = (pos+110+values[11]+3) & ~3
        if name == 'bin/busybox':
            result = raw[start:start+values[6]]
            if hashlib.sha256(result).hexdigest() != 'a6bb1e6e349cbdfa690a78cd0017413c5446bdae02ee003ceb682d4ae1a004ff':
                raise ValueError('Pinned BusyBox required')
            return result
        pos = (start+values[6]+3) & ~3
        if name == 'TRAILER!!!':
            break
    raise ValueError('BusyBox missing')


def apex_identity(blob):
    """Read name/version from the original ApexManifest protobuf (fields 1/2)."""
    pos, fields = 0, {}

    def varint():
        nonlocal pos
        value = 0
        for shift in range(0, 70, 7):
            if pos >= len(blob):
                raise ValueError('Truncated APEX manifest')
            byte = blob[pos]
            pos += 1
            value |= (byte & 127) << shift
            if not byte & 128:
                return value
        raise ValueError('Invalid APEX varint')

    while pos < len(blob):
        tag = varint()
        field, wire = tag >> 3, tag & 7
        if wire == 0:
            value = varint()
        elif wire == 2:
            size = varint()
            if pos + size > len(blob):
                raise ValueError('Truncated APEX string')
            value = blob[pos:pos+size]
            pos += size
        elif wire in (1, 5):
            pos += 8 if wire == 1 else 4
            if pos > len(blob):
                raise ValueError('Truncated APEX fixed field')
            continue
        else:
            raise ValueError('Unsupported APEX wire type')
        if field in (1, 2):
            fields[field] = value
    if not isinstance(fields.get(1), bytes) or not isinstance(fields.get(2), int):
        raise ValueError('APEX name/version missing')
    return fields[1].decode(), fields[2]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--base', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    p.add_argument('--app', choices=list(APPS), action='append')
    p.add_argument('--trace-compiler', action='store_true', help='Diagnostic syscalls from the original guest strace; not a timing trial')
    p.add_argument('--compiler-log-trace', action='store_true', help='Capture only original compiler log writes and exit status, avoiding full syscall tracing')
    p.add_argument('--reuse-verified-dex', action='store_true', help='Supply the original matching VDEX to Android\'s normal checksum-validating compiler')
    p.add_argument('--compiler-control-only', action='store_true', help='Compile and execute the tiny authored control before attempting any original APK')
    p.add_argument('--timeout-seconds', type=int, default=180)
    p.add_argument('--compiler-watchdog-seconds', type=int, default=570,
                   help='Bounded build-time ART watchdog; does not change the phone runtime')
    p.add_argument('--translation-cache-mib', type=int, choices=[16, 64, 128], default=16,
                   help='Mac compiler VM translation cache only; not a phone performance setting')
    p.add_argument('--collect-cache-stats', action='store_true', help='Observe Mac compiler VM cache through a private local QMP socket')
    a = p.parse_args()
    if not 10 <= a.timeout_seconds <= 3660:
        raise ValueError('Bounded compiler timeout required')
    if not 1 <= a.compiler_watchdog_seconds <= 3600:
        raise ValueError('Bounded ART compiler watchdog required')
    if a.compiler_log_trace and a.trace_compiler:
        raise ValueError('Choose full syscall tracing or compiler-log tracing')
    base, out = a.base.resolve(), a.output.resolve()
    if out.exists():
        raise ValueError('Fresh output required; earlier evidence must be retained')
    initial_free = shutil.disk_usage(ROOT).free
    # The host can allocate additional swap while this ARM compiler VM runs.
    # A previous 780-MiB start exhausted storage before the compiler finished.
    if initial_free < 1024*1024*1024:
        raise ValueError('At least 1 GiB free build storage is required; 5 GiB is recommended')
    sys.path.insert(0, str(base/'python-libs'))
    from dissect.extfs import ExtFS
    system = base/'android-system-preinstalled-v1/system.img'
    kernel = base/'ubuntu-kernel-5.15/kernel.Image'
    if sha(system) != SYSTEM_SHA or sha(kernel) != KERNEL_SHA:
        raise ValueError('Pinned system/kernel required')
    with system.open('rb') as stream:
        fs = ExtFS(stream)
        odex = fs.get('/system/system_ext/priv-app/SystemUI/oat/arm64/SystemUI.odex').open().read()
        bootclasspath = oat_value(odex, 'bootclasspath')
        context = oat_value(odex, 'classpath')
        if context != 'PCL[]' or oat_value(odex, 'compiler-filter') != 'verify':
            raise ValueError('Expected original SystemUI compilation metadata')
        apex_xml = ET.Element('apex-info-list')
        apex_seals = {}
        apex_mounts = []
        for node in fs.get('/system/apex').iterdir():
            if node.filename in ('.', '..') or node.filetype != 16384:
                continue
            manifest = fs.get('/system/apex/'+node.filename+'/apex_manifest.pb').open().read()
            name, version = apex_identity(manifest)
            if not all(re.fullmatch(r'[a-zA-Z0-9_.]+', s) and s not in ('.', '..') for s in [name, node.filename]):
                raise ValueError('Invalid APEX name')
            # The vndk.current source directory legitimately installs as the
            # versioned name in its original manifest (com.android.vndk.v33).
            apex_mounts.append(node.filename+' '+name)
            apex_seals[name] = hashlib.sha256(manifest).hexdigest()
            physical = '/system/apex/'+node.filename
            ET.SubElement(apex_xml, 'apex-info', moduleName=name, modulePath=physical,
                          preinstalledModulePath=physical, versionCode=str(version),
                          versionName='', isFactory='true', isActive='true', lastUpdateMillis='0')
        inputs = {}
        for name in ([] if a.compiler_control_only else (a.app or ['SystemUI'])):
            guest = APPS[name]
            physical = '/system' + guest if guest.startswith('/system_ext/') else guest
            data = fs.get(physical).open().read()
            inputs[name] = {'path': guest, 'sha256': hashlib.sha256(data).hexdigest(), 'bytes': len(data)}
            if a.reuse_verified_dex and name != 'HallowWinlator':
                guest_vdex = str(Path(guest).parent/'oat/arm64'/(name+'.vdex'))
                data = fs.get('/system'+guest_vdex).open().read()
                inputs[name]['vdex'] = {'path': guest_vdex, 'sha256': hashlib.sha256(data).hexdigest(), 'bytes': len(data)}
    out.mkdir(parents=True)
    share = out/'compiler-output'
    share.mkdir()
    control_source = 'Tests/Fixtures/HallowAotFixture.java'
    if a.compiler_control_only:
        build = out/'control-build'
        build.mkdir()
        jdk = Path('/Library/Java/JavaVirtualMachines/jdk-17.jdk/Contents/Home')
        subprocess.run([str(jdk/'bin/javac'), '-J-Xmx128m', '-J-XX:ActiveProcessorCount=1',
                        '--release', '8', '-d', str(build), str(ROOT/control_source)], check=True)
        host = subprocess.run([str(jdk/'bin/java'), '-Xint', '-Xmx64m', '-cp', str(build),
                               'HallowAotFixture'], check=True, capture_output=True, text=True)
        (build/'host-result.txt').write_text(host.stdout+host.stderr)
        if host.stdout.strip() != 'HALLOW_ANDROID_AOT_FIXTURE_PASS checks=4':
            raise ValueError('Authored control failed on the host JVM')
        d8 = Path.home()/'Library/Android/sdk/build-tools/35.0.0/lib/d8.jar'
        subprocess.run([str(jdk/'bin/java'), '-Xmx128m', '-XX:ActiveProcessorCount=1',
                        '-cp', str(d8), 'com.android.tools.r8.D8', '--min-api', '26',
                        '--output', str(build), str(build/'HallowAotFixture.class')], check=True)
        jar = share/'fixture.jar'
        with zipfile.ZipFile(jar, 'w', compression=zipfile.ZIP_STORED) as archive:
            archive.write(build/'classes.dex', 'classes.dex')
        inputs['HallowAotFixture'] = {'path': '/hallow/fixture.jar', 'sha256': sha(jar), 'bytes': jar.stat().st_size}
    (share/'apex-info-list.xml').write_bytes(ET.tostring(apex_xml, encoding='utf-8', xml_declaration=True))
    (share/'apex-mounts.txt').write_text('\n'.join(apex_mounts)+'\n')
    library_paths = ['/apex/com.android.art/lib64', '/apex/com.android.runtime/lib64/bionic',
                     '/system/lib64', '/apex/com.android.i18n/lib64']
    library_paths += ['/apex/'+name+'/lib64' for name in sorted(apex_seals)
                      if '/apex/'+name+'/lib64' not in library_paths]
    apex_namespaces = {name: name.replace('.', '_') for name in sorted(apex_seals)}
    if len(set(apex_namespaces.values())) != len(apex_namespaces):
        raise ValueError('Ambiguous native-loader namespace')
    namespace_config = (
        '# Standalone compiler only. This file is never installed on a phone.\n'
        'dir.compiler = /apex/com.android.art/bin\ndir.compiler += /system/bin\n\n[compiler]\n'
        'additional.namespaces = system,' + ','.join(apex_namespaces.values())+'\n'
        'namespace.default.isolated = false\n'
        'namespace.default.search.paths = ' + ':'.join(library_paths)+'\n'
        # ART's normal OAT loader explicitly requests this exported namespace.
        # Link to the already-loaded original libraries; don't load a second
        # independent libc/libart instance into this build-time process.
        'namespace.system.isolated = false\n'
        'namespace.system.visible = true\n'
        'namespace.system.search.paths = /system/lib64\n'
        'namespace.system.links = default\n'
        'namespace.system.link.default.allow_all_shared_libs = true\n')
    # NativeLoader also looks up APEX namespaces by their manifest-derived
    # exported names when boot classes initialize their JNI libraries.
    for name, namespace in apex_namespaces.items():
        namespace_config += (f'namespace.{namespace}.isolated = false\n'
                             f'namespace.{namespace}.visible = true\n'
                             f'namespace.{namespace}.search.paths = /apex/{name}/lib64\n'
                             f'namespace.{namespace}.links = default\n'
                             f'namespace.{namespace}.link.default.allow_all_shared_libs = true\n')
    (share/'ld.config.txt').write_text(namespace_config)
    compile_lines = [
        '#!/system/bin/sh', 'set -eu',
        'mkdir -p /data/dalvik-cache/arm64 /data/compiler-output',
        'export BOOTCLASSPATH=' + bootclasspath,
    ]
    for name, item in inputs.items():
        prefix = (f'/system/bin/strace -f -tt -T -s 128 -o /hallow/{name}-syscalls.log '
                  '-e trace=file,memory,futex,getrandom,connect,write,writev,sendto,sendmsg ' if a.trace_compiler else '')
        if a.compiler_log_trace:
            prefix = (f'/system/bin/strace -f -tt -s 4096 -o /hallow/{name}-compiler-log-syscalls.log '
                      '-e trace=writev,exit_group ')
        vdex_option = '--input-vdex='+item['vdex']['path']+' ' if item.get('vdex') else ''
        compile_lines += [
            f'echo HALLOW_ANDROID_APP_AOT_BEGIN_{name}',
            prefix + '/apex/com.android.art/bin/dex2oat64 -j1 --compiler-filter=speed ' + vdex_option +
            f'--watchdog-timeout={a.compiler_watchdog_seconds * 1000} ' +
            '--instruction-set=arm64 --instruction-set-variant=generic '
            '--instruction-set-features=default --class-loader-context=PCL\\[\\] '
            '--runtime-arg -Xms16m --runtime-arg -Xmx192m '
            '--runtime-arg -Xbootclasspath:' + bootclasspath + ' '
            '--boot-image=/system/framework/boot.art:/system/framework/boot-framework.art '
            f'--dex-file={item["path"]} --dex-location={item["path"]} '
            f'--oat-file=/data/compiler-output/{name}.odex '
            f'> /hallow/{name}-compiler.log 2>&1 &',
            'compiler=$!',
            'while kill -0 "$compiler" 2>/dev/null; do',
            f'  cat /proc/"$compiler"/stat >> /hallow/{name}-progress.log 2>/dev/null || true',
            f'  ls -l /data/compiler-output >> /hallow/{name}-progress.log 2>/dev/null || true',
            '  sleep 15',
            'done',
            'wait "$compiler"',
            f'cp /data/compiler-output/{name}.* /hallow/',
            f'echo HALLOW_ANDROID_APP_AOT_DONE_{name}',
        ]
    if a.compiler_control_only:
        runtime_trace = ('/system/bin/strace -f -tt -s 1024 -o /hallow/control-runtime-syscalls.log '
                         '-e trace=file,process,signal,write,writev,connect,sendto,sendmsg '
                         if a.trace_compiler else '')
        compile_lines += [
            'mkdir -p /hallow/oat/arm64',
            'cp /hallow/HallowAotFixture.odex /hallow/oat/arm64/fixture.odex',
            'cp /hallow/HallowAotFixture.vdex /hallow/oat/arm64/fixture.vdex',
            runtime_trace + '/apex/com.android.art/bin/dalvikvm64 -Xusejit:false '
            '-Ximage:/system/framework/boot.art:/system/framework/boot-framework.art '
            '-Xbootclasspath:' + bootclasspath + ' -cp /hallow/fixture.jar HallowAotFixture require-oat-mapping '
            '> /hallow/control-execution.log 2>&1',
            'grep -qx "HALLOW_ANDROID_AOT_FIXTURE_PASS checks=4" /hallow/control-execution.log',
            'grep -qx "HALLOW_ANDROID_AOT_MAPPING_PRESENT" /hallow/control-execution.log',
            'echo HALLOW_ANDROID_APP_AOT_CONTROL_EXECUTION_PASS',
        ]
    (share/'compile.sh').write_text('\n'.join(compile_lines)+'\n')
    sources = ['Tests/Fixtures/AndroidAppAotInit.sh', 'Scripts/prepare_android_app_aot.py',
               'Scripts/android_kernel_modules.py']
    if a.compiler_control_only:
        sources.append(control_source)
    seals = {n: sha(ROOT/n) for n in sources}
    for name in sources:
        dest = out/'source-snapshot'/name
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT/name, dest)
    bundle = base/'ubuntu-kernel-5.15'
    # Only virtio block and local 9p; no Android services, GPU or networking.
    modules = load_modules(bundle, sharing=True)
    baseline = load_modules(bundle)
    # Ubuntu's PCI transport is built into this exact kernel; virtio_blk is
    # the loadable block dependency. load_modules already validates builtins.
    required = {'virtio_blk'}
    plan = {n: path for n, path in baseline.items() if Path(n).stem.replace('-', '_') in required}
    if {Path(n).stem.replace('-', '_') for n in plan} != required:
        raise ValueError('Complete matched virtio block driver closure required')
    plan.update(modules)
    entries = [(n, 0o40755, b'') for n in ['bin', 'dev', 'proc', 'sys', 'modules', 'android']]
    entries += [('init', 0o100755, (ROOT/sources[0]).read_bytes()),
                ('bin/busybox', 0o100755, busybox(base/'ios-android-v37/AndroidSystem.app/initramfs.cpio')),
                ('modules.list', 0o100644, ('\n'.join(plan)+'\n').encode())]
    entries += [('modules/'+n, 0o100644, path.read_bytes()) for n, path in plan.items()]
    initrd = out/'initramfs.cpio'
    raw = b''.join(archive_entry(n, mode, data, ino=i+1) for i, (n, mode, data) in enumerate(entries))
    initrd.write_bytes(raw+archive_entry('TRAILER!!!', 0, ino=len(entries)+1))
    args = [str(base/'host-android-comparison/runner'),
            '/tmp/hallow-utm-host/UTM.app/Contents/Frameworks/qemu-aarch64-softmmu.framework/qemu-aarch64-softmmu',
            str(out/'console.log'), 'qemu-system-aarch64', '-nodefaults', '-no-user-config',
            '-machine', 'virt,gic-version=2', '-cpu', 'cortex-a53', '-smp', '1', '-m', '640',
            '-accel', f'tcg,thread=single,tb-size={a.translation_cache_mib}', '-display', 'none', '-monitor', 'none',
            '-kernel', str(kernel), '-initrd', str(initrd), '-serial', 'file:'+str(out/'serial.log'),
            '-append', 'console=ttyAMA0 rdinit=/init panic=-1 nokaslr enforcing=0 lsm=landlock,yama,bpf loglevel=4',
            '-no-reboot', '-drive', 'if=none,id=source,format=raw,readonly=on,file='+str(system),
            '-device', 'virtio-blk-pci,drive=source',
            '-fsdev', 'local,id=aot,path='+str(share)+',security_model=mapped-file',
            '-device', 'virtio-9p-pci,fsdev=aot,mount_tag=hallowAot']
    qmp = out/'qmp.sock'
    if a.collect_cache_stats:
        if len(str(qmp).encode()) >= 104:
            raise ValueError('Use a shorter output path for the local QMP socket')
        args += ['-qmp', 'unix:'+str(qmp)+',server=on,wait=off']
    (out/'arguments.json').write_text(json.dumps(args, indent=2)+'\n')
    start = time.monotonic()
    deadline_reached = storage_abort = False
    minimum_free = initial_free
    last_storage_sample = -30.0
    last_cache_sample = -15.0
    successful_cache_samples = 0
    with (out/'runner-out.log').open('w') as stdout, (out/'runner-err.log').open('w') as stderr:
        proc = subprocess.Popen(args, stdout=stdout, stderr=stderr)
        try:
            while proc.poll() is None:
                deadline_reached = time.monotonic()-start >= a.timeout_seconds
                free_bytes = shutil.disk_usage(ROOT).free
                minimum_free = min(minimum_free, free_bytes)
                storage_abort = free_bytes < 256*1024*1024
                elapsed = time.monotonic()-start
                if elapsed-last_storage_sample >= 30 or storage_abort:
                    with (out/'storage-timeline.jsonl').open('a') as sample:
                        sample.write(json.dumps({'elapsedSeconds': elapsed, 'freeBytes': free_bytes})+'\n')
                    last_storage_sample = elapsed
                if a.collect_cache_stats and qmp.exists() and elapsed-last_cache_sample >= 15:
                    observed = {'elapsedSeconds': elapsed}
                    try:
                        observed.update(cache_stats(qmp))
                        successful_cache_samples += 1
                    except (OSError, ValueError) as error:
                        observed['observationError'] = str(error)
                    with (out/'translation-cache-timeline.jsonl').open('a') as sample:
                        sample.write(json.dumps(observed)+'\n')
                    last_cache_sample = elapsed
                if deadline_reached or storage_abort:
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
    serial = (out/'serial.log').read_text(errors='replace') if (out/'serial.log').exists() else ''
    artifacts = {}
    for name in inputs:
        path = share/(name+'.odex')
        if path.exists():
            blob = path.read_bytes()
            vdex = share/(name+'.vdex')
            artifacts[name] = {'sha256': sha(path), 'bytes': len(blob),
                               'vdexSHA256': sha(vdex) if vdex.exists() else None,
                               'vdexBytes': vdex.stat().st_size if vdex.exists() else 0,
                               'compilerFilter': oat_value(blob, 'compiler-filter'),
                               'bootClasspath': oat_value(blob, 'bootclasspath'),
                               'classLoaderContext': oat_value(blob, 'classpath')}
    unchanged = (sha(system) == SYSTEM_SHA and sha(kernel) == KERNEL_SHA and
                 all(sha(ROOT/n) == v for n, v in seals.items()))
    control_passed = a.compiler_control_only and 'HALLOW_ANDROID_APP_AOT_CONTROL_EXECUTION_PASS' in serial
    passed = (not deadline_reached and not storage_abort and proc.returncode == 0 and 'HALLOW_ANDROID_APP_AOT_FINISHED' in serial and
              len(artifacts) == len(inputs) and unchanged and
              (not a.compiler_control_only or control_passed) and
              all(v['compilerFilter'] == 'speed' and v['bootClasspath'] == bootclasspath and
                  v['classLoaderContext'] == context and v['vdexBytes'] > 0
                  for v in artifacts.values()))
    report = {'scope': 'Build-time Android ARM compiler only; not phone/gameplay performance',
              'passed': passed, 'installed': False, 'elapsedSeconds': time.monotonic()-start,
              'returnCode': proc.returncode, 'deadlineReached': deadline_reached, 'storageAbort': storage_abort,
              'initialFreeStorageBytes': initial_free, 'minimumFreeStorageBytes': minimum_free,
              'compilerSyscallTracing': a.trace_compiler,
              'compilerLogTracing': a.compiler_log_trace,
              'compilerWatchdogSeconds': a.compiler_watchdog_seconds,
              'macTranslationCacheMiB': a.translation_cache_mib,
              'cacheStatsSamples': successful_cache_samples,
              'reuseOriginalVerifiedDex': a.reuse_verified_dex,
              'compilerControlOnly': a.compiler_control_only, 'compilerControlExecutionPassed': control_passed,
              'sourceUnchanged': unchanged, 'sourceSHA256': seals, 'systemSHA256': SYSTEM_SHA,
              'kernelSHA256': KERNEL_SHA, 'apexManifestSHA256': apex_seals, 'apps': inputs, 'artifacts': artifacts,
              'lines': [line for line in serial.splitlines() if 'HALLOW_' in line],
              'nativeCodeGenerationOnMac': True, 'phoneNativeJITSetup': False,
              'androidBootQualified': False, 'gtaGameplayQualified': False, 'fpsQualified': False}
    (out/'result.json').write_text(json.dumps(report, indent=2)+'\n')
    print(json.dumps({k: v for k, v in report.items() if k not in ['sourceSHA256', 'apexManifestSHA256', 'apps', 'artifacts']}))
    if not passed:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
