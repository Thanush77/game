#!/usr/bin/env python3
"""Qualify exact initializer dependency reads and preserve checked reader state."""
import argparse
import copy
from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess
from jsnow_initializer_decision_capture import ROOT, BASE, BUILD, PRIOR, REQUESTS, TOTAL, read, sha, plan, plan_sha, addition, derive, validate
import check_jsnow_constructor_batch_model as core


def main():
    p = argparse.ArgumentParser(description=__doc__);p.add_argument('--output', type=Path, required=True)
    out = p.parse_args().output.resolve();out.relative_to(BASE)
    before = read(PRIOR/'receipt.json');core.verify_files(PRIOR, before)
    assert before['result']['status'] == 10 and before['result']['resumeAddress'] == '0x140d9f92c'
    old = (PRIOR/'OwnedStartupConsumer.c').read_text();assert sha(PRIOR/'OwnedStartupConsumer.c') == before['harnessSHA256']
    expected = derive(old)
    busy = {'clang', 'clang++', 'ld', 'make', 'cmake', 'xcodebuild', 'swiftc', 'swift-frontend', 'owned-startup'}
    assert not any(Path(n.strip()).name in busy for n in subprocess.check_output(['ps', '-Ao', 'comm='], text=True).splitlines())
    out.mkdir(exist_ok=False)
    names = ('Scripts/jsnow_initializer_decision_capture.py', 'Scripts/check_jsnow_initializer_decision_capture.py',
             'Tests/PreparedTerminalImageObservationChecks.c')
    r = dict(status='INCOMPLETE', startedUTC=datetime.now(timezone.utc).isoformat(),
             plan=plan(), planSHA256=plan_sha(), sourceSHA256={n: sha(ROOT/n) for n in names},
             commands=[], checks=[], rejectedControls=[], runtimeChanged=False, gameExecuted=False, phoneUsed=False)
    lane = ROOT/'Reports/local/wine-pipeline.log'
    def run(cmd, label):
        cmd = list(map(str, cmd));r['commands'].append(cmd)
        with (out/(label+'.stdout')).open('w') as so, (out/(label+'.stderr')).open('w') as se:
            subprocess.run(cmd, cwd=ROOT, stdout=so, stderr=se, check=True, timeout=180)
        return (out/(label+'.stdout')).read_text()
    with lane.open('a') as log: log.write('\nJSNOW INITIALIZER DECISION CAPTURE sole qualification lane '+out.name+'\n')
    try:
        for folder in ('jsnow/Windows', 'Tests'):
            target = out/'sources'/folder;target.mkdir(parents=True)
            for source in (BUILD/'sources'/folder).glob('Prepared*'):
                if source.is_file(): (target/source.name).write_bytes(source.read_bytes())
        fixture = (ROOT/'Tests/PreparedTerminalImageObservationChecks.c').read_text()
        assert fixture.count('int main(void) {') == 1
        fixture = fixture.replace('int main(void) {', 'static int reader_cases(void) {', 1)
        end = '    printf("{\\\"cases\\\":%u,\\\"wholeCpuResultAndSnapshotUnchanged\\\":true,\\\"gameExecuted\\\":false}\\n",checks);'
        assert end in fixture;fixture = fixture.replace(end, end+'\n    return 0;', 1)
        fixture += ('\nint main(void){assert(!reader_cases());int status=0;'
            'JNPreparedSession *s=jn_prepared_session_create(jn_prepared_original,jn_prepared_original_size,NULL,&status);'
            'assert(s && !status);struct{JNPreparedCPU *cpu;} holder={&s->cpu},*observer=&holder;'
            's->context.remaining=91;uint64_t remaining=s->context.remaining;JNPreparedCPU cpu=s->cpu;JNPreparedResult result=s->result;JNPreparedGuestSnapshot a={0},b={0};'
            'assert(jn_prepared_session_inspect(s,&a));printf("{\\\"exactReadBlock\\\":true");\n'+addition()+
            'printf("}\\n");assert(!memcmp(&cpu,&s->cpu,sizeof(cpu)));assert(!memcmp(&result,&s->result,sizeof(result)));'
            'assert(s->context.remaining==remaining);assert(jn_prepared_session_inspect(s,&b)&&!memcmp(&a,&b,sizeof(a)));jn_prepared_session_destroy(s);return 0;}\n')
        # Reuse the request layout without importing its unrelated printer.
        fixture = fixture.replace('JNPreparedCPU before=session->cpu;JNPreparedResult result=session->result;',
            'uint64_t remaining=session->context.remaining;JNPreparedCPU before=session->cpu;JNPreparedResult result=session->result;',1)
        fixture = fixture.replace('assert(jn_prepared_session_inspect(session,&last)',
            'assert(remaining==session->context.remaining);assert(jn_prepared_session_inspect(session,&last)',1)
        fixture = fixture.replace('static unsigned checks;',
            'typedef struct {uint64_t address;size_t bytes;} JNConstructorRead;\nstatic unsigned checks;', 1)
        source = out/'sources/Tests/InitializerCaptureChecks.c';source.write_text(fixture)
        (out/'OwnedStartupConsumer.c').write_text(expected);r['expectedHarnessSHA256'] = sha(out/'OwnedStartupConsumer.c')
        fixture_dir = BASE/'constructor-intake-qualified-v1'
        q = read(fixture_dir/'receipt.json');manifest = read(fixture_dir/'prepared/manifest.json')
        assert sha(fixture_dir/'prepared/manifest.json') == q['manifestSHA256']
        command = next(c for c in q['commands'] if '-DTEST_CODE=' in ' '.join(c))
        definitions = [x for x in command if x.startswith(('-DTEST_CODE=', '-DTEST_DATA='))];assert len(definitions) == 2
        units = [fixture_dir/'prepared'/n for n in manifest['translationUnits']] or [fixture_dir/'prepared/PreparedProgram.c']
        for n in ('jsnow/Windows/PreparedPE.c', 'jsnow/Windows/PreparedPE.h', 'jsnow/Windows/PreparedAddressSpace.h'):
            assert sha(out/'sources'/n) == before['compiledRuntimeSourceSHA256'][n]
        for level in ('O1', 'O3'):
            binary = out/level
            run(['xcrun', 'clang', '-std=c11', '-'+level, '-Wall', '-Wextra', '-Werror',
                 '-fsanitize=address,undefined', '-fno-sanitize-recover=all',
                 '-I', out/'sources/jsnow/Windows', '-I', out/'sources/Tests',
                 *definitions, *units, source, '-pthread', '-o', binary], level+'-build')
            rows = [json.loads(line) for line in run([binary], level+'-run').splitlines()]
            assert len(rows) == 3 and rows[-2] == dict(cases=15, wholeCpuResultAndSnapshotUnchanged=True, gameExecuted=False)
            value = rows[-1]['initializerDecisionDependenciesAtStop']
            assert validate(value, require_readable=False) == [False]*5
            assert all(not row['firstAdmitted'] and not row['secondAdmitted'] for row in value['ranges'])
            r['checks'].append(dict(optimization=level, exactTenReads=True, terminalReaderCases=15,
                                   cpuResultSnapshotAndInternalQuotaUnchanged=True, absentImageDataNotInvented=True))
        synthetic = dict(planSHA256=plan_sha(), requestCount=10, requestedBytes=TOTAL, ranges=[])
        for i, (at, size) in enumerate(REQUESTS):
            window = dict(address=hex(0x140000000+at), bytes=size, readable=True,
                          hex=bytes((j+31*i)%256 for j in range(size)).hex())
            synthetic['ranges'].append(dict(firstAdmitted=True, secondAdmitted=True, matchedReadableCopies=True,
                                            first=window, second=copy.deepcopy(window)))
        assert all(validate(synthetic))
        mutations = {
            'differentSecond': lambda v: v['ranges'][0]['second'].update(hex='ff'*4096),
            'wrongAddress': lambda v: v['ranges'][2]['first'].update(address='0x0'),
            'wrongSize': lambda v: v['ranges'][3]['first'].update(bytes=8),
            'missingRange': lambda v: v['ranges'].pop(),
            'wrongPlan': lambda v: v.update(planSHA256='0'*64),
            'wrongTotal': lambda v: v.update(requestedBytes=16480),
            'inventedDeniedBytes': lambda v: v['ranges'][4]['second'].update(readable=False),
            'falseAdmittedClaim': lambda v: v['ranges'][4].update(firstAdmitted=False),
            'falseMatchClaim': lambda v: v['ranges'][4].update(matchedReadableCopies=False),
        }
        for label, mutate in mutations.items():
            value = copy.deepcopy(synthetic);mutate(value)
            try: validate(value)
            except (AssertionError, ValueError): r['rejectedControls'].append(label)
            else: raise AssertionError(label)
        assert derive(old).replace(addition(), '', 1) == old
        r['onlyHarnessAdditionInsideExistingPostStopStateCheck'] = True
        for n, digest in r['sourceSHA256'].items(): assert sha(ROOT/n) == digest
        r['status'] = 'EXACT_INITIALIZER_DECISION_READS_AND_INTERNAL_CORE_STATE_QUALIFIED_NOT_GAMEPLAY'
    except BaseException as error:
        r['failure'] = type(error).__name__+': '+str(error);raise
    finally:
        r['artifactSHA256'] = {str(p.relative_to(out)): sha(p) for p in out.rglob('*') if p.is_file() and p.name != 'receipt.json'}
        r['finishedUTC'] = datetime.now(timezone.utc).isoformat()
        (out/'receipt.json').write_text(json.dumps(r, indent=2)+'\n')
        with lane.open('a') as log: log.write('JSNOW INITIALIZER DECISION CAPTURE DONE '+r['status']+' lane released\n')
    print(json.dumps(dict(status=r['status'], checks=r['checks'], rejected=len(r['rejectedControls']))))


if __name__ == '__main__': main()
