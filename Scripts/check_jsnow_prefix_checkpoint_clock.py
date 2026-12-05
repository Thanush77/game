#!/usr/bin/env python3
"""Verify actual old checkpoint with later clocks retained; reject altered state."""
import argparse
import copy
import json
from pathlib import Path
import check_jsnow_constructor_batch_model as core
import jsnow_prefix_checkpoint_clock as clock

ROOT,BASE,read,sha=core.ROOT,core.BASE,core.read,core.sha


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    out=a.output.resolve();out.relative_to(BASE);out.mkdir(exist_ok=False)
    before_path=BASE/'gta-rng-table-startup-v1/receipt.json'
    after_path=BASE/'gta-cutscene-selector-startup-v2/receipt.json'
    before,after=read(before_path),read(after_path)
    for path,receipt in((before_path,before),(after_path,after)):core.verify_files(path.parent,receipt)
    assert after['status']=='INCOMPLETE'and after['failure']=='AssertionError: '
    assert after['result']==read(after_path.parent/'reentry.stdout')
    a,b=before['result'],after['result'];left=a['sliceSamples'][-1]
    right=next(s for s in b['sliceSamples']if s['instructions']==a['nativeInstructions'])
    names=('Scripts/check_jsnow_prefix_checkpoint_clock.py','Scripts/jsnow_prefix_checkpoint_clock.py')
    r=dict(status='INCOMPLETE',beforeReceiptSHA256=sha(before_path),afterReceiptSHA256=sha(after_path),
        sourceSHA256={n:sha(ROOT/n)for n in names},alteredEvidenceRejected=[],
        rawEvidenceModified=False,originalEntryGameExecuted=False,gameFrameProduced=False,phoneUsed=False)
    try:
        r['actualProof']=clock.compare(a,b,left,right)
        assert [c['call']for c in r['actualProof']['laterClockCallsRetainedOutsideCheckpointScope']]==[25694]
        for label,mutate in{
            'checkpoint-register':lambda v,s:s['registers'].__setitem__(0,'0x1'),
            'checkpoint-flag':lambda v,s:s.update(flags=s['flags']^1),
            'checkpoint-position':lambda v,s:s.update(instructions=s['instructions']+1),
            'checkpoint-api-count':lambda v,s:s.update(apiCalls=s['apiCalls']+1),
            'other-stack-byte':lambda v,s:s['stackMemory'].update(hex='ff'+s['stackMemory']['hex'][2:]),
            'clock-output-mismatch':lambda v,s:v['apiTrace'][28]['outputAfter'].update(hex='01'*8),
            'clock-failed':lambda v,s:v['apiTrace'][28].update(raxAfter='0x0'),
            'clock-unhandled':lambda v,s:v['apiTrace'][28].update(handled=0),
            'earlier-extra-clock':lambda v,s:v['apiTrace'][30].update(function='QueryPerformanceCounter'),
            'missing-prefix-record':lambda v,s:v['apiTrace'].pop(100),
        }.items():
            bad=copy.deepcopy(b);snapshot=copy.deepcopy(right);mutate(bad,snapshot)
            try:clock.compare(a,bad,left,snapshot)
            except(AssertionError,ValueError,KeyError,TypeError,StopIteration)as error:r['alteredEvidenceRejected'].append(dict(case=label,reason=type(error).__name__+': '+str(error)))
            else:raise AssertionError('Changed checkpoint accepted: '+label)
        r['status']='EARLIER_CHECKPOINT_API_PREFIX_WITH_LATER_CLOCKS_SCOPED_AND_QUALIFIED_NOT_GAMEPLAY'
    except BaseException as error:r['failure']=type(error).__name__+': '+str(error);raise
    finally:
        for name in names:
            dest=out/'sources'/name;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes((ROOT/name).read_bytes())
        r['artifactSHA256']={str(p.relative_to(out)):sha(p)for p in out.rglob('*')if p.is_file()and p.name!='receipt.json'}
        (out/'receipt.json').write_text(json.dumps(r,indent=2)+'\n')
    print(json.dumps(dict(status=r['status'],rejectedCases=len(r['alteredEvidenceRejected']))))


if __name__=='__main__':main()
