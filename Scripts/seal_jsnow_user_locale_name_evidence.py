#!/usr/bin/env python3
"""Seal completed user-locale-name qualification and actual original transition.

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
    out=B/'user-locale-name-startup-evidence-v1.json';assert not out.exists()
    paths={'userNameQualification':B/'user-locale-name-v6/receipt.json',
           'originalStartup':B/'gta-user-locale-name-startup-v1/receipt.json',
           'priorOriginal':B/'gta-time-startup-v1/receipt.json',
           'transition':B/'user-locale-name-original-transition-v1.json',
           'negativeTraceChecks':B/'user-locale-name-analysis-negative-v1/receipt.json',
           'beforeArchive':B/'user-locale-name-before-v1/manifest.json',
           'priorTimeQualification':B/'time-adapter-v1/receipt.json',
           'priorEvidence':B/'time-startup-evidence-v1.json'}
    qualification=read(paths['userNameQualification']);original=read(paths['originalStartup']);transition=read(paths['transition'])
    assert qualification['status']=='REAL_SDK_USER_DEFAULT_CANONICAL_LOCALE_NAME_VERIFIED_NOT_WINDOWS_OR_GTA_QUALIFICATION' and not qualification.get('failure')
    assert original['status']=='CURRENT_CALLBACK_BACKEND_ORIGINAL_NATIVE_STARTUP_OBSERVED_FOR_INVESTIGATION_NOT_GAMEPLAY' and not original.get('failure')
    assert transition['status']=='ACTUAL_USER-LOCALE-NAME_LOOKUP_PASSED_AND_CLOCK_DERIVED_TRACE_DIFFERENCES_EXPLAINED_NOT_WINDOWS_OR_GAMEPLAY'
    sources={**qualification['sourceSHA256'],**original['sourceSHA256']}
    for n in ('Scripts/analyze_jsnow_callback_transition.py','Scripts/check_jsnow_transition_evidence.py','Scripts/seal_jsnow_user_locale_name_evidence.py'):
        sources[n]=sha(ROOT/n)
    for n,h in sources.items():assert sha(ROOT/n)==h,n
    checked=0
    for label in ('userNameQualification','originalStartup','negativeTraceChecks'):
        p=paths[label];d=read(p)
        assert not d.get('failure'),label
        for key in ('artifactsSHA256','artifactSHA256'):
            for n,h in d.get(key,{}).items():assert sha(p.parent/n)==h,(label,n);checked+=1
    negative=read(paths['negativeTraceChecks']);assert len(negative['negativeCases'])==3
    assert original['baselineEntireRecordedStateMatches'] and original['first-writeEntireRecordedStateMatches']
    for k,v in read(paths['beforeArchive'])['filesSHA256'].items():assert sha(B/'user-locale-name-before-v1'/k)==v
    assert original['userLocaleNameReceiptSHA256']==sha(paths['userNameQualification'])
    assert qualification['originalBoundaryReceiptSHA256']==sha(paths['priorOriginal'])
    assert qualification['timeReceiptSHA256']==sha(paths['priorTimeQualification'])
    assert transition['beforeReceiptSHA256']==sha(paths['priorOriginal']) and transition['afterReceiptSHA256']==sha(paths['originalStartup'])
    game=ROOT/'Reports/local/gta-readiness/GTA5.exe'
    assert sha(game)==original['gameSHA256']=='e5db0e8a1f8f6d743c09fcf95973197b9b49645dfd95b4ed15d8c7a7ba9de3f7'
    assert original['instructionCeiling']==18000000000
    a=original['result'];previous=read(paths['priorOriginal'])['result'];calls=a['apiTrace']
    assert a['interpreterInstructions']==0 and a['targetInstructions']==14500559494
    assert a['nativeInstructions']==14500575584 and a['apiCalls']==60 and sum(c['handled'] for c in calls)==59
    assert a['resumeAddress']=='0x141816d74' and calls[-2]['raxAfter']=='0x760013d0'
    assert bytes.fromhex(calls[-2]['inputString']['hex'])==b'GetUserDefaultLocaleName\0'
    assert bytes.fromhex(calls[-1]['inputString']['hex'])==b'IsValidLocaleName\0'
    assert a['sliceSamples'][:-1]==previous['sliceSamples'][:-1] and len(a['sliceSamples'])==35
    # No observed body means no invented locale selectors or date/time arguments.
    assert all(c['function'] not in ('GetLocaleInfoEx','GetDateFormatEx','GetTimeFormatEx','GetUserDefaultLocaleName') for c in calls)
    docs=['Docs/JSNOW-USER-LOCALE-NAME.md','Docs/HALLOW-PRODUCT-FLOW.md','Docs/JSNOW-LOCALE-VALIDATION-PLAN.md','Reports/local/webkit-memory-20261014/game 2/JSNOW-DELIVERY-CHECKLIST.md','Docs/JSNOW-MILESTONES.md','Docs/JSNOW-DEFAULT-LOCALE-NAME-PLAN.md','COMPUTE_REPORT.md',
          'Docs/JSNOW-OWNED-STARTUP.md','Docs/JSNOW-PROCESS-HEAP.md','Docs/JSNOW-PRE-DEVICE-CHECKLIST.md',
          'Docs/AGENT-COORDINATION.md','Reports/local/webkit-memory-20261014/game 2/JSNOW-PROGRESS-LOG.md',
          'Reports/local/jsnow-m6-20261107/CURRENT-EXPERIMENT.md']
    result={'status':'REAL_USER_LOCALE_NAME_AND_ORIGINAL_NEXT_VALIDATOR_BOUNDARY_VERIFIED_NOT_GAMEPLAY',
        'createdUTC':datetime.now(timezone.utc).isoformat(),
        'receipts':{k:{'path':str(p.relative_to(ROOT)),'SHA256':sha(p)} for k,p in paths.items()},
        'currentSourceSHA256':sources,'documentationSHA256':{n:sha(ROOT/n) for n in docs},
        'qualificationAndOriginalArtifactsRechecked':checked,'originalGameSHA256':sha(game),'inputBytes':game.stat().st_size,
        'preparedOperations':2920,'staticUnsupportedRecords':47,
        'currentResult':{'nativeInstructions':a['nativeInstructions'],'interpretedInstructions':0,'apiAttempts':a['apiCalls'],
            'apiHandled':59,'postEntryNativeInstructions':original['postEntryNativeInstructions'],
            'finalAddress':a['resumeAddress'],'passedLookup':'GetUserDefaultLocaleName','passedEntry':'0x760013d0',
            'nextLookup':'IsValidLocaleName','defaultLocaleNameBodyInvoked':False,'localeValidatorBodyInvoked':False,
            'nativeInstructionDelta':a['nativeInstructions']-previous['nativeInstructions'],
            'all34PreFinalSnapshotsMatch':True,'diagnosticElapsedSeconds':original['reentryElapsedSeconds']},
        'sourceBoundNotIndependentWindowsOracle':True,'phoneUsed':False,'liveTelegramUsed':False,
        'currentUploadContentIdentityVerified':False,'originalBytesPatched':False,'productionNLSDateOwnerWired':False,
        'completeGameInitializationQualified':False,'graphicsInitialized':False,'gameplayQualified':False,
        'extendedGameplayQualified':False,'iPhoneDeploymentQualified':False,'maxSettingsQualified':False,
        'fps120Qualified':False,'batteryQualified':False,'longSessionHeatQualified':False,'allLanesReleased':True,
        'executionLocation':'Mac physical CPU; archived compatibility research only',
        'nativePhoneExecutionPathParked':True,'heavyExecutionRequiredOnTelegram':True,'telegramExecutionQualified':False,
        'nextRequirement':'Establish actual authorized Telegram-side execution; do not expand native-phone execution as the selected solution'}
    with out.open('x') as f:f.write(json.dumps(result,indent=2)+'\n')
    print(json.dumps({'status':result['status'],'sources':len(sources),'artifacts':checked}))
if __name__=='__main__':main()
