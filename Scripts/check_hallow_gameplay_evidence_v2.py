#!/usr/bin/env python3
"""Check an unintegrated strict-120Hz supplied-evidence model with owned fixtures.

No original game, phone, renderer, GPU instrument, or thermal workload is run.
Version 1 and its successful source/artifact snapshot remain unchanged. This
qualifier selects the alternative V2 source explicitly; no app selects it here.
"""
import argparse
from datetime import datetime, timezone
import fcntl
import hashlib
import json
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[1]
V1 = ROOT / 'Reports/local/jsnow-preparation-20261108/remote-path-v3'
STATUS = 'OWNED_STRICT_120HZ_INTERVAL_EVIDENCE_V2_CHECKED_NOT_GAMEPLAY'


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    out = parser.parse_args().output.resolve()
    out.relative_to((ROOT / 'Reports/local').resolve())
    protected = (ROOT / 'Reports/local/jsnow-gta-intake-20261109').resolve()
    assert out != protected and protected not in out.parents
    assert not out.exists()
    lane = ROOT / 'Reports/local/wine-pipeline.log'
    assert lane.read_text().splitlines()[-1].endswith('lane released'), 'Build lane occupied'
    busy = {'swiftc', 'swift-frontend', 'xcodebuild', 'clang', 'clang++', 'make', 'cmake', 'ld', 'owned-startup'}
    assert not any(Path(name.strip()).name in busy for name in
        subprocess.check_output(['ps', '-Ao', 'comm='], text=True).splitlines()), 'Build lane occupied'
    # Also serialize invocations of this qualifier. Root still schedules the
    # repository-wide build lane; this lock does not replace that ownership.
    lock = (ROOT / 'Reports/local/hallow-gameplay-evidence-v2.lock').open('a')
    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)

    compiled = [ROOT / 'jsnow/World' / name for name in
        ('SharedWorld.swift', 'WorldCPUUsage.swift', 'WorldGameplayEvidenceV2.swift')]
    compiled.append(ROOT / 'jsnow/Tests/WorldGameplayEvidenceV2Checks.swift')
    retained = [ROOT / name for name in
        ('jsnow/World/WorldGameplayEvidence.swift', 'jsnow/Tests/WorldGameplayEvidenceChecks.swift')]
    reference = json.loads((V1 / 'receipt.json').read_text())
    assert reference['status'] == 'VERIFIED_REMOTE_PREPARATION_AND_EVIDENCE_CONTRACT_NOT_GAMEPLAY'
    # Check only the retained evidence source subset. Other old preparation
    # dependencies may have advanced; this makes no whole-old-closure claim.
    retained_subset = [*retained, *compiled[:2]]
    for path in retained_subset:
        name = str(path.relative_to(ROOT))
        archived = V1 / 'sources' / name
        assert sha(path) == sha(archived) == reference['sources'][name]
        assert reference['artifactsSHA256']['sources/' + name] == sha(archived)
    tracked = [*compiled, *retained, Path(__file__).resolve()]
    retained_test_groups = re.findall(r'try test\("([^"\n]+)"\)', retained[1].read_text())
    assert len(retained_test_groups) == 18
    receipt = dict(schema='hallow.owned-gameplay-evidence-v2-qualification/1', status='INCOMPLETE',
        startedUTC=datetime.now(timezone.utc).isoformat(),
        sourceSHA256={str(path.relative_to(ROOT)): sha(path) for path in tracked},
        retainedV1ReceiptPath=str(V1 / 'receipt.json'), retainedV1ReceiptSHA256=sha(V1 / 'receipt.json'),
        retainedV1EvidenceSourcesMatchArchive=True, retainedV1TestGroups=retained_test_groups,
        commands=[], checks=[],
        version2ProductionIntegrated=False, productionAppBuilt=False,
        gameExecuted=False, phoneUsed=False, liveTelegram=False, gpuInstrumentUsed=False,
        gameplayQualified=False, fps120Qualified=False, phone10PercentQualified=False,
        fiveHourHeatQualified=False)
    out.mkdir(parents=True)

    def run(command, label, timeout=240):
        command = list(map(str, command))
        receipt['commands'].append(dict(label=label, argv=command))
        with (out / (label + '.stdout')).open('w') as stdout, (out / (label + '.stderr')).open('w') as stderr:
            subprocess.run(command, cwd=ROOT, stdout=stdout, stderr=stderr, timeout=timeout, check=True)
        return (out / (label + '.stdout')).read_text()

    with lane.open('a') as log:
        log.write('\nHALLOW strict interval evidence V2 sole Swift lane ' + out.name + '\n')
    try:
        for source in tracked:
            staged = out / 'sources' / source.relative_to(ROOT)
            staged.parent.mkdir(parents=True, exist_ok=True)
            staged.write_bytes(source.read_bytes())
            assert sha(staged) == receipt['sourceSHA256'][str(source.relative_to(ROOT))]
        flags = ['-swift-version', '5', '-parse-as-library', '-whole-module-optimization',
            '-warnings-as-errors', '-j', '1', '-num-threads', '1']
        staged_sources = [out / 'sources' / path.relative_to(ROOT) for path in compiled]
        for label, optimization in [('onone-asan', ['-Onone', '-g', '-sanitize=address']), ('optimized', ['-O'])]:
            binary = out / (label + '-checks')
            run(['xcrun', 'swiftc', *optimization, *flags, *staged_sources, '-o', binary], label + '-build')
            result = json.loads(run([binary], label, 90))
            assert result['status'] == STATUS
            assert result['count'] == len(result['checks']) == len(set(result['checks'])) == 21
            assert result['checks'][:18] == retained_test_groups
            assert result['strictIntervalDeadlineSeconds'] == 1.0 / 120.0
            assert result['requiredOnTimeIntervalPercent'] == 99
            assert all(result[key] for key in ('exactAndNextRepresentableDeadlineChecked',
                'integerNinetyNinePercentBoundaryChecked', 'averageCadenceCounterexampleRejected'))
            assert not any(result[key] for key in ('version2ProductionIntegrated', 'actualOriginalGameRun',
                'actualPhoneUsed', 'actual10PercentHardwareResult', 'actual120FPSGameplay', 'actualFiveHourThermalResult'))
            receipt['checks'].append(dict(configuration=label, **result))
        assert all(sha(ROOT / name) == digest for name, digest in receipt['sourceSHA256'].items())
        assert all(sha(out / 'sources' / name) == digest for name, digest in receipt['sourceSHA256'].items())
        assert sha(V1 / 'receipt.json') == receipt['retainedV1ReceiptSHA256']
        receipt.update(status=STATUS, completedUTC=datetime.now(timezone.utc).isoformat())
    except BaseException as error:
        receipt['failure'] = type(error).__name__ + ': ' + str(error)
        raise
    finally:
        receipt['artifactSHA256'] = {str(path.relative_to(out)): sha(path) for path in out.rglob('*')
            if path.is_file() and path.name != 'receipt.json'}
        (out / 'receipt.json').write_text(json.dumps(receipt, indent=2, sort_keys=True) + '\n')
        with lane.open('a') as log:
            log.write('HALLOW strict interval evidence V2 DONE ' + receipt['status'] + ' lane released\n')
        fcntl.flock(lock, fcntl.LOCK_UN)
        lock.close()
    print(json.dumps(dict(status=receipt['status'], receipt=str(out / 'receipt.json'))))


if __name__ == '__main__':
    main()
