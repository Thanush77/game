#!/usr/bin/env python3
"""Qualify native save history/restore with actual M1 storage; compile for iOS."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import signal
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
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=False)
    storage = [ROOT/'CloudGaming/gameStream'/n for n in ['HallowSavedCatalog.swift', 'HallowNativeUpload.swift', 'HallowNativeSaves.swift','HallowGamePreparation.swift']]
    probe = ROOT/'CloudGaming/gameStream/native_upload_probe.swift'
    protocol = ROOT/'Reports/local/webkit-memory-20261014/game 2/jsnow/ios/JsnowPlayer/HaloCloudLibrary.swift'
    tracked = [*storage, probe, protocol, Path(__file__).resolve()]
    receipt = {'status': 'INCOMPLETE', 'startedUTC': datetime.now(timezone.utc).isoformat(),
               'sourceSHA256': {str(p.relative_to(ROOT)): sha(p) for p in tracked},
               'liveTelegram': False, 'phoneUsed': False, 'gameExecuted': False,
               'runtimeSessionHooksInstalled': False, 'commands': []}
    lane = ROOT/'Reports/local/wine-pipeline.log'
    with lane.open('a') as log:
        log.write('\nJSNOW M2 SAVES '+receipt['startedUTC']+' sole Swift ASan/iOS threads1 '+out.name+'\n')

    def run(command, name, timeout=600):
        command = list(map(str, command))
        receipt['activeStage'] = name
        receipt['commands'].append(command)
        with (out/name).open('w') as log, (out/(name+'.stderr')).open('w') as error:
            process = subprocess.Popen(command, cwd=ROOT, stdout=log, stderr=error, start_new_session=True)
            try:
                result = process.wait(timeout=timeout)
            except subprocess.TimeoutExpired:
                os.killpg(process.pid, signal.SIGTERM)
                process.wait(timeout=15)
                raise
            if result:
                raise subprocess.CalledProcessError(result, command)

    try:
        run(['xcrun', 'swiftc', '-Onone', '-whole-module-optimization', '-j', '2', '-num-threads', '1',
             '-sanitize=address', '-swift-version', '5', '-parse-as-library',
             '-Xfrontend', '-debug-time-function-bodies', '-Xfrontend', '-warn-long-expression-type-checking=300',
             '-D', 'HALLOW_NATIVE_UPLOAD_TEST',
             '-D', 'HALLOW_NATIVE_SAVE_TEST', *storage, probe, '-o', out/'native-save-probe'], 'host-build.log')
        run([out/'native-save-probe'], 'controls.json', 90)
        controls = json.loads((out/'controls.json').read_text())
        if controls['tests'] < 46 or controls['saveSync']['tests'] < 20:
            raise RuntimeError('Incomplete storage/save controls')
        receipt['controls'] = controls
        types = out/'ExistingTypes.swift'
        declaration = protocol.read_text().split('protocol HaloCloudTelegramRequesting {', 1)[1].split('\n}', 1)[0]
        types.write_text('import Foundation\nprotocol HaloCloudTelegramRequesting {'+declaration+'\n}\n')
        sdk = subprocess.check_output(['xcrun', '--sdk', 'iphoneos', '--show-sdk-path'], text=True).strip()
        run(['xcrun', 'swiftc', '-O', '-whole-module-optimization', '-j', '2', '-num-threads', '1',
             '-swift-version', '5', '-parse-as-library', '-target', 'arm64-apple-ios17.0', '-sdk', sdk,
             '-module-name', 'HallowNativeSaves', '-emit-library', '-static', *storage, types,
             '-o', out/'libHallowNativeSaves.a'], 'ios-build.log')
        members = subprocess.check_output(['xcrun', 'ar', '-t', str(out/'libHallowNativeSaves.a')], text=True).splitlines()
        member = next(n for n in members if n.endswith('.o'))
        subprocess.run(['xcrun', 'ar', '-x', str(out/'libHallowNativeSaves.a'), member], cwd=out, check=True)
        platform = subprocess.check_output(['xcrun', 'vtool', '-show-build', str(out/member)], text=True)
        (out/'platform.txt').write_text(platform)
        if 'platform IOS' not in platform:
            raise RuntimeError('Wrong target platform')
        if any(sha(ROOT/n) != digest for n, digest in receipt['sourceSHA256'].items()):
            raise RuntimeError('Source changed during qualification')
        receipt.update(status='PASS_LOCAL_NATIVE_SAVE_SYNC_AND_IOS_MODULE',
                       hostSHA256=sha(out/'native-save-probe'), archiveSHA256=sha(out/'libHallowNativeSaves.a'))
    except Exception as error:
        receipt['failure'] = {'stage': receipt.get('activeStage'), 'type': type(error).__name__,
                              'returncode': getattr(error, 'returncode', None)}
        raise
    finally:
        receipt['completedUTC'] = datetime.now(timezone.utc).isoformat()
        (out/'receipt.json').write_text(json.dumps(receipt, indent=2)+'\n')
        with lane.open('a') as log:
            log.write('JSNOW M2 SAVES DONE '+receipt['status']+' '+out.name+' lane released\n')
    print(json.dumps({'status': receipt['status'], 'storageCases': controls['tests'],
                      'saveCases': controls['saveSync']['tests'], 'receipt': str(out/'receipt.json')}))


if __name__ == '__main__':
    main()
