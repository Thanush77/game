#!/usr/bin/env python3
"""Exercise real original Wine process/thread snapshots using the no-JIT CPU."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[1]

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=True)
    fixture = out / 'root'
    original = ROOT / 'PCGameRuntime/Fixtures/jit-free-wine-fresh'
    pins = json.loads((original / 'expected.json').read_text())['sha256']
    def sha(path): return hashlib.sha256(path.read_bytes()).hexdigest()
    for name, digest in pins.items():
        if sha(original / name) != digest: raise RuntimeError('Changed original fixture: ' + name)
    shutil.copytree(original, fixture, dirs_exist_ok=True)
    compiler = ROOT / 'ThirdParty/downloads/llvm-mingw-20260421-ucrt-macos-universal/bin/x86_64-w64-mingw32-clang'
    env = dict(os.environ, ASAN_OPTIONS='halt_on_error=1', UBSAN_OPTIONS='halt_on_error=1')
    def run(command, label, timeout=60):
        result = subprocess.run(list(map(str, command)), capture_output=True, text=True, env=env, timeout=timeout)
        (out / label).write_text(result.stdout + result.stderr)
        if result.returncode: raise RuntimeError(label + ': ' + str(result.returncode) + '\n' + result.stderr[-3000:])
        return result
    run([compiler, '-O2', '-nostdlib', '-I'+str(ROOT/'ThirdParty/build/wine-interpreter-x64-src/include'),
         '-Wl,--subsystem,windows', '-Wl,--entry,FreshProcessMain', '-Wl,--image-base,0x140000000',
         '-Wl,--no-insert-timestamp', ROOT/'Tests/Fixtures/JitFreeWineSnapshotProcess.c',
         ROOT/'ThirdParty/build/wine-interpreter-x64/dlls/ntdll/x86_64-windows/libntdll.a', '-lkernel32',
         '-o', fixture/'snapshot-main.exe'], 'windows-build.log')
    core = ROOT/'ThirdParty/downloads/blink-interpreter'
    revision = subprocess.check_output(['git','-C',str(core),'rev-parse','HEAD'],text=True).strip()
    if revision!='f006a4fc6f9b8de9272504fdff0dbbe5ce5dc580' or '\n#define DISABLE_JIT\n' not in (core/'config.h').read_text():
        raise RuntimeError('Expected pinned compile-time no-JIT CPU')
    common = ['xcrun', 'clang', '-target', 'x86_64-apple-macos14.8', '-std=c11', '-O1', '-g',
              '-Wall', '-Wextra', '-Werror', '-fsanitize=address,undefined', '-fno-omit-frame-pointer',
              '-I'+str(ROOT/'RuntimeDeviceProbe'), '-I'+str(ROOT/'Tests'),
              '-I'+str(ROOT/'ThirdParty/downloads/unicorn-tci-current/unicorn-engine-sys-tci/include'),
              '-iquote', str(core)]
    sources = [ROOT/'RuntimeDeviceProbe'/name for name in ('JitFreeModuleBridge.c', 'JitFreeMetalBridge.c',
               'JitFreeGuestMemory.c', 'JitFreeProcessEnvironment.c', 'JitFreeFileSystem.c', 'JitFreePEImage.c',
               'JitFreeWineBridge.c', 'JitFreeWineClockProvider.c')]
    sources += [ROOT/'Tests/JitFreeNativeClock.c', ROOT/'Tests/JitFreeWineFreshProcessProbe.c', ROOT/'Tests/BlinkUnicornAdapter.c']
    binary = out/'snapshot-test'
    boundary = out/'snapshot-boundary-test'
    boundary_sources = [path for path in sources if path.name not in ('JitFreeModuleBridge.c','JitFreeWineFreshProcessProbe.c')]
    run(common + [ROOT/'Tests/JitFreeProcessSnapshotTests.c', *boundary_sources,
                  core/'o/opt/blink/blink.a', '-pthread', '-lm', '-o', boundary], 'boundary-build.log')
    boundary_result = json.loads(run([boundary], 'boundary-execution.log').stdout)
    run(common + ['-DPC_JF_NT_TRACE=1', *sources, core/'o/opt/blink/blink.a', '-pthread', '-lm', '-o', binary], 'host-build.log')
    run([binary, fixture, ROOT/'ThirdParty/downloads/madeira/app/Madeira/nls', out/'snapshot-result.json',
         'snapshot-main.exe'], 'execution.log')
    report = json.loads((out/'snapshot-result.json').read_text())
    regressions=[]
    for executable in ('fresh-main.exe','fresh-exit.exe','fresh-nt-exit.exe'):
        run([binary, original, ROOT/'ThirdParty/downloads/madeira/app/Madeira/nls', out/(executable+'.json'),
             executable], executable+'.execution.log')
        regressions.append(json.loads((out/(executable+'.json')).read_text()))
    report['passed']=report['passed'] and all(record['passed'] for record in regressions)
    tracked = sources + [ROOT/'Tests/Fixtures/JitFreeWineSnapshotProcess.c',
                         ROOT/'Tests/JitFreeProcessSnapshotTests.c', Path(__file__).resolve()]
    tracked += list((ROOT/'RuntimeDeviceProbe').glob('JitFree*Kernel.inc'))
    tracked += list((ROOT/'RuntimeDeviceProbe').glob('JitFree*.h'))
    report.update(scope='HOST: real Windows Toolhelp APIs through unchanged Wine and no-JIT Blink',
                  addressSanitizer=True, undefinedBehaviorSanitizer=True, jitEnabled=False,
                  physicalIPhoneTested=False, standaloneGta60SecondsQualified=False,
                  sourceSha256={str(path.relative_to(ROOT)):sha(path) for path in tracked},
                  originalFixtureSha256=pins, boundaryChecks=boundary_result['checks'],
                  originalWindowsProcessRegressions=regressions, blinkRevision=revision,
                  archiveSha256=sha(core/'o/opt/blink/blink.a'), engineLibraryInstrumented=False,
                  testExecutableSha256=sha(fixture/'snapshot-main.exe'))
    (out/'qualification.json').write_text(json.dumps(report, indent=2)+'\n')
    print(json.dumps({key:report[key] for key in ('passed','checks','returnValue','sectionMaps','sectionUnmaps')}, indent=2))
    if not report['passed']: raise SystemExit(1)

if __name__ == '__main__': main()
