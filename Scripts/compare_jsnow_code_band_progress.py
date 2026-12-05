"""Compare new original constructor coverage and retained execution evidence."""
import re
import check_jsnow_constructor_batch_model as core
import compare_jsnow_code_band_capture as capture
import compare_jsnow_compact_pool_init_progress as execution
ROOT,BASE,read,sha=core.ROOT,core.BASE,core.read,core.sha
CAPTURE=BASE/'gta-code-band-capture-v1'
FOLDER=BASE/'gta-code-band-code-v1'


def validate_band(result,manifest_text):
    assert result['postStopCodeBandCPUResultAndSnapshotUnchanged']is True
    band=result['postStopCodeBand'];assert (band['maximumPages'],band['backPages'],band['copies'])==(32,8,2)
    size=int(re.search(r'jn_prepared_image_size=(\d+);',manifest_text)[1]);base=int(re.search(r'jn_prepared_base=UINT64_C\((\d+)\)',manifest_text)[1])
    stop=int(result['resumeAddress'],16);assert base<=stop<base+size
    offset=max(0,((stop-base)&~4095)-32768);expected=[]
    while len(expected)<32 and offset<size:
        expected.append((base+offset,min(4096,size-offset)));offset+=4096
    assert len(band['pages'])==len(expected)
    count=0;readable=0
    for pair,(address,n) in zip(band['pages'],expected,strict=True):
        assert pair['requestAdmitted']is True and pair['first']==pair['second']
        w=pair['first'];assert w['address']==hex(address) and w['bytes']==n
        assert isinstance(w['readable'],bool) and len(bytes.fromhex(w['hex']))==(n if w['readable']else 0)
        count+=2*n;readable+=int(w['readable'])
    assert len(band['explicitDependencies'])==2
    for pair,rva in zip(band['explicitDependencies'],(0x4000,0x14e000),strict=True):
        assert pair['rva']==rva and pair['requestAdmitted']is True and pair['first']==pair['second']
        w=pair['first'];assert w['address']==hex(base+rva)and w['bytes']==4096
        assert isinstance(w['readable'],bool)and len(bytes.fromhex(w['hex']))==(4096 if w['readable']else 0)
        count+=8192;readable+=int(w['readable'])
    assert band['requestedBytes']==count<=278528
    return dict(pairedPages=len(expected)+2,readable=readable,requestedBytes=count,fullStateUnchanged=True)


def load_inputs():
    before=read(CAPTURE/'receipt.json');core.verify_files(CAPTURE,before)
    assert before['status']=='ORIGINAL_GTA_CODE_BAND_CAPTURE_OBSERVATION_ONLY_NOT_GAMEPLAY'
    assert before['comparison']['all25795PriorAPIRecordsCompared']
    recipe=read(FOLDER/'receipt.json');core.verify_files(FOLDER,recipe)
    qp=BASE/'code-band-qualified-v2/receipt.json';q=read(qp);core.verify_files(qp.parent,q)
    assert q['status']=='MATCHED_CODE_BAND_AND_ORIGINAL_LEAF_WITH_GUARDS_QUALIFIED_NOT_GAMEPLAY'
    assert q['preparationReceiptSHA256']==sha(FOLDER/'receipt.json')and len(q['alteredEvidenceRejected'])>=10
    assert len(q['functionalChecks'])==len(q['checks'])==2
    inherited=capture.load_inputs()
    assert inherited['before']['harnessSHA256']!=before['harnessSHA256']
    assert inherited['expectedHarness']==(CAPTURE/'OwnedStartupConsumer.c').read_text()
    manifest=read(FOLDER/'prepared/manifest.json')
    for key in ('sourceSHA256','binaryAssets','offlineCompilerExtension'):assert manifest[key]==inherited['manifest'][key]
    assert recipe['captureReceiptSHA256']==sha(CAPTURE/'receipt.json')
    return dict(before=before,beforeSHA256=sha(CAPTURE/'receipt.json'),manifest=manifest,
        recipe=recipe,recipeSHA256=sha(FOLDER/'receipt.json'),manifestSHA256=sha(FOLDER/'prepared/manifest.json'),
        qualification=q,qualificationSHA256=sha(qp),proof=q['proof'],
        apiTailQualificationSHA256=before['apiTailQualificationSHA256'],reconciliationSHA256=sha(CAPTURE/'receipt.json'),
        captureInputs=inherited,base=inherited['parent'])


def compare(inputs,after,manifest,source):
    before=inputs['before'];a,b=before['result'],after['result']
    assert manifest==inputs['manifest']and source==(CAPTURE/'OwnedStartupConsumer.c').read_text()
    assert after['harnessSHA256']==before['harnessSHA256']and after['harnessUnchanged']is True
    assert after['preparedReceiptSHA256']==inputs['recipeSHA256']and after['manifestSHA256']==inputs['manifestSHA256']
    assert after['previousStartupReceiptSHA256']==inputs['beforeSHA256']
    assert after['codeBandPreparationQualificationSHA256']==inputs['qualificationSHA256']
    assert after['onlyMissingPlaceholderReplaced']==inputs['recipe']['replacedLiveCoverageStops']
    assert after['onlyNewOperationRVAs']==inputs['recipe']['onlyNewOperationRVAs']and after['onlyNewEntryRootsAdded']==[0x4198]
    assert not after['activeRuntimeChanged']and after['runtimeCSourcesUnchanged']
    for k in ('instructionCeiling','nativeWallSeconds','processDeadlineSeconds','targetFollowupInstructions','ownerCPUProfile','localInputBinding',
              'compiledRuntimeSourceSHA256','compiledObserverSourceSHA256','candidateStageHeaderSHA256','guestVMProfile','codeBandObserverQualificationSHA256'):
        assert after[k]==before[k],k
    assert after['originalGuestInstructionsSkipped']==0 and not after['guestCheckpointRestored']and after['originalEntryRestarted']
    assert not after['originalGamePatched']and after['liveByteGuardsRequired']
    assert b['nativeInstructions']>=a['nativeInstructions']and len(b['apiTrace'])>=25795
    assert not b['interpreterInstructions']and not b['apiTraceTruncated']and not b['observationWallLimitReached']
    band=validate_band(b,(FOLDER/'prepared/PreparedProgram.c').read_text())
    # Explicit old-preparation/harness metadata view for the retained execution oracle.
    # New observation fields are validated above, removed only from this schema view.
    # All raw API records, counters, register/memory snapshots remain unchanged.
    result=dict(b);del result['postStopCodeBand'];del result['postStopCodeBandCPUResultAndSnapshotUnchanged']
    previous=inputs['captureInputs']['before']
    view=dict(previous,startedUTC=after['startedUTC'],finishedUTC=after['finishedUTC'],result=result,commands=after['commands'])
    inherited=execution.compare(inputs['base'],view,inputs['base']['manifest'],(capture.CAPTURE/'OwnedStartupConsumer.c').read_text())
    return dict(all25795PriorAPIRecordsCompared=True,earlierExecutionComparison=inherited,
        postStopBand=band,newPreparationProof=inputs['proof'],
        oldPreparationAndHarnessMetadataViewDisclosed=True,rawGuestStateOrAPIRecordsChanged=False,
        wholeProgramWindowsOracle=False,gameFrameProduced=False)
