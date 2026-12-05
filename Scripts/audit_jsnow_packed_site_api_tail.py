#!/usr/bin/env python3
"""Audit the three saved FLS/LastError calls after the first packed site.

This is a new bounded audit; historical validators and receipts stay unchanged.
It reads original observations and starts no game, compiler or device operation.
"""
import argparse
from collections import Counter
import copy
import json
from pathlib import Path
import sys
sys.dont_write_bytecode=True
import check_jsnow_constructor_batch_model as core
import check_jsnow_empty_format_api_tail as thread
from jsnow_allocation_caller_startup_prefix import compare as previous_compare

ROOT,BASE,read,sha=core.ROOT,core.BASE,core.read,core.sha
FIRST,END=34792,34795
COUNTS=dict(GetLastError=1,FlsGetValue=1,SetLastError=1)
STATUS='ACTUAL_NEW_KNOWN_API_CONTRACTS_AND_IMPORT_TARGETS_AUDITED_NOT_GAMEPLAY'


def triplet(calls,slots,previous_error):
    assert [call['function']for call in calls]==list(thread.SPECIAL_NAMES)
    assert type(previous_error)is int and 0<=previous_error<=0xffffffff
    for call in calls:
        thread.special_contract(call,slots)
        assert call['lastErrorBefore']==previous_error
        previous_error=call['lastErrorAfter']
    # These actual original helpers save the old error and restore it after
    # FlsGetValue. This relationship is stronger than three isolated API checks.
    assert thread.word(calls[2]['arguments'][0])&0xffffffff==thread.word(calls[0]['raxAfter'])
    assert calls[2]['lastErrorAfter']==calls[0]['lastErrorBefore']
    return previous_error


def validate(raw,manifest):
    trace=raw['apiTrace']
    assert len(trace)==END and raw['apiTraceTruncated']is False
    assert dict(Counter(call['function']for call in trace[FIRST:END]))==COUNTS
    assert [call['ip']for call in trace[FIRST:END]]==['0x1418087d6','0x1418169a8','0x14180883a']
    slots,events=thread.lifecycle(trace,manifest)
    assert trace[FIRST-1]['lastErrorAfterReadable']
    for call in trace[FIRST:END]:thread.metadata(call,trace,manifest)
    restored=triplet(trace[FIRST:END],slots,trace[FIRST-1]['lastErrorAfter'])
    return dict(records=END-FIRST,functionCounts=COUNTS,historicalFLSEventsReconstructed=events,
                liveFLSAtTail=slots,restoredLastError=restored,actualEarlierExportLookupChecked=True,
                lastErrorContinuityChecked=True,originalSavedErrorRestorationChecked=True,
                successfulFLSLastErrorZeroIsRetainedPolicy=True,setLastErrorRAXIsNotWindowsReturnValue=True,
                generalFiberSchedulingQualified=False,wholeWindowsOracle=False,rawEvidenceModified=False)


def records(before,after,manifest):
    assert all(len(raw['apiTrace'])>=END and raw['apiTraceTruncated']is False for raw in(before,after))
    projected=[dict(raw,apiTrace=raw['apiTrace'][:END])for raw in(before,after)]
    proofs=[validate(raw,manifest)for raw in projected];assert proofs[0]==proofs[1]
    required=dict(GetLastError=0,FlsGetValue=1,SetLastError=1)
    differences=0
    for left,right in zip(projected[0]['apiTrace'][FIRST:END],projected[1]['apiTrace'][FIRST:END],strict=True):
        assert set(left)==set(right)and left['function']==right['function']
        if required[left['function']]:
            assert thread.word(left['arguments'][0])&0xffffffff==thread.word(right['arguments'][0])&0xffffffff
        if left['function']!='SetLastError':assert left['raxAfter']==right['raxAfter']
        for key in set(left)-{'arguments','raxBefore','raxAfter','stackArgumentSlots'}:
            assert left[key]==right[key],(left['call'],key)
        for a,b in zip(left['stackArgumentSlots'],right['stackArgumentSlots'],strict=True):
            assert {key:value for key,value in a.items()if key!='value'}=={key:value for key,value in b.items()if key!='value'}
        differences+=left!=right
    return dict(**proofs[0],specialRecordsWithRawDifferences=differences,requiredDWORDArgumentsCompared=True,
                unusedRegistersAndStackValuesNotAPIInputs=True,laterRecordsAudited=False)


