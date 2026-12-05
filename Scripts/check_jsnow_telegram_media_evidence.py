#!/usr/bin/env python3
"""Reject changed-input/changed-control/causality copies of actual media evidence.

No Telegram calls or H.264 decoding. Original receipts/media stay unchanged.
This checks evidence interpretation, not cryptographic server attestation.
"""
from copy import deepcopy
from datetime import datetime,timezone
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]
B=ROOT/'Reports/local/jsnow-telegram-compute-20261107'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_text())


def main():
    out=B/'evidence-negatives-v1';out.mkdir(exist_ok=False)
    gate_path=B/'preview-v1/receipt.json';state_path=B/'state-v1/receipt.json'
    gate=read(gate_path);state=read(state_path)
    gate_proof=read(B/'preview-analysis-v2/receipt.json');state_proof=read(B/'state-analysis-v1/receipt.json')
    assert gate_proof['smallFiniteRemoteLogicQualified'] and state_proof['finiteSequentialRemoteStateQualified']
    protected={p:sha(p) for p in (gate_path,state_path,B/'preview-analysis-v2/receipt.json',B/'state-analysis-v1/receipt.json')}
    truth=(0,0,1,0,1,0,1,0)
    changed=deepcopy(gate);inputs=changed['cases'][0]['literalInputTriples']
    a=next(i for i,v in enumerate(inputs) if truth[4*v[0]+2*v[1]+v[2]]==0)
    b=next(i for i,v in enumerate(inputs) if truth[4*v[0]+2*v[1]+v[2]]==1)
    inputs[a],inputs[b]=inputs[b],inputs[a]
    changed_control=deepcopy(state)
    expected=state_proof['cases'][-1]['expectedState'][0]
    changed_control['cases'][-1]['literalSet'][0]=1-expected
    changed_control['cases'][-1]['literalReset'][0]=expected
    early=deepcopy(state);early['cases'][2]['controlsChosenUTC']=early['cases'][0]['controlsChosenUTC']
    specs=[('wrong-input-layout',gate_path,changed,'analyze_jsnow_telegram_preview.py'),
           ('wrong-final-control',state_path,changed_control,'analyze_jsnow_telegram_state.py'),
           ('controls-before-prior-return',state_path,early,'analyze_jsnow_telegram_state.py')]
    r={'status':'INCOMPLETE','startedUTC':datetime.now(timezone.utc).isoformat(),
       'sourceSHA256':sha(Path(__file__)),'networkUsed':False,'localVideoDecoderInvoked':False,
       'originalReceiptsAndMediaModified':False,'negativeCases':[]}
    try:
        for name,source,copy,analyzer in specs:
            folder=out/name;folder.mkdir()
            for n in read(source)['artifactsSHA256']:(folder/n).symlink_to(source.parent/n)
            candidate=folder/'receipt.json';candidate.write_text(json.dumps(copy,indent=2)+'\n')
            command=[sys.executable,str(ROOT/'Scripts'/analyzer),'--receipt',str(candidate),'--output',str(folder/'analysis')]
            run=subprocess.run(command,capture_output=True,text=True,timeout=30)
            (folder/'stdout.log').write_text(run.stdout);(folder/'stderr.log').write_text(run.stderr)
            assert run.returncode!=0
            failure=read(folder/'analysis/receipt.json')
            assert failure['failureClass']=='AssertionError'
            assert not failure.get('smallFiniteRemoteLogicQualified',False) and not failure.get('finiteSequentialRemoteStateQualified',False)
            r['negativeCases'].append({'kind':name,'semanticAssertionRejected':True,'exitCode':run.returncode,
                'candidateSHA256':sha(candidate),'command':command})
        assert all(sha(p)==h for p,h in protected.items())
        r['status']='ACTUAL_MEDIA_RESULTS_ACCEPTED_AND_THREE_CORRUPT_EVIDENCE_CASES_REJECTED'
    finally:
        r['finishedUTC']=datetime.now(timezone.utc).isoformat()
        r['artifactsSHA256']={str(p.relative_to(out)):sha(p) for p in out.rglob('*') if p.is_file()}
        (out/'receipt.json').write_text(json.dumps(r,indent=2)+'\n')
    print(json.dumps({'status':r['status'],'negativeCases':len(r['negativeCases'])}))
if __name__=='__main__':main()
