"""The whole app for the iPhone simulator on a cloud Mac: the sources as assemble_sources.py joins them, without Import.swift, with Clock.swift; the C side beside pg_sim.cpp as empty
functions (TDLib, the installer reader and the engine host are not called by SALTLINE's drive).   build.py APP LOG"""
import re, subprocess, sys, shutil
from pathlib import Path
here = Path(__file__).resolve().parent; cells = here.parent.parent; root = cells.parent.parent; src = cells / 'Sources'; app = Path(sys.argv[1]); log = open(sys.argv[2], 'w'); (app / 'Contents/MacOS' if 'mac' in sys.argv[3:] else app).mkdir(parents=True, exist_ok=True); W = Path('/tmp/simbuild'); W.mkdir(exist_ok=True)
names = [n for n in re.findall(r"'(\w+)'", re.search(r"order = \[(.*?)\]", (cells / 'assemble_sources.py').read_text(), re.S).group(1)) if n != 'Import']
text = ''.join((src / (n + '.swift')).read_text() for n in names); a = 'let now = CACurrentMediaTime(); let raw: Double = min(now - lastTime, 0.05)'; assert text.count(a) == 1; text = text.replace(a, 'let now = SimClock.tick(); let raw: Double = min(now - lastTime, 0.05)')
MAC = 'mac' in sys.argv[3:]; text = text.replace("import MetalFX\n", "import Metal\n"); 
if MAC:
    a = 'v.contentScaleFactor = UIScreen.main.nativeScale; v.isMultipleTouchEnabled = true; v.delegate = self'; assert text.count(a) == 1; text = text.replace(a, a + '; v.autoResizeDrawable = false; v.drawableSize = CGSize(width: 2868, height: 1320)').replace('#if targetEnvironment(simulator)', '#if true')
    text = text.replace('v.contentScaleFactor = UIScreen.main.nativeScale', 'v.contentScaleFactor = 1').replace('view.contentScaleFactor = UIScreen.main.nativeScale * playScale }', '_ = 0 }')
(W / 'All.swift').write_text(text + '\n' + (here / 'Clock.swift').read_text() + ('\nfunc os_proc_available_memory() -> Int { return 3_000_000_000 }\n' if MAC else '')); sdk = ['xcrun', '-sdk', 'macosx' if MAC else 'iphonesimulator']; T = 'arm64-apple-ios18.0-macabi' if MAC else 'arm64-apple-ios18.0-simulator'; more = []
if MAC:          # (as a Mac program: the simulator's Metal cannot read the picture that is being drawn, which all of Playback.source lives on)
    S = subprocess.run(['xcrun', '--sdk', 'macosx', '--show-sdk-path'], capture_output=True, text=True).stdout.strip() + '/System/iOSSupport'; more = ['-Fsystem', S + '/System/Library/Frameworks', '-I', S + '/usr/lib/swift', '-L', S + '/usr/lib/swift', '-L', S + '/usr/lib']
sim = root / 'Experiments/ProvingGround/sim'
inc = ['-I' + str(d) for d in (root / 'jsnow/Phase0', root / 'Experiments/JSNOWNeuralWorld', sim, cells / 'check/tdlib')]
def run(cmd): r = subprocess.run([str(c) for c in cmd], capture_output=True, text=True); log.write('\n'.join(l for l in (r.stdout + r.stderr).split('\n') if 'error' in l or 'ndefined' in l or 'referenced' in l)[:20000] + '\n'); return r
(W / 'pg.cpp').write_bytes((sim / 'pg_sim.cpp').read_bytes() + b'\n' + (sim / 'ow_sim.cpp').read_bytes()); r = run(sdk + ['clang++', '-O2', '-std=c++17', '-target', T, *inc, '-c', W / 'pg.cpp', '-o', W / 'pg.o']); assert r.returncode == 0, r.stderr[-3000:]
r = run(sdk + ['swiftc', '-c', '-O', '-whole-module-optimization', '-swift-version', '5', '-target', T, '-parse-as-library', '-module-name', 'JSNOWCells', *more, '-import-objc-header', cells / 'check/Bridge.h', '-I', cells / 'check/tdlib', *sum([['-Xcc', i] for i in inc], []), W / 'All.swift', '-o', W / 'all.o'])
if r.returncode: print(r.stderr[-6000:]); sys.exit(1)
def link(also): return run(sdk + ['swiftc', '-target', T, *more, W / 'all.o', W / 'pg.o', *also, '-lc++', '-o', app / ('Contents/MacOS/JSNOWCells' if MAC else 'JSNOWCells')])
r = link([]); lost = sorted(set(re.findall(r'"_(\w+)", referenced from', r.stderr + r.stdout)))
if r.returncode and lost: print('empty functions:', ' '.join(lost)); (W / 'none.c').write_text('\n'.join('long %s(void) { return 0; }' % n for n in lost)); run(sdk + ['clang', '-target', T, '-c', W / 'none.c', '-o', W / 'none.o']); r = link([W / 'none.o'])
print(r.stderr[-3000:]); log.close(); sys.exit(r.returncode)
