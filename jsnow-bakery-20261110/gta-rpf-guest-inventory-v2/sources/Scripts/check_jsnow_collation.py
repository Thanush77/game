#!/usr/bin/env python3
"""Qualify bounded native weighted comparison, separate from the guest adapter."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    busy = {'clang', 'clang++', 'make', 'cmake', 'xcodebuild', 'swiftc', 'swift-frontend', 'ld', 'owned-startup'}
    assert not any(Path(p.strip()).name in busy for p in subprocess.check_output(['ps', '-Ao', 'comm='], text=True).splitlines())
    out = args.output.resolve()
    out.relative_to(ROOT / 'Reports/local')
    out.mkdir(parents=True, exist_ok=False)
    names = ['Scripts/check_jsnow_collation.py', 'Scripts/build_jsnow_collation_data.py',
             'jsnow/Windows/PreparedCollation.inc', 'jsnow/Windows/PreparedCollation.h',
             'Tests/PreparedCollationUnit.c',
             'jsnow/Windows/PreparedCollationData.inc', 'Tests/PreparedCollationChecks.c',
             'ThirdParty/downloads/madeira/wine/dlls/kernelbase/locale.c',
             'ThirdParty/downloads/madeira/wine/dlls/kernel32/tests/locale.c',
             'ThirdParty/downloads/madeira/wine/include/winternl.h',
             'ThirdParty/downloads/madeira/wine/tools/make_unicode',
             'ThirdParty/downloads/madeira/wine/nls/locale.nls',
             'ThirdParty/downloads/madeira/wine/nls/sortdefault.nls']
    names += [str(p.relative_to(ROOT)) for p in (ROOT / 'ThirdParty/licenses/jsnow-collation').iterdir() if p.is_file()]
    reference = ROOT / 'Reports/local/jsnow-m6-20261107/sorting-reference-v1/Windows-10-Sorting-Weight-Table.txt'
    names.append(str(reference.relative_to(ROOT)))
    proof = {'status': 'INCOMPLETE', 'startedUTC': datetime.now(timezone.utc).isoformat(),
             'sourceSHA256': {n: sha(ROOT / n) for n in names}, 'commands': [], 'checks': [],
             'windowsOracleExecuted': False, 'guestAdapterQualified': False, 'newExportPublished': False,
             'gameplayQualified': False, 'phoneUsed': False}
    lane = ROOT / 'Reports/local/wine-pipeline.log'
    with lane.open('a') as f:
        f.write('\nJSNOW COLLATION sole sequential lane ' + out.name + '\n')

    def run(command, label):
        command = list(map(str, command))
        proof['commands'].append(command)
        p = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, timeout=300)
        (out / (label + '.log')).write_text(p.stdout + p.stderr)
        p.check_returncode()
        return p.stdout

    try:
        for n in names:
            p = out / 'sources' / n
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes((ROOT / n).read_bytes())
        generated = out / 'regenerated.inc'
        proof['dataModel'] = json.loads(run(['python3', ROOT / 'Scripts/build_jsnow_collation_data.py',
                                           '--reference', reference, '--output', generated], 'regenerate'))
        assert generated.read_bytes() == (ROOT / 'jsnow/Windows/PreparedCollationData.inc').read_bytes()
        for level in ('O1', 'O3'):
            binary = out / ('collation-' + level)
            run(['xcrun', 'clang', '-std=c11', '-' + level, '-Wall', '-Wextra', '-Werror',
                 '-fsanitize=address,undefined', '-fno-sanitize-recover=undefined', '-fno-omit-frame-pointer',
                 '-DJN_COLLATION_ALLOC=jn_test_collation_alloc', ROOT / 'Tests/PreparedCollationUnit.c',
                 ROOT / 'Tests/PreparedCollationChecks.c', '-o', binary], level + '-build')
            result = json.loads(run([binary], level + '-run'))
            assert result['primaryTurkishVectors'] == 36 and result['additionalOrderingAndInputChecks']
            assert result['allocationFailurePoints'] >= 8 and result['mixedScriptPropertyCases'] == 1000
            proof['checks'].append({'optimization': level, **result})
        sdk = run(['xcrun', '--sdk', 'iphoneos', '--show-sdk-path'], 'sdk').strip()
        obj = out / 'collation-arm64.o'
        run(['xcrun', 'clang', '-std=c11', '-O2', '-Wall', '-Wextra', '-Werror', '-target', 'arm64-apple-ios18.0',
             '-isysroot', sdk, '-c', ROOT / 'Tests/PreparedCollationUnit.c', '-o', obj], 'arm64')
        proof['arm64CompilationOnly'] = True
        assert all(sha(ROOT / n) == h for n, h in proof['sourceSHA256'].items())
        proof['status'] = 'BOUNDED_PINNED_NATIVE_WEIGHTED_COMPARISON_VERIFIED_NOT_GUEST_API_OR_WINDOWS_OR_GTA_QUALIFICATION'
    except BaseException as e:
        proof['failure'] = type(e).__name__ + ': ' + str(e)
        raise
    finally:
        proof['finishedUTC'] = datetime.now(timezone.utc).isoformat()
        proof['artifactsSHA256'] = {str(p.relative_to(out)): sha(p) for p in out.rglob('*') if p.is_file()}
        (out / 'receipt.json').write_text(json.dumps(proof, indent=2) + '\n')
        with lane.open('a') as f:
            f.write('JSNOW COLLATION DONE ' + proof['status'] + ' lane released\n')
    print(json.dumps({'status': proof['status'], 'checks': len(proof['checks'])}))


if __name__ == '__main__':
    main()
