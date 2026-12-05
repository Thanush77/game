#!/usr/bin/env python3
"""Build the current prepared HALLOW project unsigned, without a device/account."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]


def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    out = parser.parse_args().output.resolve()
    out.relative_to(ROOT / 'Reports/local')
    assert not out.exists()
    lane = ROOT / 'Reports/local/wine-pipeline.log'
    assert lane.read_text().splitlines()[-1].endswith('lane released')
    busy = {'owned-startup', 'xcodebuild', 'swiftc', 'swift-frontend', 'clang', 'clang++', 'ld', 'make', 'cmake'}
    assert not any(Path(p.strip()).name in busy for p in subprocess.check_output(['ps', '-Ao', 'comm='], text=True).splitlines())
    project = ROOT / 'PCGameRuntime-Prepared.xcodeproj'
    pbx = project / 'project.pbxproj'
    objects = json.loads(subprocess.check_output(['plutil', '-convert', 'json', '-o', '-', pbx]))['objects']
    settings = [o['buildSettings'] for o in objects.values()
                if 'JSNOW_PHASE0_NATIVE' in o.get('buildSettings', {}).get('SWIFT_ACTIVE_COMPILATION_CONDITIONS', '')]
    assert len(settings) == 2
    assert all('PC_HALLOW_UNIFIED_MAIN' in s['SWIFT_ACTIVE_COMPILATION_CONDITIONS'] for s in settings)
    references = {str(o.get('path', '')) for o in objects.values()}
    required = ('PCGameRuntime/App/HallowPreparedLibrary.swift', 'CloudGaming/gameStream/HallowNativeSaves.swift',
                'CloudGaming/gameStream/HallowSavedCatalog.swift', 'CloudGaming/gameStream/HallowVerifiedGameSource.swift')
    assert all(name in references for name in required)
    tracked = {pbx, Path(__file__).resolve(), *(ROOT / name for name in required)}
    for name in references:
        path = ROOT / name
        if path.is_file() and path.suffix in {'.swift', '.c', '.h', '.m', '.mm', '.cpp', '.metal', '.plist'}:
            tracked.add(path)
    for folder in ('PCGameRuntime/Core', 'CloudGaming/gameStream'):
        tracked.update(p for p in (ROOT / folder).rglob('*') if p.is_file() and p.suffix in {'.swift', '.c', '.h', '.m', '.mm', '.cpp', '.metal'})
    inputs = {str(p.relative_to(ROOT)): sha(p) for p in sorted(tracked)}
    command = ['xcodebuild', '-project', str(project), '-scheme', 'PCGameRuntime', '-configuration', 'Release',
               '-sdk', 'iphoneos', '-destination', 'generic/platform=iOS', '-derivedDataPath', str(out / 'derived'),
               '-jobs', '2', 'CODE_SIGNING_ALLOWED=NO', 'CODE_SIGNING_REQUIRED=NO',
               'COMPILER_INDEX_STORE_ENABLE=NO', 'build']
    report = dict(status='INCOMPLETE', startedUTC=datetime.now(timezone.utc).isoformat(),
                  sourceSHA256=inputs, command=command, jobs=2, signed=False, installed=False,
                  phoneUsed=False, telegramContacted=False, gameExecuted=False)
    out.mkdir(parents=True)
    with lane.open('a') as log:
        log.write('\nHALLOW current prepared app sole Xcode lane ' + out.name + '\n')
    try:
        with (out / 'build.log').open('w') as log:
            subprocess.run(command, cwd=ROOT, stdout=log, stderr=subprocess.STDOUT, check=True, timeout=900)
        app = out / 'derived/Build/Products/Release-iphoneos/PCGameRuntime.app'
        assert (app / 'PCGameRuntime').is_file()
        assert all(sha(ROOT / name) == digest for name, digest in inputs.items())
        report.update(status='CURRENT_UNIFIED_PREPARED_HALLOW_UNSIGNED_BUILD_ONLY', app=str(app),
                      binarySHA256=sha(app / 'PCGameRuntime'), completedUTC=datetime.now(timezone.utc).isoformat())
    except BaseException as error:
        report['failure'] = type(error).__name__ + ': ' + str(error)
        raise
    finally:
        report['buildLogSHA256'] = sha(out / 'build.log')
        (out / 'receipt.json').write_text(json.dumps(report, indent=2) + '\n')
        with lane.open('a') as log:
            log.write('HALLOW current prepared app DONE ' + report['status'] + ' lane released\n')
    print(json.dumps({key: report[key] for key in ('status', 'binarySHA256', 'signed', 'installed')}))


if __name__ == '__main__':
    main()
