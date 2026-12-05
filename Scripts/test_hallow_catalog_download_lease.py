#!/usr/bin/env python3
"""Check catalog read ownership using owned replies, without a live account."""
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
    protected = ROOT / 'Reports/local/jsnow-gta-intake-20261109'
    assert out != protected and protected not in out.parents
    assert not out.exists()
    lane = ROOT / 'Reports/local/wine-pipeline.log'
    assert lane.read_text().splitlines()[-1].endswith('lane released')
    busy = {'swiftc', 'swift-frontend', 'xcodebuild', 'clang', 'clang++',
            'make', 'cmake', 'ld', 'owned-startup'}
    assert not any(Path(name.strip()).name in busy for name in
                   subprocess.check_output(['ps', '-Ao', 'comm='], text=True).splitlines())
    names = ('HallowSavedCatalog.swift', 'HallowVerifiedGameSource.swift')
    sources = [ROOT / 'CloudGaming/gameStream' / name for name in names]
    probe = ROOT / 'CloudGaming/gameStream/catalog_download_lease_probe.swift'
    tracked = [*sources, probe, Path(__file__).resolve()]
    report = dict(status='INCOMPLETE', startedUTC=datetime.now(timezone.utc).isoformat(),
                  sourceSHA256={str(p.relative_to(ROOT)): sha(p) for p in tracked},
                  commands=[], liveTelegram=False, phoneUsed=False, gameExecuted=False,
                  manualAndLegacyDownloadPathsCovered=False, nativeGTAProviderImplemented=False)
    out.mkdir(parents=True)

    def run(command, label, timeout=300):
        command = list(map(str, command))
        report['commands'].append(command)
        with (out / (label + '.stdout')).open('w') as so, (out / (label + '.stderr')).open('w') as se:
            subprocess.run(command, cwd=ROOT, stdout=so, stderr=se, check=True, timeout=timeout)
        return (out / (label + '.stdout')).read_text()

    with lane.open('a') as log:
        log.write('\nHALLOW catalog download ownership sole Swift lane ' + out.name + '\n')
    try:
        for source in tracked:
            target = out / 'sources' / source.relative_to(ROOT)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(source.read_bytes())
        staged = [out / 'sources' / p.relative_to(ROOT) for p in sources]
        staged_probe = out / 'sources' / probe.relative_to(ROOT)
        flags = ['-swift-version', '5', '-j', '1', '-num-threads', '1',
                 '-parse-as-library', '-warnings-as-errors']
        run(['xcrun', 'swiftc', '-Onone', '-sanitize=address', *flags,
             '-D', 'HALLOW_CATALOG_LEASE_TEST', *staged, staged_probe,
             '-o', out / 'catalog-download-lease'], 'host-build')
        checks = json.loads(run([out / 'catalog-download-lease'], 'host-checks', 90))
        assert checks['checkCount'] == len(checks['checks']) == 41
        for key in ('crossClientSharedDownloadOwnership', 'differentFileIDsSerialized',
                    'FIFO', 'allThreeDownloadEntryPaths', 'matchingOwnerCleanup',
                    'verifiedSourceIntegration', 'monotonicBoundedWaiting'):
            assert checks[key] is True, key
        assert checks['maximumQueuedOperations'] == 16
        for key in ('networkTransferCancellationClaimed', 'liveTelegram', 'phoneUsed', 'gameExecuted'):
            assert checks[key] is False, key
        report['checks'] = checks
        sdk = subprocess.check_output(['xcrun', '--sdk', 'iphoneos', '--show-sdk-path'], text=True).strip()
        # Production sources compile without the fixture's observation symbols.
        run(['xcrun', 'swiftc', '-O', *flags, '-target', 'arm64-apple-ios18.0',
             '-sdk', sdk, '-module-name', 'HallowCatalogDownloadLease',
             '-emit-library', '-static', *staged,
             '-o', out / 'libHallowCatalogDownloadLease.a'], 'ios-build')
        assert all(sha(ROOT / name) == digest for name, digest in report['sourceSHA256'].items())
        report.update(status='OWNED_CATALOG_DOWNLOAD_OWNERSHIP_AND_IOS_MODULE_CHECKED_NOT_GAMEPLAY',
                      completedUTC=datetime.now(timezone.utc).isoformat())
    except BaseException as error:
        report['failure'] = type(error).__name__ + ': ' + str(error)
        raise
    finally:
        report['artifactSHA256'] = {str(p.relative_to(out)): sha(p) for p in out.rglob('*')
                                    if p.is_file() and p.name != 'receipt.json'}
        (out / 'receipt.json').write_text(json.dumps(report, indent=2) + '\n')
        with lane.open('a') as log:
            log.write('HALLOW catalog download ownership DONE ' + report['status'] + ' lane released\n')
    print(json.dumps(dict(status=report['status'], checks=checks['checkCount'])))


if __name__ == '__main__':
    main()
