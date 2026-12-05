#!/usr/bin/env python3
"""Audit the 266 actual successful calls after the cleanup-wrapper continuation."""
import argparse
import copy
import importlib.util
import json
from pathlib import Path
import check_jsnow_constructor_batch_model as core
from compare_jsnow_pointer_encoding import rol17

ROOT, BASE, read, sha = core.ROOT, core.BASE, core.read, core.sha
CAPTURE = BASE/'gta-cleanup-wrapper-startup-v1'
FIRST, COUNT = 27034, 266
spec = importlib.util.spec_from_file_location('jsnow_cleanup_tail_private', ROOT/'Scripts/check_jsnow_indirect_helper_api_tail.py')
audit = importlib.util.module_from_spec(spec); spec.loader.exec_module(audit)
# Private module instance: never alter the older comparator's module globals.
audit.FIRST, audit.COUNT = FIRST, COUNT
audit.EXPECTED = dict(EnterCriticalSection=40, LeaveCriticalSection=40, DecodePointer=74,
    HeapSize=37, EncodePointer=74, InitializeCriticalSectionAndSpinCount=1)
records = audit.records


def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--output',type=Path,required=True)
    a=p.parse_args(); out=a.output.resolve(); out.relative_to(BASE); out.mkdir(exist_ok=False)
    names=('Scripts/check_jsnow_cleanup_wrapper_api_tail.py','Scripts/check_jsnow_indirect_helper_api_tail.py')
    r=dict(status='INCOMPLETE',sourceSHA256={n:sha(ROOT/n) for n in names},
        captureReceiptSHA256=sha(CAPTURE/'receipt.json'),alteredEvidenceRejected=[],gameFrameProduced=False)
    try:
        prior=read(CAPTURE/'receipt.json'); core.verify_files(CAPTURE,prior)
        assert prior['comparison']['all27034PriorAPIRecordsCompared']
        raw=prior['result']; assert raw==read(CAPTURE/'reentry.stdout')
        assert len(raw['apiTrace'])==FIRST+COUNT and all(c['handled'] for c in raw['apiTrace'])
        manifest=read(BASE/'gta-cleanup-wrapper-code-v1/prepared/manifest.json')
        r['proof']=records(raw,raw,manifest)
        def find(x,name):return next(c for c in x['apiTrace'][FIRST:FIRST+COUNT] if c['function']==name)
        edits={
            'unhandled':lambda x:find(x,'HeapSize').update(handled=0),
            'heap-pointer':lambda x:find(x,'HeapSize')['arguments'].__setitem__(2,'0x0'),
            'heap-size':lambda x:find(x,'HeapSize').update(raxAfter='0x0'),
            'heap-flags':lambda x:find(x,'HeapSize')['arguments'].__setitem__(1,'0x8'),
            'decode':lambda x:find(x,'DecodePointer').update(raxAfter='0x0'),
            'encode':lambda x:find(x,'EncodePointer').update(raxAfter='0x0'),
            'cs-event':lambda x:find(x,'EnterCriticalSection')['arguments'].__setitem__(0,'0x0'),
            'spin-count':lambda x:find(x,'InitializeCriticalSectionAndSpinCount')['arguments'].__setitem__(1,'0x0'),
            'cs-bytes':lambda x:find(x,'InitializeCriticalSectionAndSpinCount')['outputAfter'].update(hex='00'*40),
            'cs-return':lambda x:find(x,'InitializeCriticalSectionAndSpinCount').update(raxAfter='0x0'),
            'last-error':lambda x:find(x,'HeapSize').update(lastErrorAfter=1),
            'stack-address':lambda x:find(x,'HeapSize')['stackArgumentSlots'][0].update(address='0x0'),
        }
        for label,mutate in edits.items():
            bad=dict(raw,apiTrace=raw['apiTrace'][:FIRST]+copy.deepcopy(raw['apiTrace'][FIRST:]))
            mutate(bad)
            try:records(raw,bad,manifest)
            except(AssertionError,ValueError,KeyError,TypeError):r['alteredEvidenceRejected'].append(label)
            else:raise AssertionError('Altered trace accepted: '+label)
        own=dict(raw,apiTrace=copy.deepcopy(raw['apiTrace']))
        seed=int(own['apiTrace'][30]['raxAfter'],16)^0x123456789; own['apiTrace'][30]['raxAfter']=hex(seed)
        for c in own['apiTrace'][FIRST:FIRST+COUNT]:
            if c['function']=='EncodePointer':c['raxAfter']=hex(seed^rol17(int(c['arguments'][0],16)))
            elif c['function']=='DecodePointer':c['arguments'][0]=hex(seed^rol17(int(c['raxAfter'],16)))
            c['stackArgumentSlots'][0]['value']='0xdeadbeef'; c['arguments'][3]='0xbeef'
        r['ownedDifferentSecretAndUnusedValues']=records(raw,own,manifest)
        r.update(status='CLEANUP_WRAPPER_NEXT_266_SUCCESSFUL_RECORDS_QUALIFIED_NOT_GAMEPLAY',
            successfulPriorRecords=FIRST+COUNT,newAPIImplemented=False)
    except BaseException as e:r['failure']=type(e).__name__+': '+str(e);raise
    finally:
        (out/'qualifier-source.py').write_bytes(Path(__file__).read_bytes())
        r['artifactSHA256']={str(f.relative_to(out)):sha(f)for f in out.rglob('*')if f.is_file()and f.name!='receipt.json'}
        (out/'receipt.json').write_text(json.dumps(r,indent=2)+'\n')
    print(json.dumps({k:r[k]for k in ('status','successfulPriorRecords','proof')}))


if __name__=='__main__':main()
