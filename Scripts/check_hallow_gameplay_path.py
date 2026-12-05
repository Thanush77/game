#!/usr/bin/env python3
"""Verify source-bound preparation and the explicit session evidence contract.

Owned fixtures only. This does not execute GTA, contact Telegram, deploy an app,
or measure iPhone performance. All compiler invocations share one serial lane.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
STREAM = 'CloudGaming/gameStream/'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--checks', nargs='+', choices=['source', 'preparation', 'session-evidence'],
        default=['source', 'preparation', 'session-evidence'])
    args = parser.parse_args()
    busy = {'swiftc', 'swift-frontend', 'xcodebuild', 'clang', 'clang++', 'make', 'cmake', 'ld'}
    if any(Path(p.strip()).name in busy for p in subprocess.check_output(['ps', '-Ao', 'comm='], text=True).splitlines()):
        raise SystemExit('Build lane occupied')
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=False)
    source_checks = [STREAM + p for p in ['HallowSavedCatalog.swift', 'HallowVerifiedGameSource.swift', 'verified_game_source_probe.swift']]
    preparation_checks = [STREAM + p for p in ['HallowSavedCatalog.swift', 'HallowVerifiedGameSource.swift',
        'HallowGamePreparation.swift', 'HallowRemoteGamePreparation.swift', 'remote_preparation_probe.swift']]
    evidence_checks = ['jsnow/World/' + p for p in ['SharedWorld.swift', 'WorldCPUUsage.swift', 'WorldGameplayEvidence.swift']]
    evidence_checks += ['jsnow/Tests/WorldGameplayEvidenceChecks.swift']
    stages = [('source', source_checks, ['HALLOW_VERIFIED_SOURCE_TEST']),
        ('preparation', preparation_checks, ['HALLOW_REMOTE_PREPARATION_TEST']),
        ('session-evidence', evidence_checks, [])]
    stages = [stage for stage in stages if stage[0] in args.checks]
    tracked = sorted(set([source for _, sources, _ in stages for source in sources] + [str(Path(__file__).relative_to(ROOT))]))
    receipt = {'status': 'INCOMPLETE', 'createdUTC': datetime.now(timezone.utc).isoformat(), 'sources': {}, 'commands': [],
        'phoneUsed': False, 'liveTelegram': False, 'currentTelegramGameIdentityVerified': False,
        'gameExecuted': False, 'gameplayQualified': False, 'phone10PercentQualified': False,
        'fps120Qualified': False, 'fiveHourHeatQualified': False}
    for name in tracked:
        target = out / 'sources' / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes((ROOT / name).read_bytes())
        receipt['sources'][name] = sha(target)
    lane = ROOT / 'Reports/local/wine-pipeline.log'
    with lane.open('a') as log:
        log.write('\nHALLOW VERIFIED PREPARATION sole Swift ASan jobs1 ' + out.name + '\n')
    flags = ['xcrun', 'swiftc', '-Onone', '-g', '-whole-module-optimization', '-warnings-as-errors',
        '-j', '1', '-num-threads', '1', '-sanitize=address', '-swift-version', '5', '-parse-as-library']

    def run(label, command, timeout=180):
        command = list(map(str, command))
        receipt['commands'].append({'label': label, 'argv': command})
        with (out / (label + '.stdout')).open('w') as stdout, (out / (label + '.stderr')).open('w') as stderr:
            subprocess.run(command, cwd=ROOT, stdout=stdout, stderr=stderr, timeout=timeout, check=True)
        return (out / (label + '.stdout')).read_text()

    try:
        receipt['checks'] = {}
        for name, sources, defines in stages:
            binary = out / (name + '-checks')
            command = flags + [part for define in defines for part in ['-D', define]]
            run(name + '-build', command + [out / 'sources' / source for source in sources] + ['-o', binary])
            receipt['checks'][name] = json.loads(run(name, [binary], 90))
        receipt['sourcesMatchCurrent'] = all(sha(ROOT / name) == value for name, value in receipt['sources'].items())
        if not receipt['sourcesMatchCurrent']:
            raise RuntimeError('Sources changed during verification')
        receipt['status'] = 'VERIFIED_REMOTE_PREPARATION_AND_EVIDENCE_CONTRACT_NOT_GAMEPLAY'
    except Exception as error:
        receipt['failure'] = str(error)
        raise
    finally:
        receipt['artifactsSHA256'] = {str(p.relative_to(out)): sha(p) for p in out.rglob('*') if p.is_file() and p.name != 'receipt.json'}
        (out / 'receipt.json').write_text(json.dumps(receipt, indent=2, sort_keys=True) + '\n')
        with lane.open('a') as log:
            log.write('HALLOW VERIFIED PREPARATION DONE ' + receipt['status'] + ' lane released\n')
        print(json.dumps({'status': receipt['status'], 'receipt': str(out / 'receipt.json')}))


if __name__ == '__main__':
    main()
