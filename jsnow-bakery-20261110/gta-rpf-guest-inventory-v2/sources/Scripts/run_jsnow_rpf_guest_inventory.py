#!/usr/bin/env python3
"""Observe archive read-material fingerprints in the unchanged GTA startup image.

This repeats the existing bounded entry-to-stop run only to inspect initialized
original game data. No runtime compatibility source, instruction budget, API
result, prepared instruction or original byte is changed.
"""
import argparse
from copy import deepcopy
from datetime import datetime,timezone
import hashlib
import json
import os
from pathlib import Path
import re
import struct
import subprocess
import time
from compare_jsnow_stack_text_startup import compare_prefix

ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/'Reports/local/jsnow-gta-intake-20261109'
BAKERY=ROOT/'Reports/local/jsnow-bakery-20261110'
def read(path):return json.loads(Path(path).read_bytes())
def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--checks',required=True,type=Path);p.add_argument('--output',required=True,type=Path)
    args=p.parse_args();proof=read(args.checks)
    assert proof['status']=='BOUNDED_READ_ONLY_RPF_GUEST_OBSERVER_QUALIFIED_NOT_GAMEPLAY' and not proof.get('failure')
    assert len(proof['checks'])==4 and proof.get('sameFingerprintDistinctSlotsQualified') is True
    for n,h in proof['sourceSHA256'].items():assert sha(ROOT/n)==h,n
    prior=BASE/'gta-reverse1252-startup-v1';old=read(prior/'receipt.json')
    assert old['status']=='LOCAL_GTA_CURRENT_WINDOW_REPLAY_OBSERVED_NOT_GAMEPLAY'
    assert old['result']['missingFunction']=='WideCharToMultiByte' and old['result']['apiCalls']==144
    assert not old['result']['apiTraceTruncated'] and len(old['result']['apiTrace'])==141
    for n,h in old['sourceSHA256'].items():assert sha(ROOT/n)==h and sha(prior/'sources'/n)==h,n
    assert sha(prior/'owned-startup')==old['hostSHA256']
    assert read(prior/'reentry.stdout')==old['result']
    prepared=BASE/'gta-case-map-code-v1';manifest=read(prepared/'prepared/manifest.json')
    assert sha(prepared/'prepared/manifest.json')==old['manifestSHA256']
    original=Path(old['localInputBinding']['files'][0]['localPreparationFile'])
    assert sha(original)==old['gameSHA256']==manifest['inputSHA256']
    busy={'clang','clang++','ld','make','cmake','xcodebuild','swiftc','swift-frontend','owned-startup'}
    assert not any(Path(s.strip()).name in busy for s in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines())
    out=args.output.resolve();out.relative_to(ROOT/'Reports/local');out.mkdir(parents=True,exist_ok=False)
    names=set(old['sourceSHA256'])|set(proof['sourceSHA256'])|{str(Path(__file__).resolve().relative_to(ROOT))}
    pdf=ROOT/'Experiments/JSNOW Engine — Invention Plan.pdf'
    reference=BAKERY/'rpf-reference-v1/GTAKeys.cs'
    assert sha(reference)=='0417c3efb9882d588bf1702567cec9828658d44265f691179517de4491847f6e'
    report={'status':'BUILDING_READ_ONLY_GTA_ARCHIVE_INVENTORY','startedUTC':datetime.now(timezone.utc).isoformat(),
        'pdfSHA256':sha(pdf),'referenceSHA256':sha(reference),'priorReceiptSHA256':sha(prior/'receipt.json'),
        'observerQualificationSHA256':sha(args.checks),'sourceSHA256':{n:sha(ROOT/n)for n in sorted(names)},
        'gameSHA256':sha(original),'commands':[],'runtimeCSourcesUnchanged':True,'originalGamePatched':False,
        'originalEntryRestarted':True,'originalGuestInstructionsSkipped':0,'guestCheckpointRestored':False,
        'instructionCeiling':old['instructionCeiling'],'nativeWallSeconds':old['nativeWallSeconds'],
        'processDeadlineSeconds':old['processDeadlineSeconds'],'guestScanSeconds':90,'keyBytesWritten':False,
        'gameKeysDownloaded':False,'phoneUsed':False,'startupComplete':False,'graphicsInitialized':False,
        'gameplayQualified':False,'fps120Qualified':False,'phone10PercentQualified':False,'fiveHourHeatQualified':False}
    lane=ROOT/'Reports/local/wine-pipeline.log'
    def store():(out/'receipt.json').write_text(json.dumps(report,indent=2)+'\n')
    def run(command,label,timeout=300,environment=None):
        command=list(map(str,command));report['commands'].append(command);report['stage']=label;store();began=time.monotonic()
        with(out/(label+'.stdout')).open('w')as stdout,(out/(label+'.stderr')).open('w')as stderr:
            subprocess.run(command,cwd=ROOT,stdout=stdout,stderr=stderr,env=environment,check=True,timeout=timeout)
        report[label+'ElapsedSeconds']=time.monotonic()-began;store()
        return (out/(label+'.stdout')).read_text()
    with lane.open('a')as f:f.write('\nJSNOW GTA RPF GUEST INVENTORY sole build/run lane '+out.name+'\n')
    try:
        for n in names:
            target=out/'sources'/n;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes((ROOT/n).read_bytes())
        objects={**old['reusedTranslationObjectsSHA256'],**old.get('builtTranslationObjectsSHA256',{})}
        for path,h in objects.items():assert sha(path)==h,path
        report['reusedTranslationObjectsSHA256']=objects
        # Extend the prior public fingerprint manifest by the reference AES
        # fingerprint only. No key/table bytes are obtained from the network.
        old_spec=BAKERY/'rpf-material-v1/fingerprints.bin';spec=old_spec.read_bytes()
        assert spec[:4]==b'JNRS' and struct.unpack_from('<I',spec,4)[0]==3
        row=reference.read_text(encoding='utf-8-sig').split('PC_AES_KEY_HASH =',1)[1].split(';',1)[0]
        aes=bytes(int(x,16)for x in re.findall(r'0x([0-9A-Fa-f]{2})',row));assert len(aes)==20
        payload=spec[:4]+struct.pack('<I',4)+spec[8:]+struct.pack('<III',32,1,0)+aes
        spec_path=out/'fingerprints.bin';spec_path.write_bytes(payload)
        check_binary=args.checks.parent/'checks-O3'
        assert sha(check_binary)==proof['artifactSHA256']['checks-O3']
        spec_check=json.loads(run([check_binary,spec_path,out/'spec-preflight.json',out/'spec-invalid.json','0'],'spec-preflight'))
        assert spec_check['status']==1 and spec_check['sourceUnchanged']
        notice=reference.read_text(encoding='utf-8-sig').split('/*',1)[1].split('*/',1)[0].strip()+'\n'
        (out/'FORMAT-REFERENCE-LICENSE.txt').write_text(notice)
        # No change to the loop, observer, profile, command line or runtime.
        # The additional inspection runs after the terminal slice and JSON print.
        original_harness=(prior/'OwnedStartupProfile.c').read_text()
        prefix='#include "sources/Tests/GtaTextObservation.h"'
        assert original_harness.count(prefix)==1
        extension='''\n#include "RpfGuestScan.h"
static const uint8_t *rpf_read_only(void *opaque,uint64_t address,size_t bytes) {
    return jn_prepared_memory((JNPreparedCPU *)opaque,address,bytes,0);
}
'''
        harness=original_harness.replace(prefix,prefix+extension)
        anchor='    jn_prepared_session_destroy(session);free(observer);'
        assert harness.count(anchor)==1
        capture='''    fflush(stdout);
    if(!observer->cpu)return 11;
    uint8_t before_rpf[sizeof(*observer->cpu)];
    memcpy(before_rpf,observer->cpu,sizeof(before_rpf));
    if(!jn_rpf_guest_scan(observer->cpu,rpf_read_only,jn_prepared_base,jn_prepared_image_size,
       getenv("JSNOW_RPF_FINGERPRINTS"),getenv("JSNOW_RPF_OBSERVATION"),90))return 12;
    if(memcmp(before_rpf,observer->cpu,sizeof(before_rpf)))return 13;
'''
        harness=harness.replace(anchor,capture+anchor)
        host_source=out/'OwnedStartupRpfInventory.c';host_source.write_text(harness)
        report['harnessSHA256']=sha(host_source)
        previous=next(c for c in old['commands']if '-o'in c and Path(c[c.index('-o')+1]).name=='owned-startup')
        command=[str(out/'sources'/Path(x).relative_to(prior/'sources'))if x.startswith(str(prior/'sources')+'/')else
                 str(host_source)if x==str(prior/'OwnedStartupProfile.c')else x for x in previous]
        command[command.index('-o')+1]=str(out/'owned-startup')
        command.insert(command.index('-o'),str(out/'sources/Tests/RpfGuestScan.c'))
        run(command,'host-build');report['hostSHA256']=sha(out/'owned-startup')
        assert all(sha(ROOT/n)==h for n,h in report['sourceSHA256'].items())
        env=os.environ.copy();env['JSNOW_RPF_FINGERPRINTS']=str(spec_path);env['JSNOW_RPF_OBSERVATION']=str(out/'guest-fingerprints.json')
        report['status']='RUNNING_READ_ONLY_GTA_ARCHIVE_INVENTORY';store()
        old_run=next(c for c in old['commands']if Path(c[0]).name=='caffeinate')
        assert old_run[1]=='-i' and Path(old_run[2]).name=='owned-startup'
        current_run=[old_run[0],old_run[1],str(out/'owned-startup'),*old_run[3:]]
        result=json.loads(run(current_run,'reentry',old['processDeadlineSeconds'],env))
        report['result']=result;report['guestObservation']=read(out/'guest-fingerprints.json')
        after=deepcopy(old);after['result']=result
        report['prefixComparison']=compare_prefix(old,after,manifest)
        for key in ['status','nativeInstructions','interpreterInstructions','apiCalls','stopAddress','stopTarget','resumeAddress','missingFunction','apiTraceTruncated']:
            assert result[key]==old['result'][key],key
        report['sameOriginalExecutionBoundary']=True;report['fullGuestCpuMemcmpUnchanged']=True
        assert not report['guestObservation']['keyBytesWritten'] and sha(original)==old['gameSHA256']
        assert all(sha(ROOT/n)==h for n,h in report['sourceSHA256'].items())
        report['status']='ORIGINAL_GTA_INITIALIZED_IMAGE_RPF_FINGERPRINTS_OBSERVED_NOT_DECRYPTION'
        report['stage']='complete'
    except BaseException as error:
        report['status']='INCOMPLETE';report['failure']=type(error).__name__+': '+str(error);raise
    finally:
        report['finishedUTC']=datetime.now(timezone.utc).isoformat()
        report['artifactSHA256']={str(p.relative_to(out)):sha(p)for p in out.rglob('*')if p.is_file()and p.name!='receipt.json'};store()
        with lane.open('a')as f:f.write('JSNOW GTA RPF GUEST INVENTORY DONE '+report['status']+' lane released\n')
    print(json.dumps({'status':report['status'],'elapsedSeconds':report['reentryElapsedSeconds'],
                     'groups':[{'width':g['width'],'found':len({m['index'] for m in g['matches']})}for g in report['guestObservation']['groups']]}))


if __name__=='__main__':main()
