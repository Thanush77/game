"""Compare a purely post-stop capture without changing the execution oracle."""
import re
import check_jsnow_constructor_batch_model as core
import compare_jsnow_compact_pool_init_progress as parent
from jsnow_code_band_observer import derive,digest
ROOT,BASE,read,sha=core.ROOT,core.BASE,core.read,core.sha
CAPTURE=BASE/'gta-compact-pool-init-startup-v1'
FOLDER=BASE/'gta-compact-pool-init-code-v1'


def load_inputs():
    before=read(CAPTURE/'receipt.json');core.verify_files(CAPTURE,before)
    assert before['status']=='ORIGINAL_GTA_COMPACT_POOL_INIT_CONTINUATION_OBSERVED_NOT_GAMEPLAY'
    assert before['comparison']['all25795PriorAPIRecordsCompared']
    assert before['result']['status']==10 and before['result']['resumeAddress']==before['result']['stopTarget']
    qp=BASE/'code-band-observer-qualified-v1/receipt.json';q=read(qp);core.verify_files(qp.parent,q)
    assert q['status']=='BOUNDED_POST_STOP_CODE_BAND_AND_UNCHANGED_CORE_STATE_QUALIFIED_NOT_GAMEPLAY'
    assert q['captureReceiptSHA256']==sha(CAPTURE/'receipt.json') and len(q['alteredHarnessesRejected'])==8
    assert len(q['checks'])==2
    source=(CAPTURE/'OwnedStartupConsumer.c').read_text();expected=derive(source)
    assert q['oldHarnessSHA256']==digest(source)==before['harnessSHA256']
    assert q['expectedHarnessSHA256']==digest(expected)
    inherited=parent.load_inputs()
    assert inherited['manifestSHA256']==before['manifestSHA256']
    return dict(before=before,beforeSHA256=sha(CAPTURE/'receipt.json'),manifest=inherited['manifest'],
        recipe=inherited['recipe'],recipeSHA256=inherited['recipeSHA256'],manifestSHA256=inherited['manifestSHA256'],
        qualification=q,qualificationSHA256=sha(qp),proof=q['checks'],
        apiTailQualificationSHA256=before['apiTailQualificationSHA256'],
        reconciliationSHA256=sha(CAPTURE/'receipt.json'),parent=inherited,expectedHarness=expected)


def compare(inputs,after,manifest,source):
    before=inputs['before'];a,b=before['result'],after['result']
    assert manifest==inputs['manifest'] and source==inputs['expectedHarness']
    assert after['harnessSHA256']==digest(source) and after['harnessUnchanged'] is False
    assert after['codeBandObserverQualificationSHA256']==inputs['qualificationSHA256']
    assert after['preparedReceiptSHA256']==before['preparedReceiptSHA256'] and after['manifestSHA256']==before['manifestSHA256']
    assert after['builtTranslationObjectsSHA256']=={} and after['onlyNewOperationRVAs']==[]
    assert after['onlyMissingPlaceholderReplaced']==[] and after['preparedDispatchUnchanged']
    for k in ('nativeInstructions','apiCalls','status','resumeAddress','stopAddress','stopTarget','missingLibrary','missingFunction'):
        assert a[k]==b[k],k
    assert not b['interpreterInstructions'] and not b['apiTraceTruncated'] and not b['observationWallLimitReached']
    assert b['postStopCodeBandCPUResultAndSnapshotUnchanged'] is True
    band=b['postStopCodeBand'];assert band['maximumPages']==32 and band['backPages']==8 and band['copies']==2
    text=(FOLDER/'prepared/PreparedProgram.c').read_text()
    size=int(re.search(r'jn_prepared_image_size=(\d+);',text)[1]);base=int(re.search(r'jn_prepared_base=UINT64_C\((\d+)\)',text)[1])
    stop=int(b['resumeAddress'],16);assert base<=stop<base+size
    offset=max(0,((stop-base)&~4095)-32768);expected=[]
    while len(expected)<32 and offset<size:
        expected.append((base+offset,min(4096,size-offset)));offset+=4096
    assert len(band['pages'])==len(expected)
    count=0;readable=0
    for pair,(address,n) in zip(band['pages'],expected,strict=True):
        assert pair['requestAdmitted'] is True and pair['first']==pair['second']
        w=pair['first'];assert w['address']==hex(address) and w['bytes']==n
        assert isinstance(w['readable'],bool) and len(bytes.fromhex(w['hex']))==(n if w['readable'] else 0)
        count+=2*n;readable+=int(w['readable'])
    assert len(band['explicitDependencies'])==2
    for pair,rva in zip(band['explicitDependencies'],(0x4000,0x14e000),strict=True):
        assert pair['rva']==rva and pair['requestAdmitted'] is True and pair['first']==pair['second']
        w=pair['first'];assert w['address']==hex(base+rva) and w['bytes']==4096
        assert isinstance(w['readable'],bool) and len(bytes.fromhex(w['hex']))==(4096 if w['readable'] else 0)
        count+=8192;readable+=int(w['readable'])
    assert band['requestedBytes']==count<=278528
    # The new fields contain only separately validated post-stop observations.
    # Earlier execution/API/snapshot values are supplied unchanged to the old oracle.
    execution=dict(b);del execution['postStopCodeBand'];del execution['postStopCodeBandCPUResultAndSnapshotUnchanged']
    view=dict(before,startedUTC=after['startedUTC'],finishedUTC=after['finishedUTC'],result=execution,commands=after['commands'])
    inherited=parent.compare(inputs['parent'],view,manifest,(CAPTURE/'OwnedStartupConsumer.c').read_text())
    return dict(all25795PriorAPIRecordsCompared=True,earlierExecutionComparison=inherited,
        derivedHarnessExactlyBound=True,postStopCapturePreservesFullCPUResultSnapshot=True,
        readablePairedPages=readable,deniedPairedPages=len(expected)+2-readable,selectedBytes=count//2,
        oldHarnessMetadataViewAndNewObservationFieldsDisclosed=True,rawGuestStateOrAPIRecordsChanged=False,
        executionProgressClaimed=False,gameFrameProduced=False)
