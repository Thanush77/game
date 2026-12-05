#!/usr/bin/env python3
"""Audit a new actual startup tail against retained, explicitly known API contracts.

Observed counts describe the trace, not a Windows/game execution oracle. A new
API or an unqualified variant fails closed instead of gaining a success stub.
Existing validators are cloned into private globals, never modified in place.
"""
import argparse
from collections import Counter
import copy
import json
from pathlib import Path
import types

import check_jsnow_constructor_batch_model as core
import check_jsnow_virtual_range_api_tail as retained

ROOT,BASE,read,sha=core.ROOT,core.BASE,core.read,core.sha
KNOWN=frozenset(retained.REQUIRED)


def model(first,counts):
    assert type(first)is int and first>=0 and counts and set(counts)<=KNOWN
    assert all(type(n)is int and n>0 for n in counts.values())
    environment=dict(retained.__dict__,FIRST=first,COUNT=sum(counts.values()),EXPECTED=dict(counts))
    validate=types.FunctionType(retained.validate.__code__,environment)
    environment['validate']=validate
    compare=types.FunctionType(retained.records.__code__,environment)
    return validate,compare


def check(raw,manifest,first,counts):
    validate,_=model(first,counts)
    assert len(raw['apiTrace'])==first+sum(counts.values()) and not raw['apiTraceTruncated']
    proof=validate(raw,manifest)
    for call in raw['apiTrace'][first:]:
        operation=manifest['operations'][str(int(call['ip'],16)-0x140000000)]
        entry=manifest['imports'][str(operation['importSlot'])]
        assert call['function']==entry['name'] and call['library']==entry['library']
        assert int(call['target'],16)==0x7fff00000000+entry['function']
        assert call['nativeLookupCall']==0 and call['nativeModule']=='0x0'
    return proof


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--capture',type=Path,required=True)
    parser.add_argument('--prior',type=Path,required=True)
    parser.add_argument('--prepared',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    capture,prior,prepared,output=[path.resolve()for path in (args.capture,args.prior,args.prepared,args.output)]
    for path in (capture,prior,prepared,output):path.relative_to(BASE)
    assert not output.exists()
    report=dict(status='INCOMPLETE',captureReceiptSHA256=sha(capture/'receipt.json'),
        priorReceiptSHA256=sha(prior/'receipt.json'),manifestSHA256=sha(prepared/'manifest.json'),
        sourceSHA256={name:sha(ROOT/name)for name in ('Scripts/audit_jsnow_known_api_tail.py',
            'Scripts/check_jsnow_virtual_range_api_tail.py','Scripts/compare_jsnow_pointer_encoding.py')},
        newAPIImplemented=False,globalHistoricalModelMutated=False,gameFrameProduced=False,phoneUsed=False)
    try:
        receipt,previous=read(capture/'receipt.json'),read(prior/'receipt.json')
        core.verify_files(capture,receipt);core.verify_files(prior,previous)
        assert receipt['stage']=='complete' and receipt['gameSHA256']==previous['gameSHA256']
        assert receipt['manifestSHA256']==report['manifestSHA256']
        raw=receipt['result'];assert raw==read(capture/'reentry.stdout')
        manifest=read(prepared/'manifest.json');first=len(previous['result']['apiTrace'])
        assert len(raw['apiTrace'])>first
        counts=dict(Counter(call['function']for call in raw['apiTrace'][first:]))
        report.update(firstNewRecord=first+1,functionCounts=counts,records=sum(counts.values()))
        unknown=set(counts)-KNOWN
        if unknown:raise ValueError('A new independent API model is required: '+', '.join(sorted(unknown)))
        report['proof']=check(raw,manifest,first,counts)
        validate,compare=model(first,counts)
        report['isolatedSelfComparison']=compare(raw,raw,manifest)
        rejected=[]
        for field,replacement in (('handled',0),('target','0x0'),('nativeLookupCall',1),
                                  ('lastErrorAfter',1),('function','UnqualifiedNewAPI')):
            bad=dict(raw,apiTrace=raw['apiTrace'][:first]+copy.deepcopy(raw['apiTrace'][first:]))
            bad['apiTrace'][first][field]=replacement
            try:check(bad,manifest,first,counts)
            except (ValueError,AssertionError,KeyError,TypeError):rejected.append(field)
            else:raise AssertionError('corrupt new tail accepted: '+field)
        report.update(status='ACTUAL_NEW_KNOWN_API_CONTRACTS_AND_IMPORT_TARGETS_AUDITED_NOT_GAMEPLAY',
            rejectedControls=rejected,inventoryCountsNotAnExpectedGameSequence=True,
            wholeWindowsOracle=False,rawEvidenceModified=False)
    except BaseException as error:
        report['failure']=type(error).__name__+': '+str(error);raise
    finally:output.write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({key:report[key]for key in ('status','records','functionCounts','rejectedControls')}))


if __name__=='__main__':main()
