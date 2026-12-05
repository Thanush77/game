#!/usr/bin/env python3
"""Check actual retained clock bytes and reject mismatched state; no game run."""
import argparse
import copy
import json
from pathlib import Path
import check_jsnow_constructor_batch_model as core
import jsnow_rng_checkpoint_clock as clock

ROOT,BASE,read,sha=core.ROOT,core.BASE,core.read,core.sha


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();out=args.output.resolve();out.relative_to(BASE);out.mkdir(exist_ok=False)
    capture=BASE/'gta-rng-table-startup-v1';receipt=read(capture/'receipt.json');core.verify_files(capture,receipt)
    assert receipt['status']=='ORIGINAL_GTA_RNG_TABLE_OBSERVED_NOT_GAMEPLAY'and not receipt.get('failure')
    raw=receipt['result'];before=raw['sliceSamples'][-1]
    # Use only the real clock record in the owned comparator fixture. All raw
    # API records stay in the sealed original receipt, without large copies.
    trace=[copy.deepcopy(c)for c in raw['apiTrace']if c['function']=='QueryPerformanceCounter']
    source=dict(apiTrace=trace);subject=copy.deepcopy(source);snapshot=copy.deepcopy(before)
    value=int.from_bytes(bytes.fromhex(subject['apiTrace'][0]['outputAfter']['hex']),'little')+1234567
    replacement=value.to_bytes(8,'little');subject['apiTrace'][0]['outputAfter']['hex']=replacement.hex()
    stack=snapshot['stackMemory'];data=bytearray.fromhex(stack['hex']);offset=0x7000ffc0-int(stack['address'],16)
    data[offset:offset+8]=replacement;stack['hex']=data.hex()
    r=dict(status='INCOMPLETE',captureReceiptSHA256=sha(capture/'receipt.json'),
        sourceSHA256={n:sha(ROOT/n)for n in('Scripts/check_jsnow_rng_checkpoint_clock.py','Scripts/jsnow_rng_checkpoint_clock.py')},
        actualRetainedClockCellVerified=False,ownedDifferentClockCase=False,alteredEvidenceRejected=[],
        actualNewGameExecution=False,gameFrameProduced=False,phoneUsed=False)
    try:
        r['actualProof']=clock.compare(source,source,before,before);r['actualRetainedClockCellVerified']=True
        r['ownedProof']=clock.compare(source,subject,before,snapshot);r['ownedDifferentClockCase']=True
        for label,mutate in {
            'changed-register':lambda c,s:s['registers'].__setitem__(0,'0x1'),
            'changed-flags':lambda c,s:s.update(flags=s['flags']^1),
            'changed-nonclock-stack-byte':lambda c,s:s['stackMemory'].update(hex='ff'+s['stackMemory']['hex'][2:]),
            'clock-api-result-without-stack-update':lambda c,s:c['apiTrace'][0]['outputAfter'].update(hex='01'*8),
            'clock-failed':lambda c,s:c['apiTrace'][0].update(raxAfter='0x0'),
            'clock-unhandled':lambda c,s:c['apiTrace'][0].update(handled=0),
            'clock-output-unreadable':lambda c,s:c['apiTrace'][0]['outputAfter'].update(readable=False),
            'clock-output-address':lambda c,s:c['apiTrace'][0]['outputAfter'].update(address='0x7000ffb8'),
            'changed-original-table-probe':lambda c,s:s['imageProbes'][1].update(hex='ff'+s['imageProbes'][1]['hex'][2:]),
        }.items():
            bad_source=copy.deepcopy(subject);bad_snapshot=copy.deepcopy(snapshot);mutate(bad_source,bad_snapshot)
            try:clock.compare(source,bad_source,before,bad_snapshot)
            except(AssertionError,ValueError,KeyError,TypeError)as error:r['alteredEvidenceRejected'].append(dict(case=label,reason=type(error).__name__+': '+str(error)))
            else:raise AssertionError('Changed checkpoint accepted: '+label)
        r['status']='RETAINED_QPC_CHECKPOINT_CELL_VERIFIED_WITH_NARROW_OWN_RUN_COMPARISON_NOT_GAMEPLAY'
    except BaseException as error:r['failure']=type(error).__name__+': '+str(error);raise
    finally:
        for name in r['sourceSHA256']:
            dest=out/'sources'/name;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes((ROOT/name).read_bytes())
        r['artifactSHA256']={str(p.relative_to(out)):sha(p)for p in out.rglob('*')if p.is_file()and p.name!='receipt.json'}
        (out/'receipt.json').write_text(json.dumps(r,indent=2)+'\n')
    print(json.dumps(dict(status=r['status'],rejectedCases=len(r['alteredEvidenceRejected']))))


if __name__=='__main__':main()
