#!/usr/bin/env python3
"""Verify the completed observer run using its actual time window, without rerun."""
from copy import deepcopy
import argparse
import hashlib
import json
from pathlib import Path
from compare_jsnow_stack_text_startup import compare_prefix

ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/'Reports/local/jsnow-gta-intake-20261109'
def load(path):return json.loads(Path(path).read_bytes())
def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--capture',required=True,type=Path);p.add_argument('--output',required=True,type=Path)
    args=p.parse_args();raw=load(args.capture/'receipt.json');before=load(BASE/'gta-reverse1252-startup-v1/receipt.json')
    assert raw['status']=='INCOMPLETE' and raw['stage']=='reentry' and raw['failure']=='AssertionError: '
    assert sha(BASE/'gta-reverse1252-startup-v1/receipt.json')==raw['priorReceiptSHA256']
    assert all(sha(args.capture/n)==h for n,h in raw['artifactSHA256'].items())
    after=deepcopy(before);after['result']=load(args.capture/'reentry.stdout')
    assert after['result']==raw['result']
    # Original driver incorrectly kept the previous receipt's clock bounds in
    # this comparison copy. Use this actual run's recorded outer interval.
    after['startedUTC']=raw['startedUTC'];after['finishedUTC']=raw['finishedUTC']
    manifest=load(BASE/'gta-case-map-code-v1/prepared/manifest.json')
    assert sha(BASE/'gta-case-map-code-v1/prepared/manifest.json')==before['manifestSHA256']
    checked=compare_prefix(before,after,manifest)
    for key in ['status','nativeInstructions','interpreterInstructions','apiCalls','stopAddress','stopTarget','resumeAddress','missingFunction','apiTraceTruncated']:
        assert after['result'][key]==before['result'][key],key
    observation=load(args.capture/'guest-fingerprints.json')
    assert not observation['timeBoundReached'] and not observation['matchesTruncated'] and not observation['keyBytesWritten']
    assert [g['width']for g in observation['groups']]==[272,1024,256,32]
    altered=[]
    for label,edit in [('clock-bounds',lambda r:r.update(startedUTC=before['startedUTC'],finishedUTC=before['finishedUTC'])),
                       ('api-result',lambda r:r['result']['apiTrace'][132].update(raxAfter='0x0')),
                       ('original-state',lambda r:r['result']['sliceSamples'][0]['registers'].__setitem__(0,'0x1234'))]:
        bad=deepcopy(after);edit(bad)
        try:compare_prefix(before,bad,manifest)
        except (AssertionError,ValueError,KeyError):altered.append(label)
        else:raise AssertionError('altered evidence accepted: '+label)
    report={'status':'ORIGINAL_GTA_READ_ONLY_ARCHIVE_INVENTORY_VERIFIED_NOT_DECRYPTION',
            'captureReceiptSHA256':sha(args.capture/'receipt.json'),'sourceSHA256':{str(Path(__file__).resolve().relative_to(ROOT)):sha(__file__)},
            'actualRunClockBoundsUsed':True,'rawEvidenceModified':False,'originalGameReexecuted':False,
            'sameOriginalExecutionBoundary':True,'prefixComparison':checked,'changedEvidenceRejected':altered,
            'guestObservation':observation,'sourceUnchanged':raw['sourceSHA256'],
            'phoneUsed':False,'startupComplete':False,'graphicsInitialized':False,'gameplayQualified':False,
            'keyBytesWritten':False,'fps120Qualified':False,'phone10PercentQualified':False,'fiveHourHeatQualified':False}
    with args.output.open('x')as f:f.write(json.dumps(report,indent=2)+'\n')
    print(json.dumps({'status':report['status'],'groups':[{'width':g['width'],'found':len(g['matches'])}for g in observation['groups']]}))


if __name__=='__main__':main()
