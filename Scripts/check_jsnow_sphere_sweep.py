#!/usr/bin/env python3
"""Qualify continuous nominal sphere queries; no game or phone execution."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import signal
import subprocess

ROOT = Path(__file__).resolve().parents[1]
SIM = ROOT / 'Experiments/ProvingGround/sim'
DATA = ROOT / 'Reports/local/hallow-gta-collision-20261212/original-preparation-v1'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    out = args.output.resolve()
    out.relative_to(ROOT / 'Reports/local')
    out.mkdir(parents=True, exist_ok=False)
    sources = [SIM / name for name in ('collision_world.h', 'collision_world.cpp', 'collision_world_c.h', 'collision_world_c.cpp')]
    sources += [ROOT / 'Tests' / name for name in ('JSNOWSphereSweepChecks.cpp', 'JSNOWSphereSweepDataChecks.cpp',
                'JSNOWCollisionTests.cpp', 'JSNOWCollisionCChecks.c', 'JSNOWSphereSweepSwiftChecks.swift', 'test_jsnow_collision.py')]
    sources += [Path(__file__).resolve(), ROOT / 'jsnow/Bakery/rpf_collision.py']
    report = dict(status='INCOMPLETE', startedUTC=datetime.now(timezone.utc).isoformat(),
                  sourcesSHA256={str(p.relative_to(ROOT)): sha(p) for p in sources}, commands=[],
                  sourceComparisons=[], phoneRun=False, gameplayQualified=False, gtaBehaviorProviderImplemented=False,
                  physicalResponseImplemented=False, filterSemanticsImplemented=False, layerSelectionResolved=False,
                  fps120Qualified=False, phone10PercentQualified=False, fiveHourHeatQualified=False,
                  supportedSweeps=['triangle', 'sphere', 'capsule', 'box', 'finite-cylinder'],
                  cylinderSweep='bounded-convex-distance-minimum-and-first-crossing',
                  queryRadiusProfileMetres=[1e-6,1e12],
                  marginsApplied=False, originalFilesModified=False)

    def save():
        (out / 'receipt.json').write_text(json.dumps(report, indent=2) + '\n')

    def run(command, label):
        row = dict(label=label, argv=list(map(str, command)))
        report['commands'].append(row)
        save()
        with (out / (label + '.stdout')).open('w') as stdout, (out / (label + '.stderr')).open('w') as stderr:
            process = subprocess.Popen(row['argv'], cwd=ROOT, stdout=stdout, stderr=stderr, start_new_session=True)
            try:
                code = process.wait(timeout=180)
            except BaseException:
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                process.wait()
                raise
        row['returncode'] = code
        save()
        if code:
            raise RuntimeError(label + ' failed; see captured diagnostics')
        return (out / (label + '.stdout')).read_text()

    def note(verb):
        with (ROOT / 'Reports/local/wine-pipeline.log').open('a') as f:
            f.write('\n' + datetime.now(timezone.utc).isoformat() + ' CODEX ' + verb +
                    ' build lane: sphere collision sweep qualification; no game or phone execution\n')

    note('CLAIM')
    save()
    try:
        common = ['xcrun', 'clang++', '-std=c++17', '-Wall', '-Wextra', '-Werror', '-I', SIM]
        san = ['-O1', '-fsanitize=address,undefined', '-fno-sanitize-recover=all', '-fno-omit-frame-pointer']
        core, bridge = SIM / 'collision_world.cpp', SIM / 'collision_world_c.cpp'
        run(common + san + [core, ROOT / 'Tests/JSNOWSphereSweepChecks.cpp', '-o', out / 'analytic'], 'build-analytic')
        report['analytic'] = run([out / 'analytic'], 'run-analytic').strip()
        run(common + ['-O3'] + [core, ROOT / 'Tests/JSNOWSphereSweepChecks.cpp', '-o', out / 'analytic-O3'], 'build-analytic-O3')
        report['analyticO3'] = run([out / 'analytic-O3'], 'run-analytic-O3').strip()
        run(common + san + [core, ROOT / 'Tests/JSNOWCollisionTests.cpp', '-o', out / 'segment-regression'], 'build-segment-regression')
        report['segmentRegression'] = run([out / 'segment-regression'], 'run-segment-regression').strip()
        run(['xcrun', 'clang', '-std=c11', '-Wall', '-Wextra', '-Werror', '-I', SIM] + san +
            ['-c', ROOT / 'Tests/JSNOWCollisionCChecks.c', '-o', out / 'c-checks.o'], 'build-c-fixture')
        run(common + san + [core, bridge, out / 'c-checks.o', '-o', out / 'c-checks'], 'link-c-fixture')
        report['cABI'] = run([out / 'c-checks'], 'run-c-fixture').strip()
        run(common + san + [core, bridge, ROOT / 'Tests/JSNOWSphereSweepDataChecks.cpp', '-o', out / 'source-checks'], 'build-source-checks')
        preparation = json.loads((DATA / 'receipt.json').read_bytes())
        previous = ROOT / 'Reports/local/hallow-gta-collision-20261212/qualification-v1.json'
        prior = json.loads(previous.read_bytes())
        preparation_path = str((DATA / 'receipt.json').relative_to(ROOT))
        if sha(DATA / 'receipt.json') != prior['evidenceSHA256'][preparation_path]:
            raise RuntimeError('preparation receipt no longer matches prior qualification')
        inputs = {str((DATA / 'receipt.json').relative_to(ROOT)): sha(DATA / 'receipt.json'),
                  str(previous.relative_to(ROOT)): sha(previous)}
        for index, resource in enumerate(preparation['resources']):
            payload = DATA / resource['binary']['file']
            queries = DATA / ('collider-%04d.queries' % index)
            if sha(payload) != resource['binary']['sha256'] or sha(queries) != prior['comparisons'][index]['querySHA256']:
                raise RuntimeError('retained collision/query input changed')
            inputs[str(payload.relative_to(ROOT))] = sha(payload)
            inputs[str(queries.relative_to(ROOT))] = sha(queries)
            result = json.loads(run([out / 'source-checks', payload, queries], 'source-%04d' % index))
            report['sourceComparisons'].append(dict(resource=resource['sourceEntry']['path'], result=result))
            save()
        report['inputSHA256'] = inputs
        report['readerRegression'] = run(['python3', '-m', 'unittest', 'Tests.test_jsnow_collision', '-v'], 'python-reader')
        # Real Swift-to-C execution on Mac, then separate ARM64 iOS compilation.
        for stem in ('collision_world', 'collision_world_c'):
            run(common + ['-O2', '-c', SIM / (stem + '.cpp'), '-o', out / (stem + '.o')], 'mac-' + stem)
        objects = [out / 'collision_world.o', out / 'collision_world_c.o']
        swift = ROOT / 'Tests/JSNOWSphereSweepSwiftChecks.swift'
        run(['xcrun', 'swiftc', '-import-objc-header', SIM / 'collision_world_c.h', swift] + objects +
            ['-lc++', '-o', out / 'swift-checks'], 'build-swift')
        report['swiftABI'] = run([out / 'swift-checks'], 'run-swift').strip()
        sdk = run(['xcrun', '--sdk', 'iphoneos', '--show-sdk-path'], 'sdk').strip()
        for stem in ('collision_world', 'collision_world_c'):
            run(common + ['-O2', '-target', 'arm64-apple-ios18.0', '-isysroot', sdk, '-c', SIM / (stem + '.cpp'),
                          '-o', out / (stem + '-arm64.o')], 'arm64-' + stem)
        run(['xcrun', 'clang', '-std=c11', '-Wall', '-Wextra', '-Werror', '-I', SIM, '-target', 'arm64-apple-ios18.0',
             '-isysroot', sdk, '-c', ROOT / 'Tests/JSNOWCollisionCChecks.c', '-o', out / 'c-checks-arm64.o'], 'arm64-c-fixture')
        run(['xcrun', 'swiftc', '-typecheck', '-target', 'arm64-apple-ios18.0', '-sdk', sdk,
             '-import-objc-header', SIM / 'collision_world_c.h', swift], 'arm64-swift-typecheck')
        if report['sourcesSHA256'] != {str(p.relative_to(ROOT)): sha(p) for p in sources}:
            raise RuntimeError('sources changed during qualification')
        if inputs != {p: sha(ROOT / p) for p in inputs}:
            raise RuntimeError('retained collision/query input changed during qualification')
        report['status'] = 'CONTINUOUS_SPHERE_QUERY_QUALIFIED_NOT_GAMEPLAY'
    except BaseException as error:
        report.update(status='FAILED', error=type(error).__name__ + ': ' + str(error))
        raise
    finally:
        report['finishedUTC'] = datetime.now(timezone.utc).isoformat()
        report['artifactsSHA256'] = {p.name: sha(p) for p in sorted(out.iterdir()) if p.is_file() and p.name != 'receipt.json'}
        save()
        note('RELEASE')
    print(json.dumps(dict(status=report['status'], receipt=str(out / 'receipt.json'),
                          analytic=report['analytic'], comparisons=report['sourceComparisons'])))


if __name__ == '__main__':
    main()
