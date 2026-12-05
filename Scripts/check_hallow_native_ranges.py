#!/usr/bin/env python3
"""Check the actual authenticated catalog range entry point with owned TDLib fixtures."""
import argparse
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
    out = args.output.resolve();out.relative_to(ROOT / 'Reports/local');out.mkdir(parents=True, exist_ok=False)
    sources = ['CloudGaming/gameStream/HallowSavedCatalog.swift', 'CloudGaming/gameStream/native_range_probe.swift']
    tracked = [*sources, 'Scripts/check_hallow_native_ranges.py']
    proof = {'status': 'INCOMPLETE', 'sourceSHA256': {n: sha(ROOT / n) for n in tracked}, 'commands': [],
             'liveTelegram': False, 'phoneUsed': False, 'gameExecuted': False,
             'wholePartChecksumForArbitraryRangesClaimed': False, 'nativeCProviderCallbackConnected': False}
    lane = ROOT / 'Reports/local/wine-pipeline.log'
    with lane.open('a') as f:
        f.write('\nHALLOW NATIVE RANGES sole sequential lane ' + out.name + '\n')

    def run(command, label, timeout=180):
        command = list(map(str, command));proof['commands'].append(command)
        p = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, timeout=timeout)
        (out / (label + '.log')).write_text(p.stdout + p.stderr);p.check_returncode();return p.stdout

    try:
        for n in tracked:
            target = out / 'sources' / n;target.parent.mkdir(parents=True, exist_ok=True);target.write_bytes((ROOT / n).read_bytes())
        binary = out / 'native-ranges'
        run(['xcrun', 'swiftc', '-swift-version', '5', '-warnings-as-errors', '-parse-as-library', '-O', '-sanitize=address',
             *[ROOT / n for n in sources], '-o', binary], 'build')
        result = json.loads(run([binary], 'run', 60));proof['result'] = result
        assert len(result['checks']) >= 19 and not result['liveTelegram'] and not result['gameExecuted']
        sdk = run(['xcrun', '--sdk', 'iphoneos', '--show-sdk-path'], 'sdk').strip()
        archive = out / 'libHallowCatalogRanges-arm64.a'
        run(['xcrun', 'swiftc', '-swift-version', '5', '-warnings-as-errors', '-parse-as-library', '-O',
             '-target', 'arm64-apple-ios17.0', '-sdk', sdk, '-module-name', 'HallowCatalogRanges',
             '-emit-library', '-static', ROOT / sources[0], '-o', archive], 'ios-build')
        proof['arm64ArchiveInfo'] = run(['xcrun', 'lipo', '-info', archive], 'ios-info').strip()
        assert all(sha(ROOT / n) == digest for n, digest in proof['sourceSHA256'].items())
        proof['status'] = 'AUTHENTICATED_CATALOG_RANGE_ENTRY_AND_ARM64_COMPILE_VERIFIED_NOT_LIVE_TELEGRAM_OR_NATIVE_GAMEPLAY'
    except BaseException as error:
        proof['failure'] = type(error).__name__ + ': ' + str(error);raise
    finally:
        proof['artifactsSHA256'] = {str(p.relative_to(out)): sha(p) for p in out.rglob('*') if p.is_file()}
        (out / 'receipt.json').write_text(json.dumps(proof, indent=2) + '\n')
        with lane.open('a') as f:
            f.write('HALLOW NATIVE RANGES DONE ' + proof['status'] + ' lane released\n')
    print(json.dumps({'status': proof['status'], 'checks': len(proof['result']['checks'])}))


if __name__ == '__main__':
    main()
