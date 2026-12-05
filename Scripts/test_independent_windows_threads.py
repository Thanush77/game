#!/usr/bin/env python3
"""Run real Win64 worker/event/TLS workloads; no device or GTA actions."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

ROOT=Path(__file__).resolve().parents[1]

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,default=ROOT/'Reports/local/independent-threads-20261004')
    args=parser.parse_args();out=args.output.resolve();out.mkdir(parents=True,exist_ok=True)
    engine=ROOT/'ThirdParty/build/unicorn-tci-current-mac'
    if '#define CONFIG_TCG_INTERPRETER 1' not in (engine/'config-host.h').read_text():
        raise RuntimeError('TCI configuration required')
    compiler=ROOT/'ThirdParty/downloads/llvm-mingw-20260421-ucrt-macos-universal/bin/x86_64-w64-mingw32-clang'
    with (out/'thread-build.log').open('w') as log:
        def run(command): subprocess.run([str(x) for x in command],cwd=ROOT,stdout=log,stderr=subprocess.STDOUT,check=True)
        # Rebuild the changed native kernel, with real sanitizer checks.
        for name in ('PCIndependentWindows','IndependentWindowsAPI'):
            run(['xcrun','clang','-target','x86_64-apple-macos14.8','-std=c11','-Wall','-Wextra','-Werror',
                '-O1','-g','-fsanitize=address,undefined','-fno-omit-frame-pointer',
                '-I'+str(ROOT/'RuntimeDeviceProbe'),'-I'+str(engine),
                '-I'+str(ROOT/'ThirdParty/downloads/unicorn-tci-current/unicorn-engine-sys-tci/include'),
                '-c',ROOT/'RuntimeDeviceProbe'/(name+'.c'),'-o',out/(name+'.o')])
        for name,define in [('threads',None),('invalid-entry','INVALID_THREAD_ENTRY'),
                            ('deadlock','DEADLOCK_WAIT'),('thread-limit','THREAD_LIMIT_CASE'),('main-exits','MAIN_EXITS_FIRST')]:
            run([compiler,'-O2','-fno-stack-protector','-nostdlib','-Wl,--entry,windows_threads_entry',
                '-Wl,--subsystem,windows','-Wl,--no-insert-timestamp',*(['-D'+define] if define else []),
                ROOT/'Tests/Fixtures/IndependentWindowsThreads.c','-lkernel32','-o',out/(name+'.exe')])
        for name,define in [('static-tls',None),('static-tls-exit','EXPLICIT_THREAD_EXIT'),
                            ('static-tls-loader','CREATE_INSIDE_CALLBACK'),('static-tls-fault','CALLBACK_FAULT'),
                            ('static-tls-deadlock','CALLBACK_DEADLOCK'),('static-tls-retired','READ_RETIRED_TLS')]:
            run([compiler,'-O2','-fno-stack-protector','-nostdlib','-Wl,--entry,windows_tls_entry',
                '-Wl,--subsystem,windows','-Wl,--no-insert-timestamp',*(['-D'+define] if define else []),
                ROOT/'Tests/Fixtures/IndependentWindowsStaticTLS.c','-lkernel32','-o',out/(name+'.exe')])
        run(['swift','test','--jobs','2','--filter','PEWindowsLauncherTests'])
        run(['xcrun','clang','-target','x86_64-apple-macos14.8','-std=c11','-Wall','-Wextra','-Werror',
            '-O1','-g','-fsanitize=address,undefined','-IRuntimeDeviceProbe',ROOT/'Tests/IndependentWindowsIATTests.c',
            out/'PCIndependentWindows.o',out/'IndependentWindowsAPI.o',engine/'libunicorn.a','-o',out/'iat-tests'])
        run([out/'iat-tests'])
        run([compiler,'-O2','-fno-stack-protector','-nostdlib','-Wl,--entry,windows_game_entry',
            '-Wl,--subsystem,windows','-Wl,--no-insert-timestamp',
            ROOT/'Tests/Fixtures/IndependentWindowsThreadedGame.c','-lkernel32','-luser32','-lgdi32',
            '-o',out/'threaded-game.exe'])
        core=ROOT/'.build/x86_64-apple-macosx/debug'
        run(['xcrun','swiftc','-target','x86_64-apple-macos14.8','-O','-sanitize=address',
            '-import-objc-header',ROOT/'RuntimeDeviceProbe/PCIndependentWindows.h','-I',core/'Modules',
            ROOT/'IndependentWindowsApp/IndependentWindowsSession.swift',ROOT/'Tests/IndependentWindowsThreadsHostMain.swift',
            out/'PCIndependentWindows.o',out/'IndependentWindowsAPI.o',
            *sorted((core/'RuntimeCore.build').glob('*.o')),engine/'libunicorn.a','-framework','CoreGraphics',
            '-o',out/'independent-threads-host'])
    completed=subprocess.run([str(out/'independent-threads-host'),str(out)],capture_output=True,text=True,timeout=60)
    (out/'thread-execution.log').write_text(completed.stdout+completed.stderr)
    print(completed.stdout.strip())
    if completed.returncode: raise SystemExit('Thread qualification failed; inspect '+str(out/'thread-report.json'))
    report=json.loads((out/'thread-report.json').read_text())
    # The whole renderer/window-callback regression also runs while a guest
    # worker sleeps, changes TLS/LastError and returns its real exit code.
    with (out/'thread-build.log').open('a') as log:
        def run(command): subprocess.run([str(x) for x in command],cwd=ROOT,stdout=log,stderr=subprocess.STDOUT,check=True)
        run(['xcrun','swiftc','-target','x86_64-apple-macos14.8','-O','-sanitize=address',
            '-import-objc-header',ROOT/'RuntimeDeviceProbe/PCIndependentWindows.h','-I',core/'Modules',
            ROOT/'IndependentWindowsApp/IndependentWindowsSession.swift',ROOT/'Tests/IndependentWindowsHostMain.swift',
            out/'PCIndependentWindows.o',out/'IndependentWindowsAPI.o',
            *sorted((core/'RuntimeCore.build').glob('*.o')),engine/'libunicorn.a','-framework','CoreGraphics',
            '-o',out/'threaded-game-host'])
    completed=subprocess.run([str(out/'threaded-game-host'),str(out/'threaded-game.exe'),str(out/'threaded-game-report.json')],
                             capture_output=True,text=True,timeout=60)
    (out/'threaded-game-execution.log').write_text(completed.stdout+completed.stderr)
    print(completed.stdout.strip())
    if completed.returncode: raise SystemExit('Threaded game regression failed')
    game_report=json.loads((out/'threaded-game-report.json').read_text())
    game_report['testedExecutableSHA256']=hashlib.sha256((out/'threaded-game.exe').read_bytes()).hexdigest()
    sources=['RuntimeDeviceProbe/PCIndependentWindows.c','RuntimeDeviceProbe/IndependentWindowsAPI.c',
             'RuntimeDeviceProbe/PCIndependentWindows.h','RuntimeDeviceProbe/IndependentWindowsAPI.h',
             'PCGameRuntime/Core/IndependentWindows/PEWindowsLauncher.swift','IndependentWindowsApp/IndependentWindowsSession.swift']
    game_report['sourceSHA256']={s:hashlib.sha256((ROOT/s).read_bytes()).hexdigest() for s in sources}
    (out/'threaded-game-report.json').write_text(json.dumps(game_report,indent=2)+'\n')
    print(json.dumps(dict(cases=len(report['cases']),passed=report['passed'],gtaVTested=False)))

if __name__=='__main__': main()
