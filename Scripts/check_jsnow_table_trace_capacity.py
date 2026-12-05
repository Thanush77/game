#!/usr/bin/env python3
"""Qualify a larger read-only API recorder for the reached 4096-word table.

The original CRT getter makes repeated API calls. A 1024-record observer has
only 35 records free after the actual 989-call prefix. This changes diagnostic
capacity, not guest instructions, API behavior or native execution limits.
"""
import argparse
import json
from pathlib import Path
import subprocess
import check_jsnow_constructor_batch_model as core

ROOT, BASE, read, sha = core.ROOT, core.BASE, core.read, core.sha


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    prior = BASE/'gta-registration-page-startup-v1'
    receipt = read(prior/'receipt.json'); core.verify_files(prior, receipt)
    assert receipt['status'] == 'ORIGINAL_GTA_REGISTRATION_PAGE_OBSERVED_NOT_GAMEPLAY'
    assert not receipt.get('failure') and len(receipt['result']['apiTrace']) == 989
    assert not receipt['result']['apiTraceTruncated']
    prepared = BASE/'gta-rng-table-code-v1'
    recipe = read(prepared/'receipt.json'); core.verify_files(prepared, recipe)
    assert recipe['captureReceiptSHA256'] == sha(prior/'receipt.json')
    header = ROOT/'Tests/PreparedStartupObserverExpanded.h'
    source = ROOT/'Tests/PreparedStartupObserverExpanded.c'
    assert sha(header) == receipt['sourceSHA256'][str(header.relative_to(ROOT))]
    assert sha(source) == receipt['sourceSHA256'][str(source.relative_to(ROOT))]
    text = header.read_text(); assert text.count('#define JN_STARTUP_API_LIMIT 1024U') == 1
    candidate = text.replace('#define JN_STARTUP_API_LIMIT 1024U', '#define JN_STARTUP_API_LIMIT 32768U')
    out = args.output.resolve(); out.relative_to(BASE); out.mkdir(exist_ok=False)
    names = {'Scripts/check_jsnow_table_trace_capacity.py',
             'Tests/PreparedStartupObserver.h', 'Tests/PreparedStartupObserverExpanded.h',
             'Tests/PreparedStartupObserverExpanded.c', 'Tests/PreparedStartupObserverChecks.c',
             'Tests/PreparedNativeObservationChecks.c', 'jsnow/Windows/PreparedPE.h',
             'jsnow/Windows/PreparedAddressSpace.h'}
    result = dict(status='INCOMPLETE', sourceSHA256={n:sha(ROOT/n) for n in sorted(names)},
        priorCaptureSHA256=sha(prior/'receipt.json'), preparationReceiptSHA256=sha(prepared/'receipt.json'),
        originalCapacity=1024, candidateCapacity=32768, originalTraceRecords=989,
        reason='Reached 4096-word initializer calls the existing CRT thread getter over8192times;35remaining diagnostic slots are insufficient.',
        onlyObserverCapacityChanged=True, guestRuntimeChanged=False, nativeExecutionLimitsChanged=False,
        originalGameExecuted=False, phoneUsed=False, commands=[], checks=[])
    lane = ROOT/'Reports/local/wine-pipeline.log'
    busy = {'clang', 'clang++', 'ld', 'make', 'cmake', 'xcodebuild', 'owned-startup'}
    assert not any(Path(n.strip()).name in busy for n in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines())

    def run(command, label):
        command = list(map(str, command)); result['commands'].append(command)
        with (out/(label+'.stdout')).open('w') as so, (out/(label+'.stderr')).open('w') as se:
            subprocess.run(command, cwd=ROOT, stdout=so, stderr=se, check=True, timeout=120)
        return (out/(label+'.stdout')).read_text()

    with lane.open('a') as f: f.write('\nJSNOW TABLE TRACE sole qualification lane '+out.name+'\n')
    try:
        for name in names:
            dest=out/'sources'/name; dest.parent.mkdir(parents=True, exist_ok=True); dest.write_bytes((ROOT/name).read_bytes())
        (out/'baseline-observer.h').write_text(text)
        candidate_header=out/'sources/Tests/PreparedStartupObserverExpanded.h'
        candidate_header.write_text(candidate)
        result['candidateHeaderSHA256']=sha(candidate_header)
        result['candidateSourceSHA256']=sha(out/'sources/Tests/PreparedStartupObserverExpanded.c')
        assert result['candidateSourceSHA256']==sha(source)
        # The production harness already allocates the recorder with calloc.
        # Its owned test originally used a stack local; use static test storage
        # identically in both versions, without changing any assertion or call.
        test=out/'sources/Tests/PreparedStartupObserverChecks.c'
        original=test.read_text(); assert original.count('    JNStartupObserver observer;')==1
        test.write_text(original.replace('    JNStartupObserver observer;','    static JNStartupObserver observer;'))
        result['ownedFixtureOnlyStorageDurationChange']=True
        for level in ('O1','O3'):
            for fixture in ('PreparedStartupObserverChecks','PreparedNativeObservationChecks'):
                observations={}
                for version, selected_header in [('baseline',out/'baseline-observer.h'),('candidate',candidate_header)]:
                    label=level+'-'+fixture+'-'+version; binary=out/label
                    run(['xcrun','clang','-std=c11','-'+level,'-Wall','-Wextra','-Werror',
                         '-fsanitize=address,undefined','-fno-sanitize-recover=all',
                         '-I',out/'sources/jsnow/Windows','-I',out/'sources/Tests',
                         '-include',selected_header,out/('sources/Tests/'+fixture+'.c'),
                         out/'sources/Tests/PreparedStartupObserverExpanded.c','-o',binary],label+'-build')
                    observations[version]=[json.loads(line) for line in run([binary],label+'-run').splitlines()]
                assert observations['baseline']==observations['candidate'] and len(observations['candidate'])==2
                flags=observations['candidate'][0]
                assert all(v is True for k,v in flags.items() if k!='guestCodeExecuted')
                if 'guestCodeExecuted' in flags: assert flags['guestCodeExecuted'] is False
                assert not observations['candidate'][1]['apiTraceTruncated']
                result['checks'].append(dict(optimization=level,fixture=fixture,
                    originalAndCandidateObservationsIdentical=True,overflowAndAdmissionRejectionsRetained=True,**flags))
        size=out/'ObserverSize.c'
        size.write_text('#include "PreparedStartupObserverExpanded.h"\n#include <stdio.h>\nint main(void){printf("%zu\\n",sizeof(JNStartupObserver));}\n')
        run(['xcrun','clang','-std=c11','-Wall','-Wextra','-Werror','-I',out/'sources/jsnow/Windows',
             '-I',out/'sources/Tests',size,'-o',out/'observer-size'],'size-build')
        result['candidateRecorderBytes']=int(run([out/'observer-size'],'size-run').strip())
        assert 0<result['candidateRecorderBytes']<=128*1024*1024
        assert all(sha(ROOT/name)==digest for name,digest in result['sourceSHA256'].items())
        result['status']='TABLE_TRACE_CAPACITY_PRESERVES_OBSERVATION_AND_REJECTION_SEMANTICS_NOT_GAMEPLAY'
    except BaseException as error:
        result['failure']=type(error).__name__+': '+str(error); raise
    finally:
        result['artifactSHA256']={str(p.relative_to(out)):sha(p) for p in out.rglob('*') if p.is_file() and p.name!='receipt.json'}
        (out/'receipt.json').write_text(json.dumps(result,indent=2)+'\n')
        with lane.open('a') as f:f.write('JSNOW TABLE TRACE DONE '+result['status']+' lane released\n')
    print(json.dumps({k:result[k] for k in ('status','candidateCapacity','candidateRecorderBytes','checks')}))


if __name__=='__main__': main()
