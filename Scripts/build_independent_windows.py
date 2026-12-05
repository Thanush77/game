#!/usr/bin/env python3
"""Build and run the independent Windows mini-game on the Mac. Not GTA."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=ROOT/'Reports/local/independent-windows-20261004')
    args = parser.parse_args()
    out = args.output.resolve(); out.mkdir(parents=True, exist_ok=True)
    engine = ROOT/'ThirdParty/build/unicorn-tci-current-mac'
    if '#define CONFIG_TCG_INTERPRETER 1' not in (engine/'config-host.h').read_text():
        raise RuntimeError('Reviewed TCI interpreter required; native guest JIT is not allowed.')
    fixture = out/'independent-windows-game.exe'
    compiler = ROOT/'ThirdParty/downloads/llvm-mingw-20260421-ucrt-macos-universal/bin/x86_64-w64-mingw32-clang'
    with (out/'build.log').open('w') as log:
        def run(command, **kwargs):
            subprocess.run([str(x) for x in command], stdout=log, stderr=subprocess.STDOUT,
                           check=True, cwd=ROOT, **kwargs)
        run([compiler, '-O2', '-fno-stack-protector', '-nostdlib',
             '-Wl,--entry,windows_game_entry', '-Wl,--subsystem,windows', '-Wl,--no-insert-timestamp',
             ROOT/'Tests/Fixtures/IndependentWindowsGame.c', '-lkernel32', '-luser32', '-lgdi32', '-o', fixture])
        objects = []
        for name in ('PCIndependentWindows', 'IndependentWindowsAPI'):
            obj = out/(name+'.o')
            run(['xcrun', 'clang', '-target', 'x86_64-apple-macos14.8', '-std=c11',
                 '-Wall', '-Wextra', '-Werror', '-O1', '-g', '-fsanitize=address,undefined',
                 '-fno-omit-frame-pointer', '-I'+str(ROOT/'RuntimeDeviceProbe'), '-I'+str(engine),
                 '-I'+str(ROOT/'ThirdParty/downloads/unicorn-tci-current/unicorn-engine-sys-tci/include'),
                 '-c', ROOT/'RuntimeDeviceProbe'/(name+'.c'), '-o', obj])
            objects.append(obj)
        run(['swift', 'test', '--jobs', '2', '--filter', 'PEWindowsLauncherTests'])
        core = ROOT/'.build/x86_64-apple-macosx/debug'
        binary = out/'independent-windows-host'
        run(['xcrun', 'swiftc', '-target', 'x86_64-apple-macos14.8', '-O', '-sanitize=address',
             '-import-objc-header', ROOT/'RuntimeDeviceProbe/PCIndependentWindows.h',
             '-I', core/'Modules', ROOT/'IndependentWindowsApp/IndependentWindowsSession.swift',
             ROOT/'Tests/IndependentWindowsHostMain.swift', *objects,
             *sorted((core/'RuntimeCore.build').glob('*.o')), engine/'libunicorn.a',
             '-framework', 'CoreGraphics', '-o', binary])
    result = subprocess.run([str(binary), str(fixture), str(out/'host-report.json')],
                            capture_output=True, text=True, timeout=60)
    (out/'execution.log').write_text(result.stdout+result.stderr)
    if result.returncode:
        raise SystemExit('Independent backend failed; inspect '+str(out/'execution.log'))
    report = json.loads((out/'host-report.json').read_text())
    def digest(file): return hashlib.sha256(file.read_bytes()).hexdigest()
    report['testedExecutableSHA256']=digest(fixture)
    sources=['RuntimeDeviceProbe/PCIndependentWindows.c','RuntimeDeviceProbe/IndependentWindowsAPI.c',
             'RuntimeDeviceProbe/PCIndependentWindows.h','RuntimeDeviceProbe/IndependentWindowsAPI.h',
             'PCGameRuntime/Core/IndependentWindows/PEWindowsLauncher.swift','IndependentWindowsApp/IndependentWindowsSession.swift']
    report['sourceSHA256']={s:digest(ROOT/s) for s in sources}
    (out/'host-report.json').write_text(json.dumps(report,indent=2)+'\n')
    (out/'build.json').write_text(json.dumps({
        'status': 'HOST_GAME_PASS_ONLY', 'fixtureSHA256': digest(fixture),
        'TCIArchiveSHA256': digest(engine/'libunicorn.a'), 'hostSHA256': digest(binary),
        'physicalIPhoneTested': False, 'gtaVTested': False,
        'wineUsed': False, 'fexUsed': False,
        'firstAcceptedFrameMilliseconds': [case['prepareToFirstAcceptedFrameMilliseconds'] for case in report['cases']]
    }, indent=2)+'\n')
    print(result.stdout.strip())

if __name__ == '__main__': main()
