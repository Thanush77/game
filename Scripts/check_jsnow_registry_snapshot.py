#!/usr/bin/env python3
"""Check a bounded, opt-in registry snapshot, separately from game execution."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
FILES = ('Scripts/check_jsnow_registry_snapshot.py',
         'jsnow/Windows/PreparedRegistry.h', 'jsnow/Windows/PreparedRegistry.c',
         'jsnow/Windows/PreparedRegistry.inc',
         'Tests/PreparedRegistryChecks.c')


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    out = args.output.resolve()
    out.relative_to(ROOT/'Reports/local')
    assert not out.exists(), 'Use a fresh output directory'
    lane = ROOT/'Reports/local/wine-pipeline.log'
    assert lane.read_text().splitlines()[-1].endswith('lane released')
    busy = {'owned-startup', 'clang', 'clang++', 'ld', 'make', 'cmake',
            'xcodebuild', 'swiftc', 'swift-frontend'}
    assert not any(Path(n.strip()).name in busy for n in
                   subprocess.check_output(['ps', '-Ao', 'comm='], text=True).splitlines())
    out.mkdir()
    report = dict(status='INCOMPLETE', commands=[], checks=[],
                  sourceSHA256={n: digest(ROOT/n) for n in FILES},
                  scope='Explicit immutable virtual registry; no host registry or publisher data',
                  win32BridgeInstalled=False, actualRegistryImportExecuted=False,
                  gameFrameProduced=False, phoneUsed=False)
    with lane.open('a') as log:
        log.write('\nJSNOW REGISTRY SNAPSHOT sole build lane '+out.name+'\n')
    def run(command, name):
        cmd = list(map(str, command))
        report['commands'].append(cmd)
        result = subprocess.run(cmd, cwd=ROOT, text=True, capture_output=True, timeout=120)
        (out/(name+'.stdout')).write_text(result.stdout)
        (out/(name+'.stderr')).write_text(result.stderr)
        assert result.returncode == 0, (name, result.returncode, result.stderr[-3000:])
        return result.stdout
    try:
        for name in FILES:
            target = out/'sources'/name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes((ROOT/name).read_bytes())
        inc = out/'sources/jsnow/Windows'
        for level in ('O1', 'O3'):
            binary = out/('registry-'+level)
            run(['xcrun', 'clang', '-std=c11', '-'+level, '-g', '-Wall', '-Wextra', '-Werror',
                 '-fsanitize=address,undefined', '-fno-sanitize-recover=all', '-I', inc,
                 inc/'PreparedRegistry.c', out/'sources/Tests/PreparedRegistryChecks.c',
                 '-o', binary], level+'-build')
            result = json.loads(run([binary], level+'-run'))
            assert result['checks'] > 300
            assert result['virtualSnapshotOnly'] and not result['win32BridgeInstalled'] and not result['gameplay']
            report['checks'].append(dict(optimization=level, result=result))
        sdk = run(['xcrun', '--sdk', 'iphoneos', '--show-sdk-path'], 'ios-sdk').strip()
        run(['xcrun', 'clang', '-target', 'arm64-apple-ios16.0', '-isysroot', sdk,
             '-std=c11', '-O2', '-Wall', '-Wextra', '-Werror', '-I', inc,
             '-c', inc/'PreparedRegistry.c', '-o', out/'PreparedRegistry-arm64.o'], 'arm64-compile')
        assert all(digest(ROOT/n) == h for n, h in report['sourceSHA256'].items())
        report['status'] = 'BOUNDED_READ_ONLY_REGISTRY_SNAPSHOT_CHECKED_NOT_WIN32_OR_GAMEPLAY'
    except BaseException as error:
        report['failure'] = type(error).__name__+': '+str(error)
        raise
    finally:
        report['artifactSHA256'] = {str(p.relative_to(out)): digest(p) for p in out.rglob('*')
                                    if p.is_file() and p.name != 'receipt.json'}
        (out/'receipt.json').write_text(json.dumps(report, indent=2)+'\n')
        with lane.open('a') as log:
            log.write('JSNOW REGISTRY SNAPSHOT DONE '+report['status']+' lane released\n')
    print(json.dumps(dict(status=report['status'], checks=report['checks'])))


if __name__ == '__main__':
    sys.dont_write_bytecode = True
    main()
