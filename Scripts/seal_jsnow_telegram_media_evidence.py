#!/usr/bin/env python3
"""Seal actual finite Telegram media results, sources and current scope.

No network, media-program execution, benchmark or game run. Does not turn a
finite circuit or replay into a resident worker, general CPU/GPU or AAA result.
"""
from datetime import datetime,timezone
import hashlib
import json
from pathlib import Path
import platform
import shutil
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]
B=ROOT/'Reports/local/jsnow-telegram-compute-20261107'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_text())


def main():
    paths={n:B/n/'receipt.json' for n in ('access-v1','preview-v1','preview-analysis-v2',
                                       'state-v1','state-analysis-v1','evidence-negatives-v1')}
    records={n:read(p) for n,p in paths.items()}
    access=records['access-v1'];preview=records['preview-v1'];logic=records['preview-analysis-v2']
    state=records['state-v1'];states=records['state-analysis-v1'];negative=records['evidence-negatives-v1']
    assert access['status']=='READ_ONLY_ACCESS_INSPECTED_NO_EXECUTION_OR_PUBLICATION' and access['ownerBindingMatched']
    assert preview['status']=='SERVER_PREVIEW_RECEIVED_COMPUTATION_UNVERIFIED'
    assert logic['status']=='TELEGRAM_SERVER_PREVIEW_EVALUATED_FIXED_TWO_STAGE_CIRCUIT_NOT_GAME_EXECUTOR'
    assert logic['smallFiniteRemoteLogicQualified'] and len(logic['cases'])==2
    assert state['status']=='SERVER_STATE_PREFIX_PREVIEWS_RECEIVED_UNVERIFIED_COMPUTATION'
    assert states['status']=='TELEGRAM_EVALUATED_FOUR_STATE_PREFIXES_BY_REPLAY_NOT_RESIDENT_GAME_SESSION'
    assert states['finiteSequentialRemoteStateQualified'] and len(states['cases'])==4
    assert not states['residentStateAcrossRequestsQualified']
    assert negative['status']=='ACTUAL_MEDIA_RESULTS_ACCEPTED_AND_THREE_CORRUPT_EVIDENCE_CASES_REJECTED'
    assert len(negative['negativeCases'])==3
    assert logic['liveReceiptSHA256']==sha(paths['preview-v1'])
    assert states['liveReceiptSHA256']==sha(paths['state-v1'])
    assert states['stateEmitterSHA256']==state['stateEmitterSHA256']
    for record in (access,preview,state):
        assert record['protectedInputsUnchanged'] and record['sourceUnchanged']
        assert record['messagesSent']==record['callsCreatedOrJoined']==0 and not record['phoneUsed']
    assert not preview['localVideoDecoderInvoked'] and not state['localVideoDecoderInvoked']
    assert not state['senderEvaluatesNextState'] and not state['stateFromServerCopiedIntoNewInputs']
    script_names=('inspect_jsnow_telegram_compute_access.py','probe_jsnow_telegram_preview.py',
                  'analyze_jsnow_telegram_preview.py','probe_jsnow_telegram_state.py',
                  'analyze_jsnow_telegram_state.py','check_jsnow_telegram_media_evidence.py')
    script_records=(access,preview,logic,state,states,negative)
    for name,record in zip(script_names,script_records):assert sha(ROOT/'Scripts'/name)==record['sourceSHA256'],name
    assert sha(ROOT/'jsnow/Runtime/TelegramMediaStateProgram.py')==state['stateEmitterSHA256']
    assert sha(ROOT/'Scripts/probe_jsnow_media_logic.py')==preview['generatorSHA256']
    assert sha(Path('/usr/bin/sips'))==logic['jpegDecoderSHA256']==states['pixelDecoderSHA256']
    checked=0
    for n,record in records.items():
        for name,digest in record.get('artifactsSHA256',{}).items():
            assert sha(paths[n].parent/name)==digest,(n,name)
            checked+=1
    for c in logic['cases']:
        assert c['blocksChecked']==64 and c['all4096InteriorPixelsClassified'] and c['matchesFinalCircuit']
        assert not c['matchesLiteralInput'] and not c['matchesIntermediateOnly']
    assert all(c['all24BlocksAnd1536InteriorPixelsMatch'] for c in states['cases'])
    count=preview['unattachedUploadsCompleted']+state['unattachedUploadsCompleted']
    payload=sum(c['inputBytes'] for d in (preview,state) for c in d['cases'])
    assert count==6 and payload==204410
    out=B/'verified-v1';out.mkdir(exist_ok=False)
    source_names=['Scripts/'+n for n in script_names]+['Scripts/seal_jsnow_telegram_media_evidence.py',
        'Scripts/probe_jsnow_media_logic.py','Scripts/publish_hallow_saved_catalog.py',
        'jsnow/Runtime/TelegramMediaStateProgram.py']
    sources={n:sha(ROOT/n) for n in source_names}
    for n in source_names:
        destination=out/'sources'/n;destination.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(ROOT/n,destination);assert sha(destination)==sources[n]
    docs=['Docs/JSNOW-TELEGRAM-EXECUTION.md','Docs/TELEGRAM-COMPUTE-PLAN.md',
          'Docs/HALLOW-PRODUCT-FLOW.md','Docs/JSNOW-MILESTONES.md','Docs/JSNOW-PROCESS-HEAP.md',
          'COMPUTE_REPORT.md','Docs/AGENT-COORDINATION.md',
          'Reports/local/webkit-memory-20261014/game 2/ACTIVE-EXECUTION-DECISION.md',
          'Reports/local/webkit-memory-20261014/game 2/HALO-TELEGRAM-EXECUTION-PATH.md',
          'Reports/local/webkit-memory-20261014/game 2/TELEGRAM-CONDITIONAL-COMPUTE-PLAN.md',
          'Reports/local/webkit-memory-20261014/game 2/JSNOW-DELIVERY-CHECKLIST.md',
          'Reports/local/webkit-memory-20261014/game 2/JSNOW-PROGRESS-LOG.md',
          'Reports/local/jsnow-telegram-compute-20261107/CURRENT-EXPERIMENT.md']
    result={'status':'ACTUAL_TELEGRAM_FINITE_MEDIA_LOGIC_AND_STATE_REPLAY_VERIFIED_NOT_GAME_EXECUTOR',
        'createdUTC':datetime.now(timezone.utc).isoformat(),
        'receipts':{n:{'path':str(p.relative_to(ROOT)),'SHA256':sha(p)} for n,p in paths.items()},
        'currentSourceSHA256':sources,'documentationSHA256':{n:sha(ROOT/n) for n in docs},
        'artifactsRechecked':checked,'fixedLogicLayouts':2,'fixedLogicBlocksChecked':128,
        'fixedLogicInteriorPixelsChecked':8192,'stateLanes':8,'statePrefixes':4,
        'stateBlocksChecked':96,'stateInteriorPixelsChecked':6144,
        'finiteRemoteLogicQualified':True,'finiteSequentialRemoteStateByReplayQualified':True,
        'actualServerMediaProcessingUsed':True,'serverHardwareTypeMeasured':False,
        'unattachedSyntheticUploads':count,'rawSyntheticPayloadBytesUploaded':payload,
        'messagesSent':0,'channelsCreated':0,'profileChanges':0,'callsCreatedOrJoined':0,
        'phoneUsed':False,'sourceVideoDecodedLocally':False,'gamePayloadBytesRead':0,
        'keysOrAccountDocumentIdentifiersLogged':False,'nativePhonePathParked':True,
        'residentStateAcrossRequestsQualified':False,'generalCPUOrGPUQualified':False,
        'gameExecutorEstablished':False,'gameplayQualified':False,'maxSettingsQualified':False,
        'fps120Qualified':False,'phoneLoadQualified':False,'longSessionHeatQualified':False,
        'globalNoveltyEstablished':False,'serverHardwareAttestationAvailable':False,
        'receiverRole':'JPEG decoding and independent verification on the development Mac',
        'nextRequirement':'E3 authorized incremental state and recovery without replaying all past operations',
        'pythonVersion':sys.version.split()[0],'machine':platform.machine(),
        'macOS':subprocess.check_output(['/usr/bin/sw_vers','-productVersion'],text=True).strip(),
        'sipsSHA256':sha(Path('/usr/bin/sips'))}
    (out/'receipt.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps({'status':result['status'],'sources':len(sources),'artifacts':checked,
        'rawUploadBytes':payload,'finiteLogic':True,'stateReplay':True,'residentState':False,'gameExecutor':False}))
if __name__=='__main__':main()