def controls(raw,manifest):
    get,fls,put=FIRST,FIRST+1,FIRST+2
    cases=[
        ('unhandled',get,lambda c:c.update(handled=0)),
        ('call-ordinal',get,lambda c:c.update(call=1)),
        ('wrong-function',get,lambda c:c.update(function='FlsGetValue')),
        ('import-target',get,lambda c:c.update(target='0x0')),
        ('import-library',put,lambda c:c.update(library='')),
        ('get-result',get,lambda c:c.update(raxAfter='0x1')),
        ('get-upper-DWORD',get,lambda c:c.update(raxAfter='0x100000000')),
        ('get-mutates-error',get,lambda c:c.update(lastErrorAfter=1)),
        ('get-unreadable-before',get,lambda c:c.update(lastErrorBeforeReadable=False)),
        ('get-unreadable-after',get,lambda c:c.update(lastErrorAfterReadable=False)),
        ('FLS-target',fls,lambda c:c.update(target='0x76000000')),
        ('FLS-lookup-provenance',fls,lambda c:c.update(nativeLookupCall=34)),
        ('FLS-module',fls,lambda c:c.update(nativeModule='0x0')),
        ('FLS-name-source',fls,lambda c:c.update(nameSource='import')),
        ('FLS-target-register',fls,lambda c:c.update(raxBefore='0x0')),
        ('FLS-result',fls,lambda c:c.update(raxAfter='0x72001008')),
        ('FLS-inactive-index',fls,lambda c:c['arguments'].__setitem__(0,'0x2')),
        ('FLS-error-policy',fls,lambda c:c.update(lastErrorAfter=1)),
        ('FLS-error-continuity',fls,lambda c:c.update(lastErrorBefore=1)),
        ('FLS-output',fls,lambda c:c['outputAfter'].update(bytes=1)),
        ('set-error-input',put,lambda c:c['arguments'].__setitem__(0,'0x1')),
        ('set-error-output',put,lambda c:c.update(lastErrorAfter=1)),
        ('set-error-void-policy',put,lambda c:c.update(raxAfter='0x0')),
        ('set-does-not-restore-saved-error',put,lambda c:(c['arguments'].__setitem__(0,'0x1'),c.update(lastErrorAfter=1))),
        ('FLS-allocation-history',76,lambda c:c.update(raxAfter='0x2')),
        ('FLS-set-failure',78,lambda c:c.update(raxAfter='0x0')),
        ('FLS-set-index',78,lambda c:c['arguments'].__setitem__(0,'0x2')),
        ('FLS-stored-value',78,lambda c:c['arguments'].__setitem__(1,'0x72001008')),
        ('unobserved-fiber-switch',1,lambda c:c.update(function='SwitchToFiber')),
        ('stack-position',fls,lambda c:c['stackArgumentSlots'][0].update(position=6)),
        ('stack-unreadable',fls,lambda c:c['stackArgumentSlots'][0].update(readable=False)),
        ('stack-overflow',fls,lambda c:c['stackArgumentSlots'][0].update(overflow=True)),
        ('stack-address',fls,lambda c:c['stackArgumentSlots'][0].update(address='0x70000000')),
        ('prior-error-continuity',FIRST-1,lambda c:c.update(lastErrorAfter=1)),
    ]
    rejected=[]
    def reject(label,bad):
        try:validate(bad,manifest)
        except(AssertionError,KeyError,ValueError,TypeError):rejected.append(label)
        else:raise AssertionError('corrupt FLS/error evidence accepted: '+label)
    for label,index,mutate in cases:
        bad=dict(raw,apiTrace=list(raw['apiTrace']));bad['apiTrace'][index]=copy.deepcopy(bad['apiTrace'][index])
        mutate(bad['apiTrace'][index]);reject(label,bad)
    reject('missing-tail-record',dict(raw,apiTrace=raw['apiTrace'][:-1]))
    reject('truncated-trace',dict(raw,apiTraceTruncated=True))
    owned=copy.deepcopy(raw['apiTrace'][FIRST:END]);saved=0xfedcba98
    owned[0].update(lastErrorBefore=saved,lastErrorAfter=saved,raxAfter=hex(saved))
    owned[1].update(lastErrorBefore=saved,lastErrorAfter=0)
    owned[1]['arguments'][0]='0xabcdef0000000001'
    owned[2]['arguments'][0]='0x12345678fedcba98';owned[2]['lastErrorAfter']=saved
    assert triplet(owned,{1:dict(value=0x72001000,callback=0)},saved)==saved
    # Unused argument registers, stack values and VOID RAX are not Windows
    # inputs/results. Required lower DWORD arguments and real FLS target remain.
    unused=dict(raw,apiTrace=list(raw['apiTrace']))
    for index in range(FIRST,END):
        call=copy.deepcopy(unused['apiTrace'][index]);unused['apiTrace'][index]=call
        call['arguments']=['0xdeadbeef00000000','0x123456789abcdef0','0xffffffffffffffff','0x0']
        if index==fls:call['arguments'][0]='0xabcdef0000000001'
        if index==get:call['raxBefore']='0xffffffffffffffff'
        if index==put:call['raxBefore']=call['raxAfter']='0x76543210fedcba98'
        for slot in call['stackArgumentSlots']:slot['value']='0xffffffffffffffff'
    unused_proof=records(raw,unused,manifest)
    assert unused_proof['specialRecordsWithRawDifferences']==3
    return dict(rejectedControls=rejected,ownedNonzeroSavedErrorAndDWORDUpperBitsAccepted=True,
                ownedUnusedArgumentsStackAndVoidRAXAccepted=unused_proof)


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',type=Path,required=True)
    output=parser.parse_args().output.resolve();output.relative_to(BASE);assert not output.exists()
    capture,prior=BASE/'gta-packed-site-startup-v1',BASE/'gta-allocation-caller-startup-v1'
    prepared=BASE/'gta-observed-packed-site-code-v1/prepared'
    prior_audit=BASE/'allocation-caller-api-tail-audited-v1.json'
    qualification=BASE/'empty-format-api-tail-qualified-v2.json'
    sources=('Scripts/audit_jsnow_packed_site_api_tail.py','Scripts/jsnow_packed_site_startup_prefix.py',
             'Scripts/jsnow_allocation_caller_startup_prefix.py','Scripts/audit_jsnow_allocation_caller_api_tail.py',
             'Scripts/jsnow_float_prefix_startup_prefix.py','Scripts/audit_jsnow_float_prefix_api_tail.py',
             'Scripts/check_jsnow_empty_format_api_tail.py','Scripts/audit_jsnow_known_api_tail.py',
             'Scripts/check_jsnow_virtual_range_api_tail.py','Scripts/compare_jsnow_pointer_encoding.py')
    inputs=(capture/'receipt.json',capture/'reentry.stdout',prior/'receipt.json',prior/'reentry.stdout',
            prepared/'manifest.json',prior_audit,qualification)
    report=dict(status='INCOMPLETE',firstNewRecord=FIRST+1,retainedPrefixRecords=END,records=END-FIRST,
                functionCounts=COUNTS,captureReceiptSHA256=sha(inputs[0]),priorReceiptSHA256=sha(inputs[2]),
                manifestSHA256=sha(inputs[4]),sourceSHA256={name:sha(ROOT/name)for name in sources},
                inputSHA256={str(path.relative_to(ROOT)):sha(path)for path in inputs},
                newAPIImplemented=False,globalHistoricalModelMutated=False,gameRerun=False,
                gameFrameProduced=False,phoneUsed=False)
    try:
        current,previous=read(inputs[0]),read(inputs[2])
        for path,receipt in((capture,current),(prior,previous)):
            core.verify_files(path,receipt);assert receipt['stage']=='complete'
        assert current['previousStartupReceiptSHA256']==sha(inputs[2])and current['gameSHA256']==previous['gameSHA256']
        assert current['manifestSHA256']==report['manifestSHA256']
        raw,before,manifest=current['result'],previous['result'],read(inputs[4])
        assert raw==read(inputs[1])and before==read(inputs[3])and len(before['apiTrace'])==FIRST
        prior_proof=read(prior_audit);core.verify_files(prior_audit.parent,prior_proof)
        assert prior_proof['status']==STATUS and prior_proof['records']==749
        assert prior_proof['captureReceiptSHA256']==sha(prior/'receipt.json')
        proof=read(qualification);core.verify_files(qualification.parent,proof)
        assert proof['status']=='EMPTY_FORMAT_180_ACTUAL_API_RECORDS_FLS_LIFETIME_AND_LAST_ERROR_AUDITED_NOT_GAMEPLAY'
        assert proof['ownedNonzeroDWORDUpperBitsAndFreeReuseControls']
        canonical=core.digest(core.encoded(raw))
        report['proof']=validate(raw,manifest);report['isolatedSelfComparison']=records(raw,raw,manifest)
        report.update(controls(raw,manifest))
        report['prior34792RecordsCompared']=previous_compare(before,dict(raw,apiTrace=raw['apiTrace'][:FIRST]),manifest)
        assert core.digest(core.encoded(raw))==canonical
        assert all(sha(ROOT/name)==digest for name,digest in report['inputSHA256'].items())
        assert all(sha(ROOT/name)==digest for name,digest in report['sourceSHA256'].items())
        report.update(status=STATUS,rawCanonicalSHA256=canonical,rawEvidenceModified=False,
                      inventoryCountsNotAnExpectedGameSequence=True,wholeWindowsOracle=False)
    except BaseException as error:report['failure']=type(error).__name__+': '+str(error);raise
    finally:output.write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(dict(status=report['status'],records=report['records'],functionCounts=COUNTS,
                          rejections=len(report['rejectedControls']))))


if __name__=='__main__':main()
