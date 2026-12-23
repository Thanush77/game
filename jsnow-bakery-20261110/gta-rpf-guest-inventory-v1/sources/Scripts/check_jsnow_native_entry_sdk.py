#!/usr/bin/env python3
"""Recompile reached locale SDK regressions against the qualified call core.

Retains previous qualified inputs/oracles and records the intentional diagnostic
classification change separately. This is not a Windows or gameplay oracle.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_text())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dispatch-checks', required=True, type=Path)
    parser.add_argument('--locale-checks', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    busy = {'clang', 'clang++', 'make', 'cmake', 'xcodebuild', 'swiftc', 'swift-frontend', 'ld', 'owned-startup'}
    assert not any(Path(n.strip()).name in busy for n in subprocess.check_output(['ps', '-Ao', 'comm='], text=True).splitlines()), 'Sole lane occupied'
    core, locale = read(args.dispatch_checks), read(args.locale_checks)
    assert not core.get('failure') and core['status'] != 'INCOMPLETE'
    assert locale['status'] == 'PINNED_SUPPORTED_LOCALE_VALIDATION_SDK_AND_REJECTIONS_VERIFIED_NOT_GAMEPLAY'
    for receipt, base in ((core, args.dispatch_checks.parent), (locale, args.locale_checks.parent)):
        for name, digest in receipt['artifactsSHA256'].items():
            assert sha(base / name) == digest, name
    for name, digest in core['sourceSHA256'].items():
        assert sha(ROOT / name) == digest, name
    allowed = {'jsnow/Windows/PreparedPE.c', 'jsnow/Windows/PreparedPE.h',
               'Tests/PreparedUserLocaleNameChecks.c', 'Tests/PreparedValidLocaleNameChecks.c'}
    for name, digest in locale['sourceSHA256'].items():
        if sha(ROOT / name) != digest:
            assert name in allowed and name in core['sourceSHA256'], name
    out = args.output.resolve()
    out.relative_to(ROOT / 'Reports/local')
    out.mkdir(parents=True, exist_ok=False)
    names = set(core['sourceSHA256']) | set(locale['sourceSHA256']) | {str(Path(__file__).relative_to(ROOT))}
    proof = {'status': 'INCOMPLETE', 'startedUTC': datetime.now(timezone.utc).isoformat(),
             'sourceSHA256': {n: sha(ROOT / n) for n in sorted(names)}, 'commands': [], 'cases': [],
             'dispatchQualificationSHA256': sha(args.dispatch_checks), 'previousLocaleQualificationSHA256': sha(args.locale_checks),
             'originalExecutableChanged': False, 'gameExecuted': False, 'phoneUsed': False,
             'gameplayQualified': False, 'phone10PercentQualified': False, 'fps120Qualified': False, 'fiveHourHeatQualified': False}
    lane = ROOT / 'Reports/local/wine-pipeline.log'
    with lane.open('a') as log:
        log.write('\nJSNOW NATIVE RESULT SDK sole sequential lane ' + out.name + '\n')

    def run(command, label):
        command = list(map(str, command))
        proof['commands'].append(command)
        with (out / (label + '.stdout')).open('w') as stdout, (out / (label + '.stderr')).open('w') as stderr:
            subprocess.run(command, cwd=ROOT, stdout=stdout, stderr=stderr, timeout=300, check=True)
        return (out / (label + '.stdout')).read_text()

    try:
        for name in sorted(names):
            path = out / 'sources' / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes((ROOT / name).read_bytes())
        flags = ['-std=c11', '-O1', '-Wall', '-Wextra', '-Werror', '-fsanitize=address,undefined',
                 '-fno-sanitize-recover=undefined', '-fno-omit-frame-pointer', '-I', out / 'sources/jsnow/Windows']
        for name in ('PreparedGDI.c', 'PreparedText.m'):
            run(['xcrun', 'clang', *flags, '-c', out / 'sources/jsnow/Windows' / name,
                 '-o', out / (Path(name).stem + '.o')], Path(name).stem + '-build')
        commands = [c for c in locale['commands'] if '-o' in c and any('/Tests/Prepared' in x for x in c)]
        assert len(commands) == 16
        old_base = args.locale_checks.parent.resolve()
        for index, previous in enumerate(commands):
            command = list(previous)
            for i, value in enumerate(command):
                if value.startswith(str(old_base / 'sources') + '/'):
                    command[i] = str(out / 'sources' / Path(value).relative_to(old_base / 'sources'))
                if Path(value).name in ('PreparedGDI.o', 'PreparedText.o'):
                    command[i] = str(out / Path(value).name)
            binary = out / ('sdk-' + str(index))
            command[command.index('-o') + 1] = str(binary)
            run(command, 'sdk-' + str(index) + '-build')
            fixture = next(Path(x).name for x in command if '/Tests/Prepared' in x)
            invocation = [binary] if fixture == 'PreparedSemaphorePEChecks.c' else [binary, out / ('kernel-' + str(index) + '.dll')]
            result = json.loads(run(invocation, 'sdk-' + str(index) + '-run'))
            old_name = Path(previous[previous.index('-o') + 1]).name
            expected = json.loads((old_base / (old_name.replace('valid-name-', '') + '-run.stdout')).read_text()) if index < 2 else locale['legacyRegressions'][index - 2]['result']
            legacy_flag = {'PreparedValidLocaleNameChecks.c': 'resolvedFailureClassificationStillABI',
                           'PreparedUserLocaleNameChecks.c': 'nativeEntryFailureClassificationStillABI'}.get(fixture)
            compared = dict(result)
            if legacy_flag:
                assert expected.pop(legacy_flag) is True
                assert compared.pop('preciseNativeEntryFailuresPreserved') is True
            assert compared == expected, (fixture, compared, expected)
            proof['cases'].append({'fixture': fixture, 'result': result, 'previousResultExceptRecordedClassificationMatches': True})
        assert all(sha(ROOT / n) == h for n, h in proof['sourceSHA256'].items())
        proof['status'] = 'SIXTEEN_CURRENT_CORE_SDK_REGRESSIONS_PRECISE_ERRORS_PRESERVED_NOT_GAMEPLAY'
    except BaseException as error:
        proof['failure'] = type(error).__name__ + ': ' + str(error)
        raise
    finally:
        proof['finishedUTC'] = datetime.now(timezone.utc).isoformat()
        proof['artifactsSHA256'] = {str(p.relative_to(out)): sha(p) for p in out.rglob('*') if p.is_file()}
        (out / 'receipt.json').write_text(json.dumps(proof, indent=2) + '\n')
        with lane.open('a') as log:
            log.write('JSNOW NATIVE RESULT SDK DONE ' + proof['status'] + ' lane released\n')
    print(json.dumps({'status': proof['status'], 'sdkRuns': len(proof['cases'])}))


if __name__ == '__main__':
    main()
