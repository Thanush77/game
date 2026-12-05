#!/usr/bin/env python3
"""Qualify bounded post-stop batch reads using the current real guest core."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'Reports/local/jsnow-gta-intake-20261109'
sys.path.insert(0, str(ROOT / 'jsnow/Compiler'))
from PreparePE import prepare


def read(path):
    return json.loads(path.read_bytes())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    parent = BASE / 'cpuid-v2'
    old = read(parent / 'receipt.json')
    fixture = parent / 'cpuid.exe'
    assert sha(fixture) == old['artifactSHA256']['cpuid.exe']
    busy = {'clang', 'clang++', 'ld', 'make', 'cmake', 'xcodebuild', 'swiftc', 'swift-frontend', 'owned-startup'}
    assert not any(Path(name.strip()).name in busy for name in subprocess.check_output(['ps', '-Ao', 'comm='], text=True).splitlines())
    out = args.output.resolve(); out.relative_to(ROOT / 'Reports/local'); out.mkdir(exist_ok=False)
    names = {'Scripts/check_jsnow_constructor_intake.py', 'Tests/PreparedConstructorIntake.h',
        'Tests/PreparedConstructorIntakeChecks.c', 'Tests/PreparedTerminalImageObservation.h'}
    names |= {str(path.relative_to(ROOT)) for path in (ROOT / 'jsnow/Windows').glob('Prepared*') if path.is_file()}
    names |= {str(path.relative_to(ROOT)) for path in (ROOT / 'jsnow/Compiler').glob('*.py')}
    report = dict(status='INCOMPLETE', startedUTC=datetime.now(timezone.utc).isoformat(),
        fixtureProofSHA256=sha(parent / 'receipt.json'), ownedFixtureSHA256=sha(fixture),
        sourceSHA256={name: sha(ROOT / name) for name in sorted(names)}, commands=[], checks=[],
        runtimeChanged=False, gameExecuted=False, phoneUsed=False)
    lane = ROOT / 'Reports/local/wine-pipeline.log'

    def run(command, label):
        command = list(map(str, command)); report['commands'].append(command)
        with (out / (label + '.stdout')).open('w') as stdout, (out / (label + '.stderr')).open('w') as stderr:
            subprocess.run(command, cwd=ROOT, stdout=stdout, stderr=stderr, timeout=180, check=True)
        return (out / (label + '.stdout')).read_text()

    with lane.open('a') as stream:
        stream.write('\nJSNOW CONSTRUCTOR INTAKE sole qualification lane ' + out.name + '\n')
    try:
        for name in names:
            destination = out / 'sources' / name; destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes((ROOT / name).read_bytes())
        symbol_command = next(command for command in old['commands'] if Path(command[0]).name == 'llvm-nm')
        symbols = {fields[2]: int(fields[0], 16) for line in run(symbol_command, 'symbols').splitlines()
                   if len(fields := line.split()) == 3}
        decoder = ROOT / 'Reports/local/jsnow-m6-20261105/gta-startup-v13-page-tail/decode-pe'
        manifest = prepare(fixture, decoder, out / 'prepared', backend_imports=True)
        assert not manifest['unsupportedInstructions']
        report['decoderSHA256'] = sha(decoder); report['manifestSHA256'] = sha(out / 'prepared/manifest.json')
        units = [out / 'prepared' / name for name in manifest['translationUnits']] or [out / 'prepared/PreparedProgram.c']
        for optimization in ('O1', 'O3'):
            binary = out / optimization
            run(['xcrun', 'clang', '-std=c11', '-' + optimization, '-Wall', '-Wextra', '-Werror',
                '-fsanitize=address,undefined', '-fno-sanitize-recover=all',
                '-I', out / 'sources/jsnow/Windows', '-I', out / 'sources/Tests',
                '-DTEST_CODE=' + hex(symbols['CpuInstruction']), '-DTEST_DATA=' + hex(symbols['CpuSystemInfo']),
                *units, out / 'sources/Tests/PreparedConstructorIntakeChecks.c', '-pthread', '-o', binary], optimization + '-build')
            rows = [json.loads(line) for line in run([binary], optimization + '-run').splitlines()]
            assert len(rows) == 10
            assert rows[-1] == dict(ownedBatchCases=9, invalidNullCPURejected=True,
                wholeCpuResultAndSnapshotUnchanged=True, readOnlyPermissionRetained=True, gameExecuted=False)
            for index, count in ((0, 116), (1, 116), (2, 128)):
                batch = rows[index]['constructorIntakeAtStop']; assert batch['requestCount'] == count
                assert len(batch['windows']) == count
                for slot, observation in enumerate(batch['windows']):
                    window = observation['window']; kind = slot % 4
                    assert observation['requestAdmitted'] is (kind != 2)
                    expected = kind == 1 or (kind == 0 and index != 1)
                    assert window['readable'] is expected
                    assert len(bytes.fromhex(window['hex'])) == (window['bytes'] if expected else 0)
            assert all('constructorIntakeAtStop' not in rows[index] for index in range(3, 8))
            last = rows[8]['constructorIntakeAtStop']
            assert last['requestCount'] == 128 and last['requestedBytes'] == 524288
            assert all(window['requestAdmitted'] and not window['window']['readable'] and
                       window['window']['hex'] == '' for window in last['windows'])
            report['checks'].append(dict(optimization=optimization, **rows[-1],
                actual116RequestBatches=2, max128RequestBatches=2,
                rejectedInvalidBatchPolicies=5, emptyBytesOnDeniedReads=True))
        assert all(sha(ROOT / name) == value for name, value in report['sourceSHA256'].items())
        report['status'] = 'BOUNDED_CONSTRUCTOR_BATCH_READS_PRESERVE_REAL_CORE_STATE_AND_DENIALS_NOT_GAMEPLAY'
    except BaseException as error:
        report['failure'] = type(error).__name__ + ': ' + str(error); raise
    finally:
        report['finishedUTC'] = datetime.now(timezone.utc).isoformat()
        report['artifactSHA256'] = {str(path.relative_to(out)): sha(path) for path in out.rglob('*')
                                  if path.is_file() and path.name != 'receipt.json'}
        (out / 'receipt.json').write_text(json.dumps(report, indent=2) + '\n')
        with lane.open('a') as stream:
            stream.write('JSNOW CONSTRUCTOR INTAKE DONE ' + report['status'] + ' lane released\n')
    print(json.dumps(dict(status=report['status'], checks=report['checks'])))


if __name__ == '__main__':
    main()
