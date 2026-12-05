#!/usr/bin/env python3
"""Qualify opaque-encoding comparison using actual capture and altered controls."""
import argparse
import copy
from datetime import datetime,timezone
import hashlib
import json
from pathlib import Path

from compare_jsnow_pointer_encoding import compare_prefix,rol17,encodings

ROOT=Path(__file__).resolve().parents[1]
def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('capture','prepared','output'):p.add_argument('--'+name,type=Path,required=True)
    a=p.parse_args();original=json.loads(a.capture.read_bytes());manifest=json.loads((a.prepared/'prepared/manifest.json').read_bytes())
    assert original['status']=='LOCAL_GTA_CURRENT_WINDOW_REPLAY_OBSERVED_NOT_GAMEPLAY' and not original.get('failure')
    assert sha(a.prepared/'prepared/manifest.json')==original['manifestSHA256']
    for name,digest in original['artifactSHA256'].items():assert sha(a.capture.parent/name)==digest,name
    for name,digest in original['sourceSHA256'].items():assert sha(ROOT/name)==digest,name
    out=a.output.resolve();out.relative_to(ROOT/'Reports/local');out.mkdir(parents=True,exist_ok=False)
    names=['Scripts/check_jsnow_pointer_encoding_comparison.py','Scripts/compare_jsnow_pointer_encoding.py',
           'Scripts/compare_jsnow_global_cookie_startup.py','Scripts/replay_jsnow_startup_window.py',
           'Scripts/analyze_jsnow_spin_transition.py','Scripts/analyze_jsnow_callback_transition.py',
           'jsnow/Windows/PreparedWin32.c']
    report=dict(status='INCOMPLETE',startedUTC=datetime.now(timezone.utc).isoformat(),
        captureReceiptSHA256=sha(a.capture),manifestSHA256=original['manifestSHA256'],
        sourceSHA256={n:sha(ROOT/n) for n in names},controls=[],runtimeChanged=False,rawEvidenceModified=False,
        gameFrameProduced=False,phoneUsed=False,
        specification='https://learn.microsoft.com/en-us/previous-versions/bb432254(v=vs.85)')
    try:
        baseline=compare_prefix(original,original,manifest)
        assert baseline['backendPrefixRecordsCompared']==212
        assert len(baseline['additionalOpaqueEncodingFields'])==10
        report['controls'].append('actual212record capture compares with itself and all12encoding calls verify')
        changed=copy.deepcopy(original);null=rol17(0x0123456789abcdef)
        for call in changed['result']['apiTrace']:
            if call['function']=='EncodePointer':call['raxAfter']=hex(null^rol17(int(call['arguments'][0],16)))
        changed['result']['apiTrace'][31]['raxBefore']=changed['result']['apiTrace'][30]['raxAfter']
        changed['result']['apiTrace'][32]['raxBefore']=changed['result']['apiTrace'][31]['raxAfter']
        result=compare_prefix(original,changed,manifest)
        assert len(result['additionalOpaqueEncodingFields'])==10
        report['controls'].append('synthetic different process seed accepted only with all encoding relationships preserved')
        for label in ['wrongResult','differentSecretMidProcess','changedArgumentWithConsistentResult',
                      'changedLastError','unhandled','changedCaller','changedOtherResult','changedMemory']:
            bad=copy.deepcopy(original);call=bad['result']['apiTrace'][202]
            if label=='wrongResult':call['raxAfter']=hex(int(call['raxAfter'],16)^1)
            elif label=='differentSecretMidProcess':call['raxAfter']=hex(null^rol17(int(call['arguments'][0],16)))
            elif label=='changedArgumentWithConsistentResult':
                call['arguments'][0]=hex(int(call['arguments'][0],16)+8)
                call['raxAfter']=hex(int(bad['result']['apiTrace'][30]['raxAfter'],16)^rol17(int(call['arguments'][0],16)))
            elif label=='changedLastError':call['lastErrorAfter']=1
            elif label=='unhandled':call['handled']=0
            elif label=='changedCaller':call['ip']='0x14180c4bf'
            elif label=='changedOtherResult':bad['result']['apiTrace'][201]['raxAfter']='0x0'
            else:bad['result']['sliceSamples'][0]['stackMemory']['hex']='00'
            try:compare_prefix(original,bad,manifest)
            except (AssertionError,KeyError):report['controls'].append('rejected '+label)
            else:raise AssertionError('Invalid opaque-encoding comparison admitted '+label)
        assert sha(a.capture)==report['captureReceiptSHA256']
        for name,digest in report['sourceSHA256'].items():assert sha(ROOT/name)==digest,name
        report['actualEncodingProof']=encodings(original,manifest,212)
        report['status']='OPAQUE_PROCESS_POINTER_OUTPUT_COMPARISON_QUALIFIED_WITH_STRICT_OTHER_FIELDS_NOT_GAMEPLAY'
    except BaseException as error:
        report['failure']=type(error).__name__+': '+str(error);raise
    finally:
        report['finishedUTC']=datetime.now(timezone.utc).isoformat()
        (out/'receipt.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(dict(status=report['status'],controls=len(report['controls']))))


if __name__=='__main__':main()
