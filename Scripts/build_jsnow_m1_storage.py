#!/usr/bin/env python3
"""Compile the actual M1 uploader/catalog/restore/UI for arm64 iOS; no signing or device use."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    names = subprocess.check_output(['ps', '-Ao', 'comm'], text=True).splitlines()
    if any(Path(n.strip()).name in {'swiftc', 'swift-frontend', 'xcodebuild', 'clang', 'make', 'cmake', 'ld'} for n in names):
        raise SystemExit('Build lane occupied')
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    sources = [ROOT/'CloudGaming/gameStream'/name for name in
               ['HallowSavedCatalog.swift', 'HallowNativeUpload.swift', 'HallowExistingTelegram.swift','HallowGamePreparation.swift']]
    sources.append(ROOT/'PCGameRuntime/App/HallowUploadView.swift')
    protocol_source = ROOT/'Reports/local/webkit-memory-20261014/game 2/jsnow/ios/JsnowPlayer/HaloCloudLibrary.swift'
    error_source = ROOT/'CloudGaming/gameStream/HallowCloudAPI.swift'
    # Exact production type declarations, avoiding unrelated player/service code.
    protocol = protocol_source.read_text().split('protocol HaloCloudTelegramRequesting {', 1)[1].split('\n}', 1)[0]
    errors = error_source.read_text().split('enum HallowCloudError:', 1)[1].split('\nstruct HallowCloudCredentials', 1)[0]
    types = output/'ExistingTypes.swift'
    types.write_text('import Foundation\nprotocol HaloCloudTelegramRequesting {'+protocol+'\n}\nenum HallowCloudError:'+errors+'\n')
    tracked = sources+[protocol_source, error_source, Path(__file__).resolve()]
    receipt = {'status': 'INCOMPLETE', 'startedUTC': datetime.now(timezone.utc).isoformat(),
               'sourceSHA256': {str(p.relative_to(ROOT)): sha(p) for p in tracked},
               'extractedTypeDeclarationsOnly': True, 'signed': False, 'installed': False,
               'phoneUsed': False, 'telegramContacted': False, 'gameExecuted': False, 'commands': []}
    lane = ROOT/'Reports/local/wine-pipeline.log'
    with lane.open('a') as log:
        log.write('\nJSNOW M1 IOS '+receipt['startedUTC']+' sole arm64 Swift threads1 '+output.name+'\n')
    try:
        sdk = subprocess.check_output(['xcrun', '--sdk', 'iphoneos', '--show-sdk-path'], text=True).strip()
        command = ['xcrun', 'swiftc', '-O', '-whole-module-optimization', '-j', '2', '-num-threads', '1',
                   '-parse-as-library', '-swift-version', '5', '-target', 'arm64-apple-ios17.0', '-sdk', sdk,
                   '-D', 'HALLOW_GAMESTREAM', '-D', 'JSNOW_TDLIB', '-D', 'PC_HALLOW_UNIFIED_MAIN',
                   '-module-name', 'JSnowM1Storage', '-emit-library', '-static', *map(str, sources), str(types),
                   '-o', str(output/'libM1Storage.a')]
        receipt['commands'].append(command)
        with (output/'build.log').open('w') as log:
            subprocess.run(command, cwd=ROOT, stdout=log, stderr=subprocess.STDOUT, check=True, timeout=240)
        members = subprocess.check_output(['xcrun', 'ar', '-t', str(output/'libM1Storage.a')], text=True).splitlines()
        member = next(name for name in members if name.endswith('.o'))
        subprocess.run(['xcrun', 'ar', '-x', str(output/'libM1Storage.a'), member], cwd=output, check=True)
        platform = subprocess.check_output(['xcrun', 'vtool', '-show-build', str(output/member)], text=True)
        (output/'platform.txt').write_text(platform)
        if 'platform IOS' not in platform:
            raise RuntimeError('Incorrect compiled platform')
        if any(sha(ROOT/name) != digest for name, digest in receipt['sourceSHA256'].items()):
            raise RuntimeError('Sources changed during compilation')
        receipt['archiveSHA256'] = sha(output/'libM1Storage.a')
        receipt['status'] = 'PASS_ARM64_IOS_STORAGE_MODULE_ONLY'
    except Exception as error:
        receipt['errorType'] = type(error).__name__
        raise
    finally:
        receipt['completedUTC'] = datetime.now(timezone.utc).isoformat()
        (output/'receipt.json').write_text(json.dumps(receipt, indent=2)+'\n')
        with lane.open('a') as log:
            log.write('JSNOW M1 IOS DONE '+receipt['status']+' '+output.name+' lane released\n')
    print(json.dumps({'status': receipt['status'], 'receipt': str(output/'receipt.json')}))


if __name__ == '__main__':
    main()
