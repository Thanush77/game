#!/usr/bin/env python3
"""Qualify the exact added observation block and corrupt-record rejections."""
import argparse
import copy
from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess
import sys

from build_jsnow_constructor_dependencies_observer import addition
from compare_jsnow_constructor_dependencies import ROOT, BASE, compare, load_dependencies, read, sha
from jsnow_btr_provenance import verify


def fixture(evidence):
    record = copy.deepcopy(evidence['before'])
    record.pop('failure')
    record.update(previousStartupReceiptSHA256=evidence['beforeSHA256'],
        harnessSHA256=evidence['expectedSourceSHA256'], constructorDependencyPlanSHA256=evidence['planSHA256'],
        harnessChange=dict(kind='two-existing-policy-post-stop-dependency-read-batches',
            previousHarnessSHA256=evidence['before']['harnessSHA256'], planSHA256=evidence['planSHA256'],
            headerSHA256=sha(ROOT / 'Tests/PreparedConstructorIntake.h'),
            existing76Plus116ReadsPreserved=True, insideExistingFullCPUResultSnapshotCheck=True))
    record['result'].update(constructorDependencyIntakeCPUResultAndSnapshotUnchanged=True,
        constructorDependencyIntakePlanSHA256=evidence['planSHA256'],
        constructorDependencyIntakeAtStop=dict(requestCount=191, requestedBytes=776800, batches=[
            dict(batch=index, constructorIntakeAtStop=dict(requestCount=len(requests),
                requestedBytes=sum(r['bytes'] for r in requests), windows=[dict(requestAdmitted=True,
                    window=dict(address=r['address'], bytes=r['bytes'], readable=False, hex='')) for r in requests]))
            for index, requests in enumerate(evidence['plan']['batches'])]))
    return record


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    evidence = load_dependencies()
    busy = {'clang', 'clang++', 'ld', 'make', 'cmake', 'xcodebuild', 'swiftc', 'swift-frontend', 'owned-startup'}
    assert not any(Path(n.strip()).name in busy for n in subprocess.check_output(['ps', '-Ao', 'comm='], text=True).splitlines())
    out = args.output.resolve()
    out.relative_to(ROOT / 'Reports/local')
    out.mkdir(exist_ok=False)
    owned = BASE / 'constructor-intake-qualified-v1'
    original_proof = read(owned / 'receipt.json')
    verify(owned, original_proof)
    record = fixture(evidence)
    positive = compare(evidence, record, evidence['expectedSource'])
    assert positive['readableDependencyRequests'] == 0 and len(positive['deniedDependencyRequests']) == 191
    mutations = {
        'wrongHarness': lambda x: x.update(harnessSHA256='0' * 64),
        'wrongPrevious': lambda x: x.update(previousStartupReceiptSHA256='0' * 64),
        'oldCapturesOmitted': lambda x: x['harnessChange'].update(existing76Plus116ReadsPreserved=False),
        'oldCapturedBytesChanged': lambda x: x['result']['constructorIntakeAtStop']['windows'][0]['window'].update(hex='00' * 4096),
        'wrongPlan': lambda x: x.update(constructorDependencyPlanSHA256='0' * 64),
        'stateMutation': lambda x: x['result'].update(constructorDependencyIntakeCPUResultAndSnapshotUnchanged=False),
        'wrongResultPlan': lambda x: x['result'].update(constructorDependencyIntakePlanSHA256='0' * 64),
        'wrongCount': lambda x: x['result']['constructorDependencyIntakeAtStop'].update(requestCount=192),
        'wrongBytes': lambda x: x['result']['constructorDependencyIntakeAtStop'].update(requestedBytes=776801),
        'missingBatch': lambda x: x['result']['constructorDependencyIntakeAtStop']['batches'].pop(),
        'wrongBatchIndex': lambda x: x['result']['constructorDependencyIntakeAtStop']['batches'][0].update(batch=1),
        'wrongBatchCount': lambda x: x['result']['constructorDependencyIntakeAtStop']['batches'][0]['constructorIntakeAtStop'].update(requestCount=129),
        'missingRead': lambda x: x['result']['constructorDependencyIntakeAtStop']['batches'][1]['constructorIntakeAtStop']['windows'].pop(),
        'inventedDeniedByte': lambda x: x['result']['constructorDependencyIntakeAtStop']['batches'][0]['constructorIntakeAtStop']['windows'][0]['window'].update(hex='00'),
        'wrongReadAddress': lambda x: x['result']['constructorDependencyIntakeAtStop']['batches'][0]['constructorIntakeAtStop']['windows'][0]['window'].update(address='0x0'),
        'readableWithoutBytes': lambda x: x['result']['constructorDependencyIntakeAtStop']['batches'][0]['constructorIntakeAtStop']['windows'][0]['window'].update(readable=True),
        'wrongPriorAPI': lambda x: x['result']['apiTrace'][280].update(raxAfter='0x0'),
        'changedVM': lambda x: x['result']['virtualMemoryAtStop']['observedAllocations'][6]['queries'][1].update(protection=4),
    }
    rejected = []
    for label, mutate in mutations.items():
        bad = copy.deepcopy(record)
        mutate(bad)
        try:
            compare(evidence, bad, evidence['expectedSource'])
        except AssertionError:
            rejected.append(label)
        else:
            raise AssertionError('Corrupt dependency fixture admitted: ' + label)
    try:
        compare(evidence, record, evidence['expectedSource'].replace('dependency_reads,128', 'dependency_reads,129'))
    except AssertionError:
        rejected.append('changedExactReadBlock')
    else:
        raise AssertionError('Altered host block admitted')
    names = set(original_proof['sourceSHA256']) | {
        'Scripts/check_jsnow_constructor_dependencies.py', 'Scripts/compare_jsnow_constructor_dependencies.py',
        'Scripts/build_jsnow_constructor_dependencies_observer.py'}
    for module in tuple(sys.modules.values()):
        name = getattr(module, '__file__', None)
        if name and Path(name).resolve().parent == ROOT / 'Scripts':
            names.add(str(Path(name).resolve().relative_to(ROOT)))
    report = dict(status='INCOMPLETE', startedUTC=datetime.now(timezone.utc).isoformat(),
        priorCaptureSHA256=evidence['beforeSHA256'], dependencyPlanSHA256=evidence['planSHA256'],
        expectedDerivedHarnessSHA256=evidence['expectedSourceSHA256'],
        priorReaderQualificationSHA256=sha(owned / 'receipt.json'),
        sourceSHA256={n: sha(ROOT / n) for n in sorted(names)},
        syntheticComparisonCase=positive, alteredEvidenceRejected=rejected,
        nativeOwnedChecks=[], commands=[], originalGameExecuted=False, phoneUsed=False,
        runtimeChanged=False, compilerChanged=False)
    lane = ROOT / 'Reports/local/wine-pipeline.log'

    def run(command, label):
        command = list(map(str, command)); report['commands'].append(command)
        with (out / (label + '.stdout')).open('w') as so, (out / (label + '.stderr')).open('w') as se:
            subprocess.run(command, cwd=ROOT, stdout=so, stderr=se, timeout=180, check=True)
        return (out / (label + '.stdout')).read_text()

    with lane.open('a') as log:
        log.write('\nJSNOW CONSTRUCTOR DEPENDENCY OBSERVER sole qualification lane ' + out.name + '\n')
    try:
        for name in names:
            dest = out / 'sources' / name
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes((ROOT / name).read_bytes())
        c_source = ('#include "sources/jsnow/Windows/PreparedPE.c"\n'
            '#include "sources/Tests/PreparedConstructorIntake.h"\n#include <assert.h>\n'
            'static int read_dependencies(JNPreparedCPU *cpu){\n'
            'struct {JNPreparedCPU *cpu;} holder={cpu},*observer=&holder;\n'
            'printf("{\\\"ownedFixture\\\":true");\n' + addition(evidence['plan']) +
            'printf("}\\n");return 0;}\n'
            'int main(void){int status=0;JNPreparedSession *s=jn_prepared_session_create(jn_prepared_original,jn_prepared_original_size,NULL,&status);'
            'assert(s && !status);JNPreparedCPU cpu=s->cpu;JNPreparedResult r=s->result;JNPreparedGuestSnapshot a={0},b={0};'
            'assert(jn_prepared_session_inspect(s,&a));assert(!read_dependencies(&s->cpu));'
            'assert(!memcmp(&cpu,&s->cpu,sizeof(cpu)) && !memcmp(&r,&s->result,sizeof(r)));'
            'assert(jn_prepared_session_inspect(s,&b) && !memcmp(&a,&b,sizeof(a)));'
            'jn_prepared_session_destroy(s);return 0;}\n')
        source = out / 'ExactDependencyReadBlock.c'
        source.write_text(c_source)
        manifest = read(owned / 'prepared/manifest.json')
        assert sha(owned / 'prepared/manifest.json') == original_proof['manifestSHA256']
        units = [owned / 'prepared' / name for name in manifest['translationUnits']] or [owned / 'prepared/PreparedProgram.c']
        for level in ('O1', 'O3'):
            binary = out / level
            run(['xcrun', 'clang', '-std=c11', '-' + level, '-Wall', '-Wextra', '-Werror',
                '-fsanitize=address,undefined', '-fno-sanitize-recover=all',
                '-I', out / 'sources/jsnow/Windows', '-I', out / 'sources/Tests',
                *units, source, '-pthread', '-o', binary], level + '-build')
            result = json.loads(run([binary], level + '-run'))
            group = result['constructorDependencyIntakeAtStop']
            assert group['requestCount'] == 191 and group['requestedBytes'] == 776800
            for index, (batch, requests) in enumerate(zip(group['batches'], evidence['plan']['batches'], strict=True)):
                assert batch['batch'] == index
                captured = batch['constructorIntakeAtStop']
                assert captured['requestCount'] == len(requests)
                assert captured['requestedBytes'] == sum(r['bytes'] for r in requests)
                for request, readout in zip(requests, captured['windows'], strict=True):
                    address, count = int(request['address'], 16), request['bytes']
                    # This small owned PE has a 0x6000 image at 0x140000000;
                    # two requests are valid image ranges but cross declared
                    # 512-byte sections. Admission and readability differ.
                    admitted = 0x140000000 <= address and address + count <= 0x140006000
                    assert readout['requestAdmitted'] is admitted
                    assert not readout['window']['readable']
                    assert readout['window']['hex'] == ''
                    assert (readout['window']['address'], readout['window']['bytes']) == (request['address'], request['bytes'])
            report['nativeOwnedChecks'].append(dict(optimization=level, exactOriginalReadBlock=True,
                fullCPUResultSnapshotUnchanged=True, batches=[128, 63], requestedBytes=776800,
                admissionAndSectionReadabilityIndependentlyDistinguished=True))
        assert all(sha(ROOT / name) == digest for name, digest in report['sourceSHA256'].items())
        report['status'] = 'EXACT_TWO_POLICY_BOUNDED_DEPENDENCY_READ_BATCHES_AND_COMPARISON_QUALIFIED_NOT_GAMEPLAY'
    except BaseException as error:
        report['failure'] = type(error).__name__ + ': ' + str(error)
        raise
    finally:
        report['finishedUTC'] = datetime.now(timezone.utc).isoformat()
        report['artifactSHA256'] = {str(p.relative_to(out)): sha(p) for p in out.rglob('*')
                                  if p.is_file() and p.name != 'receipt.json'}
        (out / 'receipt.json').write_text(json.dumps(report, indent=2) + '\n')
        with lane.open('a') as log:
            log.write('JSNOW CONSTRUCTOR DEPENDENCY OBSERVER DONE ' + report['status'] + ' lane released\n')
    print(json.dumps(dict(status=report['status'], rejected=len(rejected), ownedChecks=report['nativeOwnedChecks'])))


if __name__ == '__main__':
    main()
