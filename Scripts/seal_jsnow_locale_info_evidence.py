#!/usr/bin/env python3
"""Seal completed locale-information qualification and actual original transition.

A provenance check, not guest execution or an independent Windows oracle.
Refuses incomplete runs, altered artifacts/sources, unexpected transitions and
claims of gameplay. Keeps previous receipts and aggregate evidence unchanged.
"""
from datetime import datetime,timezone
import hashlib
import json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
B=ROOT/'Reports/local/jsnow-m6-20261107'
def sha(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for block in iter(lambda:f.read(1048576),b''):h.update(block)
    return h.hexdigest()
def read(p):return json.loads(p.read_text())
def main():
    out=B/'locale-info-startup-evidence-v1.json';assert not out.exists()
    paths={'localeInfoQualification':B/'locale-info-v2/receipt.json',
           'originalStartup':B/'gta-locale-info-startup-v1/receipt.json',
           'priorOriginal':B/'gta-date-startup-v1/receipt.json',
           'transition':B/'locale-info-original-transition-v1.json',
           'negativeTraceChecks':B/'locale-info-analysis-negative-v1/receipt.json',
           'rawFieldOracleAudit':B/'locale-info-raw-oracle-audit-v1.json',
           'rawFieldInventory':B/'locale-info-data-inventory-v2.json',
           'beforeArchive':B/'locale-info-before-v1/manifest.json',
           'dateQualification':B/'date-adapter-v2/receipt.json',
           'dateCore':B/'date-core-v4/receipt.json',
           'priorEvidence':B/'date-startup-evidence-v1.json',
           'failedFixture':B/'locale-info-v1/receipt.json',
           'timeResearchInventory':B/'time-plan-data-inventory-v1.json',
           'timeResearchPlan':B/'time-format-data-plan-v1.json'}
    qualification=read(paths['localeInfoQualification']);original=read(paths['originalStartup']);transition=read(paths['transition'])
    assert qualification['status']=='REAL_SDK_TYPED_LOCALE_INFORMATION_AND_BASELINE_PREFERENCES_VERIFIED_NOT_WINDOWS_OR_GTA_QUALIFICATION' and not qualification.get('failure')
    assert original['status']=='CURRENT_CALLBACK_BACKEND_ORIGINAL_NATIVE_STARTUP_OBSERVED_FOR_INVESTIGATION_NOT_GAMEPLAY' and not original.get('failure')
    assert transition['status']=='ACTUAL_LOCALE-INFO_LOOKUP_PASSED_AND_CLOCK_DERIVED_TRACE_DIFFERENCES_EXPLAINED_NOT_WINDOWS_OR_GAMEPLAY'
    sources={**qualification['sourceSHA256'],**original['sourceSHA256']}
    for n in ('Scripts/analyze_jsnow_callback_transition.py','Scripts/check_jsnow_transition_evidence.py','Scripts/seal_jsnow_locale_info_evidence.py'):
        sources[n]=sha(ROOT/n)
    for n,h in sources.items():assert sha(ROOT/n)==h,n
    checked=0
    for label in ('localeInfoQualification','originalStartup','negativeTraceChecks','failedFixture'):
        p=paths[label];d=read(p)
        if label!='failedFixture':assert not d.get('failure'),label
        for key in ('artifactsSHA256','artifactSHA256'):
            for n,h in d.get(key,{}).items():assert sha(p.parent/n)==h,(label,n);checked+=1
    negative=read(paths['negativeTraceChecks']);assert len(negative['negativeCases'])==3
    assert original['baselineEntireRecordedStateMatches'] and original['first-writeEntireRecordedStateMatches']
    for k,v in read(paths['beforeArchive'])['filesSHA256'].items():assert sha(B/'locale-info-before-v1'/k)==v
    assert original['localeInfoReceiptSHA256']==sha(paths['localeInfoQualification'])
    assert qualification['originalBoundaryReceiptSHA256']==sha(paths['priorOriginal'])
    assert transition['beforeReceiptSHA256']==sha(paths['priorOriginal']) and transition['afterReceiptSHA256']==sha(paths['originalStartup'])
    game=ROOT/'Reports/local/gta-readiness/GTA5.exe'
    assert sha(game)==original['gameSHA256']=='e5db0e8a1f8f6d743c09fcf95973197b9b49645dfd95b4ed15d8c7a7ba9de3f7'
    assert original['instructionCeiling']==18000000000
    a=original['result'];previous=read(paths['priorOriginal'])['result'];calls=a['apiTrace']
    assert a['interpreterInstructions']==0 and a['targetInstructions']==14500559494
    assert a['nativeInstructions']==14500575574 and a['apiCalls']==58 and sum(c['handled'] for c in calls)==57
    assert a['resumeAddress']=='0x141816d38' and calls[-2]['raxAfter']=='0x760013b0'
    assert bytes.fromhex(calls[-2]['inputString']['hex'])==b'GetLocaleInfoEx\0'
    assert bytes.fromhex(calls[-1]['inputString']['hex'])==b'GetTimeFormatEx\0'
    assert a['sliceSamples'][:-1]==previous['sliceSamples'][:-1] and len(a['sliceSamples'])==35
    # No observed body means no invented locale selectors or date/time arguments.
    assert all(c['function'] not in ('GetLocaleInfoEx','GetDateFormatEx','GetTimeFormatEx') for c in calls)
    docs=['Docs/JSNOW-LOCALE-INFO.md','Docs/JSNOW-LOCALE-INFO-PLAN.md','Docs/JSNOW-TIME-FORMAT-PLAN.md',
          'Docs/JSNOW-OWNED-STARTUP.md','Docs/JSNOW-PROCESS-HEAP.md','Docs/JSNOW-PRE-DEVICE-CHECKLIST.md',
          'Docs/AGENT-COORDINATION.md','Reports/local/webkit-memory-20261014/game 2/JSNOW-PROGRESS-LOG.md',
          'Reports/local/jsnow-m6-20261107/CURRENT-EXPERIMENT.md']
    result={'status':'REAL_TYPED_LOCALE_INFORMATION_AND_ORIGINAL_NEXT_TIME_FORMAT_BOUNDARY_VERIFIED_NOT_GAMEPLAY',
        'createdUTC':datetime.now(timezone.utc).isoformat(),
        'receipts':{k:{'path':str(p.relative_to(ROOT)),'SHA256':sha(p)} for k,p in paths.items()},
        'currentSourceSHA256':sources,'documentationSHA256':{n:sha(ROOT/n) for n in docs},
        'qualificationAndOriginalArtifactsRechecked':checked,'originalGameSHA256':sha(game),'inputBytes':game.stat().st_size,
        'preparedOperations':2920,'staticUnsupportedRecords':47,
        'currentResult':{'nativeInstructions':a['nativeInstructions'],'interpretedInstructions':0,'apiAttempts':a['apiCalls'],
            'apiHandled':57,'postEntryNativeInstructions':original['postEntryNativeInstructions'],
            'finalAddress':a['resumeAddress'],'passedLookup':'GetLocaleInfoEx','passedEntry':'0x760013b0',
            'nextLookup':'GetTimeFormatEx','localeInfoBodyInvoked':False,'timeBodyInvoked':False,
            'nativeInstructionDelta':a['nativeInstructions']-previous['nativeInstructions'],
            'all34PreFinalSnapshotsMatch':True,'diagnosticElapsedSeconds':original['reentryElapsedSeconds']},
        'sourceBoundNotIndependentWindowsOracle':True,'phoneUsed':False,'liveTelegramUsed':False,
        'currentUploadContentIdentityVerified':False,'originalBytesPatched':False,'productionNLSDateOwnerWired':False,
        'completeGameInitializationQualified':False,'graphicsInitialized':False,'gameplayQualified':False,
        'extendedGameplayQualified':False,'iPhoneDeploymentQualified':False,'maxSettingsQualified':False,
        'fps120Qualified':False,'batteryQualified':False,'longSessionHeatQualified':False,'allLanesReleased':True,
        'nextRequirement':'Actual GetTimeFormatEx body/SDK/environment qualification; selector/time body arguments remain unknown'}
    with out.open('x') as f:f.write(json.dumps(result,indent=2)+'\n')
    print(json.dumps({'status':result['status'],'sources':len(sources),'artifacts':checked}))
if __name__=='__main__':main()
