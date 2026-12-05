#!/usr/bin/env python3
"""Qualify only the ten-record signature comparer; no game or build execution."""
import argparse
import copy
import json
from pathlib import Path
from compare_jsnow_cutscene_selector_progress import ROOT,BASE,CAPTURE,read,sha,tail,rol17
import check_jsnow_constructor_batch_model as core


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();out=args.output.resolve();out.relative_to(BASE);out.mkdir(exist_ok=False)
    before=read(CAPTURE/'receipt.json');core.verify_files(CAPTURE,before);raw=before['result']
    assert before['status']=='ORIGINAL_GTA_UNPACK_LOW_CONTINUATION_OBSERVED_NOT_GAMEPLAY'
    names=('Scripts/check_jsnow_selector_api_tail.py','Scripts/compare_jsnow_cutscene_selector_progress.py')
    r=dict(status='INCOMPLETE',captureReceiptSHA256=sha(CAPTURE/'receipt.json'),
        sourceSHA256={n:sha(ROOT/n)for n in names},alteredEvidenceRejected=[],
        scope='Only calls25575-25584 by required inputs/results plus each run own pointer secret',
        originalEntryGameExecuted=False,newGameExecution=False,rawEvidenceModified=False)
    try:
        r['actualSelfComparison']=tail(raw,raw)
        own=copy.deepcopy(raw);seed=int(own['apiTrace'][30]['raxAfter'],16)^0x5a37281bc42d1678
        own['apiTrace'][30]['raxAfter']=hex(seed)
        for call in own['apiTrace'][25574:25584]:
            name=call['function']
            if name=='EncodePointer':call['raxAfter']=hex(seed^rol17(int(call['arguments'][0],16)))
            elif name=='DecodePointer':call['arguments'][0]=hex(seed^rol17(int(call['raxAfter'],16)))
            call['arguments'][3]='0x1234'  # outside every signature in this tail
        r['ownedDifferentSecretAndUnusedRegisterComparison']=tail(raw,own)
        cases={
            'handled-hidden':lambda x:x['apiTrace'][25574].update(handled=0),
            'spin-argument':lambda x:x['apiTrace'][25574]['arguments'].__setitem__(1,'0x0'),
            'lock-output':lambda x:x['apiTrace'][25574]['outputAfter'].update(hex='00'*40),
            'lock-last-error':lambda x:x['apiTrace'][25574].update(lastErrorAfter=1),
            'enter-pointer':lambda x:x['apiTrace'][25575]['arguments'].__setitem__(0,'0x0'),
            'enter-return-state':lambda x:x['apiTrace'][25575].update(raxAfter='0x1'),
            'decoded-return':lambda x:x['apiTrace'][25576].update(raxAfter='0x1'),
            'decoded-argument':lambda x:x['apiTrace'][25576]['arguments'].__setitem__(0,'0x1'),
            'heap-size':lambda x:x['apiTrace'][25578].update(raxAfter='0x0'),
            'heap-flags':lambda x:x['apiTrace'][25578]['arguments'].__setitem__(1,'0x8'),
            'encoded-output':lambda x:x['apiTrace'][25579].update(raxAfter='0x1'),
            'tail-missing':lambda x:x['apiTrace'].pop(),
        }
        for label,mutate in cases.items():
            bad=copy.deepcopy(raw);mutate(bad)
            try:tail(raw,bad)
            except(AssertionError,ValueError,KeyError,TypeError)as error:r['alteredEvidenceRejected'].append(dict(case=label,reason=type(error).__name__+': '+str(error)))
            else:raise AssertionError('Changed tail accepted: '+label)
        r['status']='TEN_SELECTOR_PREFIX_API_RECORD_SIGNATURES_AND_POINTER_MATH_QUALIFIED_NOT_GAMEPLAY'
    except BaseException as error:r['failure']=type(error).__name__+': '+str(error);raise
    finally:
        for name in names:
            dest=out/'sources'/name;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes((ROOT/name).read_bytes())
        r['artifactSHA256']={str(p.relative_to(out)):sha(p)for p in out.rglob('*')if p.is_file()and p.name!='receipt.json'}
        (out/'receipt.json').write_text(json.dumps(r,indent=2)+'\n')
    print(json.dumps(dict(status=r['status'],rejectedCases=len(r['alteredEvidenceRejected']))))


if __name__=='__main__':main()
