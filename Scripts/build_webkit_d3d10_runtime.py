#!/usr/bin/env python3
"""Build the omitted, original Wine/DXMT Direct3D 10.1 entry libraries.

Reuses only checked DXMT utility objects and the exact D3D11/DXGI binaries
already in HALLOW. Does not alter upstream sources, game files or the app.
"""
import argparse, datetime, hashlib, json, os, re, subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DX = ROOT / 'ThirdParty/downloads/madeira/research/dxmt'
WINE = ROOT / 'ThirdParty/build/wine-interpreter-x64'
WS = ROOT / 'ThirdParty/build/wine-interpreter-x64-src'
TC = ROOT / 'ThirdParty/downloads/llvm-mingw-20260421-ucrt-macos-universal/bin'
DB = ROOT / 'ThirdParty/build/dxmt-interpreter-x64'
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output', type=Path, required=True)
    a = p.parse_args(); out = a.output.resolve(); out.mkdir(parents=True, exist_ok=False)
    previous = json.loads((ROOT / 'Reports/local/dxmt-interpreter-x64-20261005/build.json').read_text())
    config = json.loads((ROOT / 'Reports/local/hallow-webkit-integration-20261016/assets-v23/WindowsGame/pins.json').read_text())
    env = dict(os.environ, PATH=str(TC) + os.pathsep + os.environ['PATH'])
    def run(cmd, log):
        with (out / log).open('w') as f:
            subprocess.run(list(map(str, cmd)), cwd=ROOT, env=env, stdout=f, stderr=subprocess.STDOUT, check=True, timeout=600)
    def capture(cmd):
        return subprocess.check_output(list(map(str, cmd)), env=env, text=True).strip()
    assert capture(['git', '-C', DX, 'rev-parse', 'HEAD']) == 'ca8a2516d819e7e1f366981825ad1f0d26f80fdd'
    assert capture(['git', '-C', WS, 'rev-parse', 'HEAD']) == '723d1bf5132768276cea9bc35ab59c83557bb5fb'
    checked = {}
    for name in ('d3d11', 'dxgi'):
        dll = DB / (name + '.dll')
        assert sha(dll) == config['pins'][name + '.dll'], 'Installed DXMT binary differs: ' + name
        checked[str(dll.relative_to(ROOT))] = sha(dll)
        audit = capture([TC / 'llvm-readobj', '--coff-exports', dll])
        names = re.findall(r'^  Name: (.+)$', audit, re.M)
        assert names and all(re.fullmatch(r'[A-Za-z_?@$][A-Za-z0-9_?@$]*', n) for n in names)
        definition = out / (name + '.def')
        definition.write_text('LIBRARY ' + name + '.dll\nEXPORTS\n' + '\n'.join(names) + '\n')
        run([TC / 'llvm-dlltool', '-m', 'i386:x86-64', '-d', definition, '-l', out / ('lib' + name + '.a')], name + '-import.log')
    # Check the contents of the reused archive, not just neighboring objects.
    utility = [v for v in previous['objects'] if '/src/util/' in v['source']]
    members = capture([TC / 'llvm-ar', 't', DB / 'libutil.a']).splitlines()
    assert members == [Path(v['object']).name for v in utility]
    for v, member in zip(utility, members):
        for n, expected in v['dependencies'].items():
            assert sha(ROOT / n) == expected, 'Utility source changed: ' + n
        data = subprocess.check_output([str(TC / 'llvm-ar'), 'p', str(DB / 'libutil.a'), member])
        assert hashlib.sha256(data).hexdigest() == v['sha256'], 'Utility archive member changed'
    checked[str((DB / 'libutil.a').relative_to(ROOT))] = sha(DB / 'libutil.a')
    source = DX / 'src/d3d10/d3d10core.cpp'
    flags = ['-O2', '-std=c++20', '-DNDEBUG', '-DNOMINMAX', '-D_WIN32_WINNT=0xa00', '-DDXMT_IOS=1', '-DDXMT_PAGE_SIZE=4096', '-fblocks',
             '-Wno-unused-parameter', '-Wno-unknown-pragmas', '-Wno-extern-c-compat']
    flags += ['-I' + str(DX / n) for n in ('include', 'libs', 'src/winemetal', 'src/airconv', 'src/util', 'src/dxgi', 'src/dxmt')]
    flags += ['-I' + str(DB)]
    compiler = TC / 'x86_64-w64-mingw32-clang++'
    run([compiler, *flags, '-MMD', '-MF', out / 'd3d10core.d', '-c', source, '-o', out / 'd3d10core.o'], 'core-compile.log')
    dependencies = [Path(n).resolve() for n in (out / 'd3d10core.d').read_text().replace('\\\n', ' ').split(':', 1)[1].split()]
    checked.update({str(n.relative_to(ROOT)): sha(n) for n in dependencies})
    run([TC / 'x86_64-w64-mingw32-windres', '-I' + str(DB), '-i', DX / 'src/d3d10/version.rc', '-o', out / 'version.o'], 'core-resource.log')
    run([compiler, '-shared', '-static', '-Wl,--no-insert-timestamp', '-Wl,--file-alignment=4096',
         '-Wl,--out-implib,' + str(out / 'libd3d10core.a'), out / 'd3d10core.o', out / 'version.o', DX / 'src/d3d10/d3d10core.def',
         out / 'libd3d11.a', out / 'libdxgi.a', DB / 'libutil.a', '-luser32', '-lgdi32', '-ladvapi32', '-lntdll', '-ldxguid',
         '-o', out / 'd3d10core.dll'], 'core-link.log')
    # Build only Wine's existing entry library; its core import is supplied
    # by the matching DXMT core above rather than Wine's DXGI-private core.
    run(['make', '-C', WINE, '-j2', 'dlls/d3d10_1/x86_64-windows/d3d10_1.dll'], 'wine-build.log')
    src = WINE / 'dlls/d3d10_1/x86_64-windows/d3d10_1.dll'
    (out / 'd3d10_1.dll').write_bytes(src.read_bytes())
    for n in ('dlls/d3d10_1/d3d10_1_main.c', 'dlls/d3d10_1/d3d10_1.spec'):
        checked[str((WS / n).relative_to(ROOT))] = sha(WS / n)
    binaries = {}
    for name in ('d3d10_1', 'd3d10core'):
        dll = out / (name + '.dll'); audit = capture([TC / 'llvm-readobj', '--file-headers', '--coff-imports', '--coff-exports', dll])
        assert 'IMAGE_FILE_MACHINE_AMD64' in audit
        (out / (name + '-pe-audit.txt')).write_text(audit + '\n')
        binaries[name + '.dll'] = {'path': str(dll.relative_to(ROOT)), 'sha256': sha(dll), 'bytes': dll.stat().st_size}
    result = {'status': 'ORIGINAL_D3D10_COMPONENTS_BUILT_NOT_EXECUTED', 'checkedAtUTC': datetime.datetime.now(datetime.timezone.utc).isoformat(),
              'sources': checked, 'binaries': binaries, 'gameFilesModified': False, 'gameplayQualified': False,
              'compilerSHA256': sha(compiler), 'scriptSHA256': sha(Path(__file__))}
    (out / 'build.json').write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps({'status': result['status'], 'binaries': binaries}))

if __name__ == '__main__':
    main()
