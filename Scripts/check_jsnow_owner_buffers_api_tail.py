#!/usr/bin/env python3
"""Audit actual owner-buffer continuation records with retained closed contracts."""
import sys
sys.dont_write_bytecode=True
import json
import types
from collections import Counter
from pathlib import Path
import check_jsnow_constructor_batch_model as core
import check_jsnow_object16_api_tail as retained

ROOT,BASE,read,sha=core.ROOT,core.BASE,core.read,core.sha

def main():
    capture=BASE/'gta-owner-buffers-reset-startup-retry-v1'
    previous=BASE/'gta-pointer-array-reset-startup-v1'
    prepared=BASE/'gta-owner-buffers-reset-code-v1'
    out=BASE/'owner-buffers-api-tail-qualified-v1.json'
    assert not out.exists()
    report=dict(status='INCOMPLETE',newAPIImplemented=False,globalHistoricalModelMutated=False,
        countsAreObservedInventoryNotExpectedGameSequence=True,wholeWindowsOracle=False,
        gameFrameProduced=False,phoneUsed=False)
    names=('Scripts/check_jsnow_owner_buffers_api_tail.py','Scripts/check_jsnow_object16_api_tail.py',
        'Scripts/audit_jsnow_known_api_tail.py','Scripts/check_jsnow_virtual_range_api_tail.py',
        'Scripts/compare_jsnow_pointer_encoding.py','Scripts/check_jsnow_constructor_batch_model.py')
    report['sourceSHA256']={n:sha(ROOT/n)for n in names}
    inputs=(capture/'receipt.json',capture/'reentry.stdout',previous/'receipt.json',
        prepared/'receipt.json',prepared/'prepared/manifest.json',
        BASE/'owner-buffers-reset-qualified-v2/receipt.json',BASE/'object16-api-tail-qualified-v1.json')
    report['evidenceSHA256']={str(p.relative_to(ROOT)):sha(p)for p in inputs}
    try:
        receipt,before=read(capture/'receipt.json'),read(previous/'receipt.json')
        core.verify_files(capture,receipt);core.verify_files(previous,before)
        assert receipt['status']=='ORIGINAL_GTA_OWNER_BUFFERS_RESET_CONTINUATION_OBSERVED_NOT_GAMEPLAY'
        assert receipt['stage']=='complete' and receipt['comparison']['allPriorAPIRecordsCompared']
        assert receipt['comparison']['priorAPIRecordsCompared']==32919
        assert receipt['previousStartupReceiptSHA256']==sha(previous/'receipt.json')
        assert receipt['preparedReceiptSHA256']==sha(prepared/'receipt.json')
        assert receipt['ownerBuffersResetQualificationSHA256']==sha(BASE/'owner-buffers-reset-qualified-v2/receipt.json')
        raw=receipt['result'];assert raw==read(capture/'reentry.stdout')
        assert raw['status']==10 and raw['resumeAddress']=='0x1407d5080'
        assert not raw['apiTraceTruncated'] and not raw['observationWallLimitReached']
        first=len(before['result']['apiTrace']);assert first==32919
        counts=dict(Counter(c['function']for c in raw['apiTrace'][first:]))
        assert counts==dict(EnterCriticalSection=32,LeaveCriticalSection=32,EncodePointer=48,DecodePointer=48,HeapSize=24)
        manifest=read(prepared/'prepared/manifest.json')
        assert sha(prepared/'prepared/manifest.json')==receipt['manifestSHA256']
        # Clone only the retained validators' globals. Historical FIRST/model
        # constants and source files stay immutable.
        namespace=dict(retained.__dict__,FIRST=first)
        for name in ('check','history_summary','controls'):
            namespace[name]=types.FunctionType(getattr(retained,name).__code__,namespace)
        proof=namespace['check'](raw,manifest,counts)
        history=namespace['history_summary'](raw)
        controls=namespace['controls'](raw,manifest,counts)
        assert retained.FIRST==32506
        assert all(sha(ROOT/n)==v for n,v in report['sourceSHA256'].items())
        assert all(sha(ROOT/n)==v for n,v in report['evidenceSHA256'].items())
        report.update(status='OWNER_BUFFERS_184_ACTUAL_API_RECORDS_TYPED_CONTRACTS_AUDITED_NOT_GAMEPLAY',
            captureReceiptSHA256=sha(capture/'receipt.json'),priorReceiptSHA256=sha(previous/'receipt.json'),
            preparationReceiptSHA256=sha(prepared/'receipt.json'),manifestSHA256=receipt['manifestSHA256'],
            firstNewRecord=first+1,records=sum(counts.values()),functionCounts=counts,
            proof=proof,history=history,controls=controls,fullNewTailAudited=True,
            earlierAPIsRetainPriorQualification=True,rawEvidenceModified=False)
    except BaseException as error:
        report['failure']=type(error).__name__+': '+str(error);raise
    finally:
        out.write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(dict(status=report['status'],records=report['records'],rejectedControls=len(report['controls']['rejectedControls']))))

if __name__=='__main__':main()
