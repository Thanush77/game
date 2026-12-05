#!/usr/bin/env python3
"""Qualify exact post-stop reads, existing permissions and corrupt-copy rejection."""
import argparse
import copy
from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess
from jsnow_object_dependencies import ROOT, BASE, BUILD, PLAN, sha, read, load_plan, addition, derive, validate_capture


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    out = parser.parse_args().output.resolve(); out.relative_to(BASE)
    plan = load_plan(); plan_sha = sha(PLAN)
    old = read(BUILD / 'receipt.json')
    assert sha(BUILD / 'OwnedStartupConsumer.c') == old['harnessSHA256']
    expected = derive((BUILD / 'OwnedStartupConsumer.c').read_text(), plan, plan_sha)
    busy = {'clang', 'clang++', 'ld', 'make', 'cmake', 'xcodebuild', 'swiftc', 'swift-frontend', 'owned-startup'}
    assert not any(Path(n.strip()).name in busy for n in subprocess.check_output(['ps', '-Ao', 'comm='], text=True).splitlines())
    out.mkdir(exist_ok=False)
    report = dict(status='INCOMPLETE', planSHA256=plan_sha, startedUTC=datetime.now(timezone.utc).isoformat(),
                  commands=[], checks=[], alteredCopiesRejected=[], gameExecuted=False, phoneUsed=False,
                  sourceSHA256={n: sha(ROOT / n) for n in ('Scripts/jsnow_object_dependencies.py',
                      'Scripts/check_jsnow_object_dependencies.py', 'Tests/PreparedConstructorIntakeChecks.c')})
    lane = ROOT / 'Reports/local/wine-pipeline.log'
    def run(cmd, label):
        cmd = list(map(str, cmd)); report['commands'].append(cmd)
        with (out / (label + '.stdout')).open('w') as so, (out / (label + '.stderr')).open('w') as se:
            subprocess.run(cmd, cwd=ROOT, stdout=so, stderr=se, check=True, timeout=180)
        return (out / (label + '.stdout')).read_text()
    with lane.open('a') as f: f.write('\nJSNOW OBJECT DEPENDENCIES sole qualification lane ' + out.name + '\n')
    try:
        for folder in ('jsnow/Windows', 'Tests'):
            target = out / 'sources' / folder; target.mkdir(parents=True)
            for source in (BUILD / 'sources' / folder).glob('Prepared*'):
                if source.is_file(): (target / source.name).write_bytes(source.read_bytes())
        test = (ROOT / 'Tests/PreparedConstructorIntakeChecks.c').read_text().replace('int main(void)', 'static int reader_cases(void)')
        test += ('\nint main(void){assert(!reader_cases());int status=0;'
            'JNPreparedSession *s=jn_prepared_session_create(jn_prepared_original,jn_prepared_original_size,NULL,&status);'
            'assert(s && !status);struct{JNPreparedCPU *cpu;} holder={&s->cpu},*observer=&holder;'
            'JNPreparedCPU cpu=s->cpu;JNPreparedResult result=s->result;JNPreparedGuestSnapshot a={0},b={0};'
            'assert(jn_prepared_session_inspect(s,&a));printf("{\\\"exactReadBlock\\\":true");\n' + addition(plan, plan_sha) +
            'printf("}\\n");assert(!memcmp(&cpu,&s->cpu,sizeof(cpu)));assert(!memcmp(&result,&s->result,sizeof(result)));'
            'assert(jn_prepared_session_inspect(s,&b)&&!memcmp(&a,&b,sizeof(a)));jn_prepared_session_destroy(s);return 0;}\n')
        source = out / 'sources/Tests/ObjectDependenciesChecks.c'; source.write_text(test)
        (out / 'OwnedStartupConsumer.c').write_text(expected)
        report['expectedHarnessSHA256'] = sha(out / 'OwnedStartupConsumer.c')
        report['compiledRuntimeSourceSHA256'] = {'jsnow/Windows/PreparedPE.c': sha(out / 'sources/jsnow/Windows/PreparedPE.c')}
        assert report['compiledRuntimeSourceSHA256']['jsnow/Windows/PreparedPE.c'] == old['compiledRuntimeSourceSHA256']['jsnow/Windows/PreparedPE.c']
        fixture = BASE / 'constructor-intake-qualified-v1'
        fixture_proof = read(fixture / 'receipt.json'); report['readerQualificationSHA256'] = sha(fixture / 'receipt.json')
        manifest = read(fixture / 'prepared/manifest.json')
        assert sha(fixture / 'prepared/manifest.json') == fixture_proof['manifestSHA256']
        prior_cmd = next(c for c in fixture_proof['commands'] if '-DTEST_CODE=' in ' '.join(c))
        definitions = [arg for arg in prior_cmd if arg.startswith(('-DTEST_CODE=', '-DTEST_DATA='))]
        assert len(definitions) == 2
        units = [fixture / 'prepared' / name for name in manifest['translationUnits']] or [fixture / 'prepared/PreparedProgram.c']
        for level in ('O1', 'O3'):
            binary = out / level
            run(['xcrun', 'clang', '-std=c11', '-' + level, '-Wall', '-Wextra', '-Werror',
                 '-fsanitize=address,undefined', '-fno-sanitize-recover=all',
                 '-I', out / 'sources/jsnow/Windows', '-I', out / 'sources/Tests',
                 *definitions, *units, source, '-pthread', '-o', binary], level + '-build')
            rows = [json.loads(line) for line in run([binary], level + '-run').splitlines()]
            assert len(rows) == 11 and rows[9]['wholeCpuResultAndSnapshotUnchanged']
            captures = rows[-1]['objectResetDependenciesAtStop']
            assert validate_capture(captures, plan, plan_sha, require_readable=False) == [False] * 5
            assert all(not r['firstAdmitted'] and not r['secondAdmitted'] for r in captures['ranges'])
            report['checks'].append(dict(optimization=level, exactTenReads=True, oldPositiveAndDeniedReaderCases=9,
                cpuResultSnapshotUnchanged=True, noPermissionChanges=True, absentImageDataNotInvented=True))
        # Independent positive byte patterns and mismatches; these are test data,
        # never original-game captures or inputs to preparation.
        synthetic = dict(planSHA256=plan_sha, requestCount=10, requestedBytes=16480, ranges=[])
        for i, request in enumerate(plan['requests']):
            window = dict(address=hex(0x140000000 + request['rva']), bytes=request['bytes'], readable=True,
                          hex=bytes((j + 17 * i) % 256 for j in range(request['bytes'])).hex())
            synthetic['ranges'].append(dict(firstAdmitted=True, secondAdmitted=True,
                matchedReadableCopies=True, first=window, second=copy.deepcopy(window)))
        assert all(validate_capture(synthetic, plan, plan_sha))
        edits = {
            'changedSecondCopy': lambda x: x['ranges'][0]['second'].update(hex='00' * 4096),
            'missingRange': lambda x: x['ranges'].pop(),
            'wrongAddress': lambda x: x['ranges'][2]['first'].update(address='0x0'),
            'inventedDeniedBytes': lambda x: x['ranges'][3]['second'].update(readable=False),
            'wrongPlan': lambda x: x.update(planSHA256='0' * 64),
            'falseMatchClaim': lambda x: x['ranges'][4].update(matchedReadableCopies=False),
        }
        for label, change in edits.items():
            altered = copy.deepcopy(synthetic); change(altered)
            try: validate_capture(altered, plan, plan_sha)
            except (AssertionError, ValueError): report['alteredCopiesRejected'].append(label)
            else: raise AssertionError(label)
        for n, digest in report['sourceSHA256'].items(): assert sha(ROOT / n) == digest
        report['status'] = 'EXACT_TEN_READS_EXISTING_READER_PERMISSIONS_AND_PAIRED_VALIDATION_QUALIFIED_NOT_GAMEPLAY'
    except BaseException as error:
        report['failure'] = type(error).__name__ + ': ' + str(error); raise
    finally:
        report['finishedUTC'] = datetime.now(timezone.utc).isoformat()
        report['artifactSHA256'] = {str(p.relative_to(out)): sha(p) for p in out.rglob('*') if p.is_file() and p.name != 'receipt.json'}
        (out / 'receipt.json').write_text(json.dumps(report, indent=2) + '\n')
        with lane.open('a') as f: f.write('JSNOW OBJECT DEPENDENCIES DONE ' + report['status'] + ' lane released\n')
    print(json.dumps(dict(status=report['status'], checks=report['checks'], rejected=len(report['alteredCopiesRejected']))))


if __name__ == '__main__': main()
