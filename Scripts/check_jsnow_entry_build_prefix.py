#!/usr/bin/env python3
"""Compare two sealed builds on the same short original GTA startup prefix.

Only the observation ceiling is reduced for this diagnostic. This is neither
new startup coverage nor gameplay; the normal replay keeps its original limits.
"""
import argparse
import json
from pathlib import Path
import subprocess
import time
import check_jsnow_constructor_batch_model as core

ROOT,BASE,read,sha=core.ROOT,core.BASE,core.read,core.sha


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    out=a.output.resolve();out.relative_to(BASE);out.mkdir(exist_ok=False)
    r=dict(status='INCOMPLETE',sourceSHA256={'Scripts/check_jsnow_entry_build_prefix.py':sha(__file__)},checks=[],
        originalGamePrefixExecuted=True,newGameCoverageClaimed=False,phoneUsed=False,gameFrameProduced=False)
    lane=ROOT/'Reports/local/wine-pipeline.log'
    try:
        before=BASE/'gta-pool-accessor-startup-v1';after=BASE/'gta-remaining-initializers-startup-v1'
        left,right=read(before/'receipt.json'),read(after/'receipt.json');core.verify_files(before,left);core.verify_files(after,right)
        assert left['compiledRuntimeSourceSHA256']==right['compiledRuntimeSourceSHA256'] and left['harnessSHA256']==right['harnessSHA256']
        assert left['gameSHA256']==right['gameSHA256'] and left['localInputBinding']==right['localInputBinding']
        assert right['status']=='INCOMPLETE' and 'SIGTERM'in right['failure']
        assert read(after/'operator-stop.json')['status']=='OPERATOR_STOP_FOR_CONTROLLED_BUILD_MODE_PREFIX_COMPARISON_NOT_GAME_PROGRESS'
        oldprep=BASE/'gta-pool-accessor-code-v1/prepared';newprep=BASE/'gta-remaining-initializers-code-v1/prepared'
        assert all(sha(oldprep/f'PreparedGroup-{g}.c')==sha(newprep/f'PreparedGroup-{g}.c')for g in range(27))
        command=next(c for c in left['commands']if Path(c[0]).name=='caffeinate')
        args=command[3:];assert args==right['commands'][-1][3:] and args[1]=='18000000000'
        args=list(args);args[1]='562499584'
        r.update(normalInstructionCeiling=18000000000,diagnosticInstructionCeiling=562499584,
            baselineReceiptSHA256=sha(before/'receipt.json'),candidateReceiptSHA256=sha(after/'receipt.json'),
            actualRuntimeClosureUnchanged=True,all27OldGroupsByteIdentical=True)
        busy={'clang','clang++','ld','make','xcodebuild','owned-startup'}
        assert not any(Path(row.strip()).name in busy for row in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines())
        with lane.open('a')as f:f.write('\nJSNOW ENTRY BUILD MODE sequential matched-prefix diagnostic '+out.name+'\n')
        for label,folder in(('old-entry-thinlto',before),('new-entry-native',after)):
            binary=folder/'owned-startup';assert sha(binary)==read(folder/'receipt.json')['hostSHA256']
            cmd=['/usr/bin/caffeinate','-i',str(binary),*args];started=time.monotonic()
            with(out/(label+'.stdout')).open('w')as so,(out/(label+'.stderr')).open('w')as se:
                subprocess.run(cmd,cwd=ROOT,stdout=so,stderr=se,check=True,timeout=180)
            elapsed=time.monotonic()-started;result=read(out/(label+'.stdout'))
            assert result['nativeInstructions']==562499584 and result['apiCalls']==25 and len(result['apiTrace'])==25
            assert not result['apiTraceTruncated'] and not result['observationWallLimitReached']
            r['checks'].append(dict(label=label,command=cmd,elapsedSeconds=elapsed,binarySHA256=sha(binary)))
        old,new=read(out/'old-entry-thinlto.stdout'),read(out/'new-entry-native.stdout')
        assert old==new,'Matched-prefix guest/API/memory observation differs'
        r.update(status='MATCHED_ORIGINAL_PREFIX_IDENTICAL_BUILD_SPEED_COMPARED_NOT_GAME_PROGRESS',
            entireGuestObservationEqual=True,all25APIRecordsCompared=True,
            candidateSecondsDividedByBaselineSeconds=r['checks'][1]['elapsedSeconds']/r['checks'][0]['elapsedSeconds'])
    except BaseException as error:r['failure']=type(error).__name__+': '+str(error);raise
    finally:
        (out/'checker-source.py').write_bytes(Path(__file__).read_bytes())
        r['artifactSHA256']={str(f.relative_to(out)):sha(f)for f in out.rglob('*')if f.is_file()and f.name!='receipt.json'}
        (out/'receipt.json').write_text(json.dumps(r,indent=2)+'\n')
        with lane.open('a')as f:f.write('JSNOW ENTRY BUILD MODE DONE '+r['status']+' lane released\n')
    print(json.dumps({k:r[k]for k in('status','checks','candidateSecondsDividedByBaselineSeconds')}))


if __name__=='__main__':main()
